"""Static validator for Power BI PBIP/PBIR/TMDL files, themes, DAX measures, and M scripts."""
import argparse
import json
import re
from pathlib import Path

MAX_FILES = 500
MAX_FILE_BYTES = 2 * 1024 * 1024
HEX_COLOR_RE = re.compile(r'^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$')
TIME_INTEL_RE = re.compile(r'\b(DATEADD|DATESYTD|DATESQTD|DATESMTD|TOTALYTD|TOTALQTD|TOTALMTD|SAMEPERIODLASTYEAR|PARALLELPERIOD)\s*\(', re.IGNORECASE)
SECRET_M_RE = re.compile(r'(?i)\b(password|passwd|api_key|apikey|client_secret|access_token|bearer)\s*=\s*["\'][^"\']+["\']')
FILTER_TABLE_RE = re.compile(r'\bCALCULATE\s*\(.*\bFILTER\s*\(\s*\'?[A-Za-z_][A-Za-z0-9_ ]*\'?\s*,', re.IGNORECASE | re.DOTALL)


def _json_no_duplicates(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'Duplicate JSON key "{key}"')
        obj[key] = value
    return obj


def _reject_json_constant(value: str):
    raise ValueError(f'Invalid JSON numeric constant "{value}"')


def _strip_dax_comments_and_strings(text: str) -> str:
    """Remove // line comments, /* block comments */, and quoted literals to avoid false positives."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i : i + 2]
        if nxt == '//':
            nl = text.find('\n', i)
            i = n if nl == -1 else nl
        elif nxt == '/*':
            end = text.find('*/', i + 2)
            if end == -1:
                raise ValueError('Unclosed DAX block comment')
            i = end + 2
        elif ch == '"':
            i += 1
            while i < n:
                if text[i] == '"' and text[i : i + 2] == '""':
                    i += 2
                elif text[i] == '"':
                    i += 1
                    break
                else:
                    i += 1
            else:
                raise ValueError('Unclosed DAX string literal')
            out.append('""')
        elif ch == "'":
            i += 1
            while i < n:
                if text[i] == "'" and i + 1 < n and text[i + 1] == "'":
                    i += 2
                elif text[i] == "'":
                    i += 1
                    break
                else:
                    i += 1
            else:
                raise ValueError('Unclosed DAX table identifier')
            out.append("''")
        else:
            out.append(ch)
            i += 1
    return ''.join(out)


def _check_balanced_dax(cleaned: str) -> list[str]:
    issues = []
    paren = 0
    bracket = 0
    for ch in cleaned:
        if ch == '(':
            paren += 1
        elif ch == ')':
            paren -= 1
            if paren < 0:
                issues.append('Unmatched closing parenthesis ")"')
                break
        elif ch == '[':
            bracket += 1
        elif ch == ']':
            bracket -= 1
            if bracket < 0:
                issues.append('Unmatched closing bracket "]"')
                break
    if paren > 0:
        issues.append('Unclosed "(" in DAX expression')
    if bracket > 0:
        issues.append('Unclosed "[" in DAX identifier')
    return issues


def lint_dax(text: str, source_name: str) -> tuple[list[str], list[str]]:
    """Statically inspect DAX text for syntax balance, unsafe division, IFERROR, and scan anti-patterns."""
    errors = []
    warnings = []
    cleaned = _strip_dax_comments_and_strings(text)
    for msg in _check_balanced_dax(cleaned):
        errors.append(f'{source_name}: {msg}')

    for idx, line in enumerate(cleaned.splitlines(), 1):
        if '/' in line:
            warnings.append(f'{source_name}:{idx}: Raw "/" division found; prefer DIVIDE(numerator, denominator) for zero-safety')
        if re.search(r'\bIFERROR\s*\(', line, re.IGNORECASE):
            warnings.append(f'{source_name}:{idx}: IFERROR masks unexpected model errors; guard denominators with DIVIDE or IF')
    if FILTER_TABLE_RE.search(cleaned):
        warnings.append(f'{source_name}: CALCULATE(..., FILTER(Table, ...)) scans entire table; prefer column predicates or KEEPFILTERS')
    return errors, warnings


def _validate_theme_json(data: dict, source_name: str) -> tuple[list[str], list[str]]:
    errors = []
    warnings = []
    if not isinstance(data, dict):
        return [f'{source_name}: Theme root must be a JSON object'], []
    if not data.get('name'):
        warnings.append(f'{source_name}: Missing theme "name" field')
    colors = data.get('dataColors')
    if colors is not None:
        if not isinstance(colors, list) or not colors:
            errors.append(f'{source_name}: "dataColors" must be a non-empty list of hex strings')
        else:
            for c in colors:
                if not isinstance(c, str) or not HEX_COLOR_RE.match(c):
                    errors.append(f'{source_name}: Invalid hex color "{c}" in dataColors')
    for key in ('background', 'foreground', 'tableAccent', 'good', 'neutral', 'bad'):
        val = data.get(key)
        if val is not None and (not isinstance(val, str) or not HEX_COLOR_RE.match(val)):
            errors.append(f'{source_name}: Invalid hex color "{val}" for "{key}"')
    return errors, warnings


def _lint_tmdl(text: str, source_name: str, summary: dict) -> tuple[list[str], list[str]]:
    errors = []
    warnings = []
    indent_styles = set()
    dax_chunks = []
    in_measure = False
    measure_indent = 0
    rel_block = {}

    def _flush_rel():
        if not rel_block:
            return
        if not rel_block.get('fromColumn') or not rel_block.get('toColumn'):
            errors.append(f"{source_name}: Relationship '{rel_block.get('name', '?')}' is missing fromColumn or toColumn")
        for key in ('fromCardinality', 'toCardinality'):
            if rel_block.get(key) is not None and rel_block.get(key) not in ('one', 'many'):
                errors.append(f"{source_name}: Relationship '{rel_block.get('name', '?')}' has invalid {key}")
        if rel_block.get('isActive', 'true') not in ('true', 'false'):
            errors.append(f"{source_name}: Relationship '{rel_block.get('name', '?')}' has invalid isActive")
        if rel_block.get('crossFilteringBehavior') not in (None, 'oneDirection', 'bothDirections'):
            errors.append(f"{source_name}: Relationship '{rel_block.get('name', '?')}' has invalid crossFilteringBehavior")
        if rel_block.get('crossFilteringBehavior') == 'bothDirections':
            warnings.append(f"{source_name}: Bidirectional relationship '{rel_block.get('name', '?')}' may cause filter ambiguity")
        if rel_block.get('fromCardinality') == 'many' and rel_block.get('toCardinality') == 'many':
            warnings.append(f"{source_name}: Many-to-many relationship '{rel_block.get('name', '?')}' requires careful validation")
        if rel_block.get('isActive', 'true').lower() != 'false' and rel_block.get('fromTable') and rel_block.get('toTable'):
            pair = tuple(sorted((rel_block['fromTable'], rel_block['toTable'])))
            summary['active_rel_pairs'].setdefault(pair, 0)
            summary['active_rel_pairs'][pair] += 1
            if summary['active_rel_pairs'][pair] > 1:
                errors.append(f"{source_name}: Multiple active relationships between {pair[0]} and {pair[1]}")

    for idx, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped:
            continue
        lead = line[: len(line) - len(line.lstrip(' \t'))]
        if '\t' in lead and ' ' in lead:
            errors.append(f'{source_name}:{idx}: Mixed tabs and spaces in TMDL indentation')
        elif '\t' in lead:
            indent_styles.add('tab')
        elif ' ' in lead:
            indent_styles.add('space')

        if stripped.startswith('table '):
            _flush_rel()
            rel_block = {}
            summary['tables'] += 1
            t_name = stripped[6:].strip().strip("'")
            if t_name.lower() in ('date', 'dimdate', 'dim_date', 'calendar'):
                summary['has_date_table'] = True
        elif stripped.startswith('dataCategory:') and 'time' in stripped.lower():
            summary['has_date_table'] = True
        elif stripped.startswith('relationship '):
            _flush_rel()
            rel_block = {'name': stripped[13:].strip()}
            summary['relationships'] += 1
        elif rel_block and ':' in stripped and lead:
            k, v = [x.strip() for x in stripped.split(':', 1)]
            if k in ('fromColumn', 'toColumn'):
                rel_block[k] = v
                tbl = v.split('.', 1)[0].strip("'")
                rel_block['fromTable' if k == 'fromColumn' else 'toTable'] = tbl
            elif k in ('crossFilteringBehavior', 'fromCardinality', 'toCardinality', 'isActive'):
                rel_block[k] = v
        elif stripped.startswith('measure '):
            _flush_rel()
            rel_block = {}
            summary['measures'] += 1
            in_measure = True
            measure_indent = len(lead)
            if '=' in stripped:
                dax_chunks.append(stripped.split('=', 1)[1])
        elif in_measure:
            if stripped.startswith(('formatString:', 'displayFolder:', 'description:', 'isHidden:', 'lineageTag:', 'summarizeBy:', 'dataCategory:')):
                in_measure = False
            elif len(lead) > measure_indent:
                dax_chunks.append(stripped)
            else:
                in_measure = False

        if SECRET_M_RE.search(line):
            errors.append(f'{source_name}:{idx}: Potential hardcoded credential in TMDL/M block')

    _flush_rel()
    if len(indent_styles) > 1:
        warnings.append(f'{source_name}: Inconsistent indentation styles (tabs and spaces) across TMDL file')

    if dax_chunks:
        combined = '\n'.join(dax_chunks)
        if TIME_INTEL_RE.search(combined):
            summary['uses_time_intel'] = True
        d_err, d_warn = lint_dax(combined, source_name)
        errors.extend(d_err)
        warnings.extend(d_warn)
    return errors, warnings


def validate_pbip(target_path) -> dict:
    """Validate a PBIP/PBIR/TMDL directory or individual theme/DAX/M/TMDL file statically."""
    target = Path(target_path).resolve(strict=True)
    if target.is_file():
        files = [target]
    elif target.is_dir():
        files = []
        for p in sorted(target.rglob('*')):
            if p.is_symlink():
                raise ValueError(f'Refusing symlink inside PBIP directory: {p}')
            if p.is_file() and p.suffix.lower() in ('.pbip', '.pbir', '.json', '.tmdl', '.dax', '.pq'):
                files.append(p)
    else:
        raise ValueError('Target must be a file or directory')

    for f in files:
        if f.suffix.lower() not in ('.pbip', '.pbir', '.json', '.tmdl', '.dax', '.pq'):
            raise ValueError(f'Unsupported file extension: {f.name}')

    if not files:
        raise ValueError('No PBIP/PBIR/TMDL/theme/DAX/PQ files found at target')
    if len(files) > MAX_FILES:
        raise ValueError(f'File count exceeds limit ({MAX_FILES})')

    errors = []
    warnings = []
    checked = []
    summary = {'tables': 0, 'measures': 0, 'relationships': 0, 'has_date_table': False, 'uses_time_intel': False, 'active_rel_pairs': {}}

    for f in files:
        if f.stat().st_size > MAX_FILE_BYTES:
            errors.append(f'{f.name}: File exceeds {MAX_FILE_BYTES} byte limit')
            continue
        rel_name = f.name if target.is_file() else str(f.relative_to(target))
        checked.append(rel_name)
        text = f.read_text(encoding='utf-8-sig')
        ext = f.suffix.lower()

        if ext in ('.pbip', '.pbir', '.json'):
            try:
                data = json.loads(
                    text,
                    object_pairs_hook=_json_no_duplicates,
                    parse_constant=_reject_json_constant,
                )
            except json.JSONDecodeError as e:
                errors.append(f'{rel_name}: Invalid JSON ({e.msg} at line {e.lineno})')
                continue
            if 'theme' in f.name.lower() or (isinstance(data, dict) and 'dataColors' in data):
                t_err, t_warn = _validate_theme_json(data, rel_name)
                errors.extend(t_err)
                warnings.extend(t_warn)
            elif ext == '.pbip' and (not isinstance(data, dict) or not isinstance(data.get('artifacts'), list)):
                errors.append(f'{rel_name}: .pbip descriptor requires an "artifacts" list')
            elif ext == '.pbip':
                for artifact_idx, artifact in enumerate(data['artifacts'], 1):
                    if not isinstance(artifact, dict):
                        errors.append(f'{rel_name}: artifacts[{artifact_idx}] must be an object')
            elif ext == '.pbir' and (not isinstance(data, dict) or not isinstance(data.get('datasetReference'), dict)):
                errors.append(f'{rel_name}: .pbir descriptor requires a "datasetReference" object')
        elif ext == '.tmdl':
            t_err, t_warn = _lint_tmdl(text, rel_name, summary)
            errors.extend(t_err)
            warnings.extend(t_warn)
        elif ext == '.dax':
            if TIME_INTEL_RE.search(text):
                summary['uses_time_intel'] = True
            if 'calendar(' in text.lower() or 'calendarauto(' in text.lower() or 'isdate' in text.lower():
                summary['has_date_table'] = True
            d_err, d_warn = lint_dax(text, rel_name)
            errors.extend(d_err)
            warnings.extend(d_warn)
        elif ext == '.pq':
            for idx, line in enumerate(text.splitlines(), 1):
                if SECRET_M_RE.search(line):
                    errors.append(f'{rel_name}:{idx}: Potential hardcoded credential in Power Query M script')

    if summary['uses_time_intel'] and not summary['has_date_table'] and target.is_dir():
        warnings.append('Time intelligence DAX detected without a clearly marked Date/Calendar table in TMDL')

    return {
        'passed': not errors,
        'errors': errors,
        'warnings': warnings,
        'files_checked': checked,
        'summary': {
            'tables': summary['tables'],
            'measures': summary['measures'],
            'relationships': summary['relationships'],
            'has_date_table': summary['has_date_table'],
        },
        'note': 'Static validation only; open in Power BI Desktop to test refresh, visuals, DAX totals, and RLS.',
    }


def main():
    p = argparse.ArgumentParser(description='Static validator for PBIP/PBIR/TMDL/theme/DAX/M files (does not execute Power BI).')
    p.add_argument('target', type=Path)
    p.add_argument('--fail-on-error', action='store_true', help='Exit with status 2 if validation errors are found')
    p.add_argument('--strict', action='store_true', help='Treat warnings as failures when combined with --fail-on-error')
    a = p.parse_args()
    try:
        res = validate_pbip(a.target)
        print(json.dumps(res, indent=2))
        failed = (not res['passed']) or (a.strict and bool(res['warnings']))
        if a.fail_on_error and failed:
            raise SystemExit(2)
    except (OSError, ValueError) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
