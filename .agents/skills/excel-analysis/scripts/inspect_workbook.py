"""Read-only static XLSX/XLSM workbook inspector with stdlib zipfile/XML fallback."""
import argparse
import importlib.util
import json
import posixpath
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET
from xml.parsers import expat

MAX_ZIP_ENTRIES = 2_000
MAX_MEMBER_BYTES = 15 * 1024 * 1024
MAX_TOTAL_UNCOMPRESSED = 50 * 1024 * 1024
MAX_ZIP_RATIO = 200
MAX_SCAN_CELLS = 500_000
VOLATILE_RE = re.compile(r'\b(INDIRECT|OFFSET|NOW|TODAY|RAND|RANDBETWEEN|INFO|CELL)\s*\(', re.IGNORECASE)
EXT_REF_RE = re.compile(r'\[[^\]]+\.xls[xmb]?\]', re.IGNORECASE)
MAIN_NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
REL_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'


def _reject_xml_doctype(*_args):
    raise ValueError('Unsafe XML DTD declaration in workbook archive')


class _SafeTreeBuilder(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        _reject_xml_doctype(name, pubid, system)


def _safe_xml(data: bytes) -> ET.Element:
    return ET.fromstring(data, parser=ET.XMLParser(target=_SafeTreeBuilder()))


def _validate_archive(zf: zipfile.ZipFile) -> None:
    infos = zf.infolist()
    if len(infos) > MAX_ZIP_ENTRIES:
        raise ValueError(f'Archive entry count exceeds {MAX_ZIP_ENTRIES}')
    names = set()
    total = 0
    for info in infos:
        name = info.filename
        if not name or name in names:
            raise ValueError(f'Duplicate archive member: {name}')
        names.add(name)
        normalized = name.replace('\\', '/')
        pure = PurePosixPath(normalized)
        if normalized.startswith('/') or '..' in pure.parts or any(':' in part for part in pure.parts):
            raise ValueError(f'Unsafe archive member path: {name}')
        if stat.S_ISLNK(info.external_attr >> 16):
            raise ValueError(f'Archive symlink is not allowed: {name}')
        if info.file_size > MAX_MEMBER_BYTES:
            raise ValueError(f'Archive member "{name}" exceeds {MAX_MEMBER_BYTES} byte limit')
        if info.compress_size > 0 and info.file_size / info.compress_size > MAX_ZIP_RATIO:
            raise ValueError(f'Suspicious zip compression ratio on "{name}"')
        parser = None
        if name.lower().endswith(('.xml', '.rels')):
            parser = expat.ParserCreate()
            parser.StartDoctypeDeclHandler = _reject_xml_doctype
            parser.ExternalEntityRefHandler = lambda *_args: 0
        try:
            with zf.open(info, 'r') as src:
                member_total = 0
                while True:
                    chunk = src.read(65_536)
                    if not chunk:
                        break
                    member_total += len(chunk)
                    total += len(chunk)
                    if member_total > MAX_MEMBER_BYTES or total > MAX_TOTAL_UNCOMPRESSED:
                        raise ValueError('Archive size exceeds bounded read limit')
                    if parser is not None:
                        parser.Parse(chunk, False)
                if parser is not None:
                    parser.Parse(b'', True)
        except expat.ExpatError as exc:
            raise ValueError(f'Invalid XML in "{name}": {exc}') from exc


def _read_zip_member(zf: zipfile.ZipFile, name: str, total_budget: list[int]) -> bytes:
    info = zf.getinfo(name)
    if info.file_size > MAX_MEMBER_BYTES:
        raise ValueError(f'Archive member "{name}" exceeds {MAX_MEMBER_BYTES} byte limit')
    chunks = []
    member_bytes = 0
    with zf.open(info, 'r') as src:
        while True:
            chunk = src.read(65_536)
            if not chunk:
                break
            member_bytes += len(chunk)
            total_budget[0] += len(chunk)
            if member_bytes > MAX_MEMBER_BYTES:
                raise ValueError(f'Archive member "{name}" exceeds {MAX_MEMBER_BYTES} byte limit')
            if total_budget[0] > MAX_TOTAL_UNCOMPRESSED:
                raise ValueError(f'Uncompressed archive size exceeds {MAX_TOTAL_UNCOMPRESSED} byte limit')
            chunks.append(chunk)
    if info.compress_size > 0 and (member_bytes / info.compress_size) > MAX_ZIP_RATIO:
        raise ValueError(f'Suspicious zip compression ratio on "{name}"')
    return b''.join(chunks)


def _inspect_archive_metadata(zf: zipfile.ZipFile) -> dict:
    _validate_archive(zf)
    names = zf.namelist()

    budget = [0]
    external_links = sorted(n for n in names if n.startswith('xl/externalLinks/') and n.endswith('.xml'))
    has_vba = any(n.lower() == 'xl/vbaproject.bin' for n in names)
    comment_files = [n for n in names if n.startswith('xl/comments') and n.endswith('.xml')]
    table_files = sorted(n for n in names if n.startswith('xl/tables/') and n.endswith('.xml'))

    date_system = '1900'
    defined_names = []
    sheet_meta = []
    if 'xl/workbook.xml' in names:
        wb_root = _safe_xml(_read_zip_member(zf, 'xl/workbook.xml', budget))
        wb_pr = wb_root.find(f'{{{MAIN_NS}}}workbookPr')
        if wb_pr is not None and wb_pr.attrib.get('date1904') in ('1', 'true'):
            date_system = '1904'
        for dn in wb_root.findall(f'.//{{{MAIN_NS}}}definedName'):
            defined_names.append({
                'name': dn.attrib.get('name', ''),
                'hidden': dn.attrib.get('hidden') in ('1', 'true'),
            })
        for sh in wb_root.findall(f'.//{{{MAIN_NS}}}sheet'):
            sheet_meta.append({
                'name': sh.attrib.get('name', ''),
                'state': sh.attrib.get('state', 'visible'),
                'rid': sh.attrib.get(f'{{{REL_NS}}}id', ''),
            })

    tables = []
    for tf in table_files:
        t_root = _safe_xml(_read_zip_member(zf, tf, budget))
        tables.append({
            'name': t_root.attrib.get('displayName') or t_root.attrib.get('name', ''),
            'ref': t_root.attrib.get('ref', ''),
        })

    return {
        'has_vba_macros': has_vba,
        'external_link_parts': external_links,
        'comment_parts_count': len(comment_files),
        'date_system': date_system,
        'defined_names': defined_names,
        'tables': tables,
        'sheet_meta': sheet_meta,
    }


def _inspect_with_stdlib(path: Path, archive_meta: dict) -> dict:
    with zipfile.ZipFile(path, 'r') as zf:
        _validate_archive(zf)
        names = set(zf.namelist())
        budget = [0]
        rels_map = {}
        if 'xl/_rels/workbook.xml.rels' in names:
            rel_root = _safe_xml(_read_zip_member(zf, 'xl/_rels/workbook.xml.rels', budget))
            for rel in rel_root:
                rid = rel.attrib.get('Id', '')
                if rel.attrib.get('TargetMode') == 'External':
                    continue
                target = rel.attrib.get('Target', '').replace('\\', '/').lstrip('/')
                if '..' in PurePosixPath(target).parts or ':' in target.split('/', 1)[0]:
                    raise ValueError(f'Unsafe relationship target: {target}')
                target = posixpath.normpath(target)
                if not target.startswith('xl/'):
                    target = f'xl/{target}'
                rels_map[rid] = target

        shared_strings = []
        if 'xl/sharedStrings.xml' in names:
            ss_root = _safe_xml(_read_zip_member(zf, 'xl/sharedStrings.xml', budget))
            for si in ss_root.findall(f'{{{MAIN_NS}}}si'):
                parts = [t.text or '' for t in si.findall(f'.//{{{MAIN_NS}}}t')]
                shared_strings.append(''.join(parts))

        sheets_out = []
        cells_scanned = 0
        truncated = False
        for sm in archive_meta['sheet_meta']:
            target = rels_map.get(sm['rid'], '')
            formula_count = 0
            volatile_count = 0
            ext_formula_refs = 0
            error_cells = []
            error_count = 0
            nonempty_cells = 0
            if target in names and not truncated:
                sh_root = _safe_xml(_read_zip_member(zf, target, budget))
                for c in sh_root.findall(f'.//{{{MAIN_NS}}}c'):
                    if cells_scanned >= MAX_SCAN_CELLS:
                        truncated = True
                        break
                    cells_scanned += 1
                    ref = c.attrib.get('r', '')
                    ctype = c.attrib.get('t', '')
                    f_el = c.find(f'{{{MAIN_NS}}}f')
                    v_el = c.find(f'{{{MAIN_NS}}}v')
                    if f_el is not None:
                        formula_count += 1
                        ftxt = f_el.text or ''
                        if VOLATILE_RE.search(ftxt):
                            volatile_count += 1
                        if EXT_REF_RE.search(ftxt):
                            ext_formula_refs += 1
                    val_text = ''
                    if v_el is not None and v_el.text is not None:
                        nonempty_cells += 1
                        if ctype == 's' and v_el.text.isdigit():
                            idx = int(v_el.text)
                            if idx >= len(shared_strings):
                                raise ValueError(f'Invalid shared-string index in sheet "{sm["name"]}"')
                            val_text = shared_strings[idx]
                        else:
                            val_text = v_el.text
                    elif f_el is not None:
                        nonempty_cells += 1
                    inline = c.find(f'{{{MAIN_NS}}}is')
                    if inline is not None:
                        nonempty_cells += 1
                        val_text = ''.join(t.text or '' for t in inline.findall(f'.//{{{MAIN_NS}}}t'))
                    if ctype == 'e':
                        error_count += 1
                    if ctype == 'e' and len(error_cells) < 25:
                        error_cells.append({'cell': ref, 'error': val_text or 'error'})

            sheets_out.append({
                'name': sm['name'],
                'state': sm['state'],
                'nonempty_cells': nonempty_cells,
                'formula_count': formula_count,
                'volatile_formula_count': volatile_count,
                'external_formula_refs': ext_formula_refs,
                'error_cell_count': error_count,
                'error_cells': error_cells,
            })

    return {
        'engine': 'stdlib',
        'truncated': truncated,
        'sheets': sheets_out,
    }


def _inspect_with_openpyxl(path: Path) -> dict:
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=False)
    try:
        sheets_out = []
        cells_scanned = 0
        truncated = False
        for name in wb.sheetnames:
            ws = wb[name]
            formula_count = 0
            volatile_count = 0
            ext_formula_refs = 0
            error_cells = []
            error_cell_count = 0
            nonempty_cells = 0
            if not truncated:
                for r_idx, row in enumerate(ws.iter_rows(values_only=False), 1):
                    for c_idx, cell in enumerate(row, 1):
                        if cells_scanned >= MAX_SCAN_CELLS:
                            truncated = True
                            break
                        cells_scanned += 1
                        val = cell.value
                        if val is None:
                            continue
                        nonempty_cells += 1
                        if cell.data_type == 'f':
                            formula_count += 1
                            if isinstance(val, str) and VOLATILE_RE.search(val):
                                volatile_count += 1
                            if isinstance(val, str) and EXT_REF_RE.search(val):
                                ext_formula_refs += 1
                        elif cell.data_type == 'e':
                            error_cell_count += 1
                            if len(error_cells) < 25:
                                col_letter = openpyxl.utils.get_column_letter(c_idx)
                                error_cells.append({'cell': f'{col_letter}{r_idx}', 'error': val})
                    if truncated:
                        break
            sheets_out.append({
                'name': name,
                'state': getattr(ws, 'sheet_state', 'visible'),
                'nonempty_cells': nonempty_cells,
                'formula_count': formula_count,
                'volatile_formula_count': volatile_count,
                'external_formula_refs': ext_formula_refs,
                'error_cell_count': error_cell_count,
                'error_cells': error_cells,
            })
        return {
            'engine': 'openpyxl',
            'truncated': truncated,
            'sheets': sheets_out,
        }
    finally:
        wb.close()


def inspect_workbook(path, engine='auto') -> dict:
    """Inspect an XLSX/XLSM workbook statically without executing macros or formulas."""
    resolved = Path(path).resolve(strict=True)
    if not resolved.is_file():
        raise ValueError('Workbook path must be a regular file')
    if resolved.suffix.lower() not in ('.xlsx', '.xlsm'):
        raise ValueError('Only .xlsx and .xlsm OpenXML workbooks are supported')

    with zipfile.ZipFile(resolved, 'r') as zf:
        archive_meta = _inspect_archive_metadata(zf)

    if engine == 'auto':
        use_openpyxl = bool(importlib.util.find_spec('openpyxl'))
    elif engine == 'openpyxl':
        if not importlib.util.find_spec('openpyxl'):
            raise ImportError('openpyxl requested but not installed')
        use_openpyxl = True
    elif engine == 'stdlib':
        use_openpyxl = False
    else:
        raise ValueError(f'Unsupported engine: {engine}')

    scan = _inspect_with_openpyxl(resolved) if use_openpyxl else _inspect_with_stdlib(resolved, archive_meta)
    total_errors = sum(len(s['error_cells']) for s in scan['sheets'])
    total_error_cells = sum(s['error_cell_count'] for s in scan['sheets'])
    total_volatile = sum(s['volatile_formula_count'] for s in scan['sheets'])
    hidden_sheets = [s['name'] for s in scan['sheets'] if s['state'] != 'visible']

    return {
        'file': resolved.name,
        'engine': scan['engine'],
        'truncated': scan['truncated'],
        'date_system': archive_meta['date_system'],
        'has_vba_macros': archive_meta['has_vba_macros'],
        'external_link_parts': archive_meta['external_link_parts'],
        'comment_parts_count': archive_meta['comment_parts_count'],
        'hidden_sheets': hidden_sheets,
        'tables': archive_meta['tables'],
        'defined_names': archive_meta['defined_names'],
        'total_error_cells_sampled': total_errors,
        'total_error_cells': total_error_cells,
        'error_count_complete': not scan['truncated'],
        'total_volatile_formulas': total_volatile,
        'sheets': scan['sheets'],
    }


def main():
    p = argparse.ArgumentParser(description='Read-only static XLSX/XLSM inspector (never executes macros or Excel).')
    p.add_argument('workbook', type=Path)
    p.add_argument('--engine', choices=('auto', 'openpyxl', 'stdlib'), default='auto')
    a = p.parse_args()
    try:
        print(json.dumps(inspect_workbook(a.workbook, engine=a.engine), indent=2))
    except (OSError, ValueError, ImportError, RuntimeError, zipfile.BadZipFile, ET.ParseError) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
