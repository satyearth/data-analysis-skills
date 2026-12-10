"""Static Jupyter Notebook (.ipynb) security and reproducibility auditor (never executes cells)."""
import argparse
import ast
import json
import re
from pathlib import Path

MAX_NOTEBOOK_BYTES = 20 * 1024 * 1024
MAX_CELLS = 2_000
RISKY_CALL_RE = re.compile(
    r'\b(eval|exec|compile|__import__|os\.system|os\.popen|os\.remove|os\.unlink|os\.rmdir|os\.makedirs|'
    r'subprocess\.\w+|pickle\.loads?|dill\.loads?|marshal\.loads?|requests\.\w+|urllib\.request\.urlopen|'
    r'urlopen|shutil\.rmtree|shutil\.move|pathlib\.Path\.unlink|socket\.\w+|webbrowser\.open)\s*\('
)
UNSAFE_YAML_RE = re.compile(r'\byaml\.load\s*\((?!.*Loader\s*=\s*(?:Safe|CSafe)Loader)')
SECRET_RE = re.compile(
    r'(?i)(?:api_key|apikey|secret_key|client_secret|password|passwd|access_token|auth_token)'
    r'\s*[\"\']?\s*[:=]\s*[\"\'][^\"\']{6,}[\"\']'
    r'|\b(?:sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z\-_]{25,}|ghp_[A-Za-z0-9]{20,})'
)
HTML_SCRIPT_RE = re.compile(r'(?i)<\s*script\b|on(?:error|load|click)\s*=')
CELL_ID_RE = re.compile(r'^[A-Za-z0-9_-]{1,64}$')


def _source_text(value, cell_idx: int) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list) and all(isinstance(x, str) for x in value):
        return ''.join(value)
    raise ValueError(f'Cell {cell_idx}: source must be a string or list of strings')


def _flatten_strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [item for v in value for item in _flatten_strings(v)]
    if isinstance(value, dict):
        return [item for k, v in value.items() for item in _flatten_strings(k) + _flatten_strings(v)]
    return []


def _json_no_duplicates(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f'Duplicate JSON key "{key}"')
        obj[key] = value
    return obj


def _reject_json_constant(value: str):
    raise ValueError(f'Invalid JSON numeric constant "{value}"')


def _validate_output(out, cell_idx: int) -> None:
    if not isinstance(out, dict):
        raise ValueError(f'Cell {cell_idx}: output must be an object')
    output_type = out.get('output_type')
    if output_type == 'stream':
        if out.get('name') not in ('stdout', 'stderr'):
            raise ValueError(f'Cell {cell_idx}: invalid stream output name')
        text = out.get('text')
        if not isinstance(text, (str, list)) or (isinstance(text, list) and not all(isinstance(x, str) for x in text)):
            raise ValueError(f'Cell {cell_idx}: invalid stream text')
    elif output_type in ('display_data', 'execute_result'):
        if not isinstance(out.get('data'), dict) or not isinstance(out.get('metadata', {}), dict):
            raise ValueError(f'Cell {cell_idx}: invalid display output data or metadata')
        if output_type == 'execute_result':
            if 'execution_count' not in out:
                raise ValueError(f'Cell {cell_idx}: execute_result requires execution_count')
            ec = out['execution_count']
            if ec is not None and (not isinstance(ec, int) or isinstance(ec, bool)):
                raise ValueError(f'Cell {cell_idx}: invalid execute_result execution_count')
    elif output_type == 'error':
        if not isinstance(out.get('ename'), str) or not isinstance(out.get('evalue'), str):
            raise ValueError(f'Cell {cell_idx}: invalid error output')
        tb = out.get('traceback')
        if not isinstance(tb, list) or not all(isinstance(x, str) for x in tb):
            raise ValueError(f'Cell {cell_idx}: invalid error traceback')
    else:
        raise ValueError(f'Cell {cell_idx}: unsupported output_type "{output_type}"')


def _extract_imports(source: str) -> set[str]:
    mods = set()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return mods
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mods.add(alias.name.split('.')[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split('.')[0])
    return mods


def inspect_notebook(path) -> dict:
    """Audit a .ipynb file statically for execution order, imports, risky calls, secrets, and untrusted HTML outputs."""
    resolved = Path(path).resolve(strict=True)
    if not resolved.is_file():
        raise ValueError('Notebook path must be a regular file')
    if resolved.suffix.lower() != '.ipynb':
        raise ValueError('Only .ipynb files are supported')
    if resolved.stat().st_size > MAX_NOTEBOOK_BYTES:
        raise ValueError(f'Notebook exceeds {MAX_NOTEBOOK_BYTES} byte limit')

    data = json.loads(
        resolved.read_text(encoding='utf-8-sig'),
        object_pairs_hook=_json_no_duplicates,
        parse_constant=_reject_json_constant,
    )
    if not isinstance(data, dict):
        raise TypeError('Invalid .ipynb JSON: root must be an object')
    if not isinstance(data.get('nbformat'), int) or isinstance(data.get('nbformat'), bool) or data['nbformat'] not in (3, 4):
        raise ValueError('Invalid .ipynb JSON: unsupported nbformat')
    if not isinstance(data.get('nbformat_minor'), int) or isinstance(data.get('nbformat_minor'), bool):
        raise ValueError('Invalid .ipynb JSON: nbformat_minor must be an integer')
    if not isinstance(data.get('metadata'), dict):
        raise ValueError('Invalid .ipynb JSON: metadata must be an object')
    if not isinstance(data.get('cells'), list):
        raise TypeError('Invalid .ipynb JSON: missing "cells" list')
    cells = data['cells']
    if len(cells) > MAX_CELLS:
        raise ValueError(f'Notebook cell count exceeds limit ({MAX_CELLS})')

    counts = {'code': 0, 'markdown': 0, 'raw': 0, 'other': 0}
    imports = set()
    risk_flags = []
    warnings = []
    exec_numbers = []
    out_of_order = False
    stale_output_cells = []
    html_output_cells = 0
    cell_ids = set()

    for idx, cell in enumerate(cells, 1):
        if not isinstance(cell, dict):
            raise ValueError(f'Cell {idx}: cell must be an object')
        ctype = cell.get('cell_type', 'other')
        if ctype not in ('code', 'markdown', 'raw'):
            raise ValueError(f'Cell {idx}: invalid cell_type "{ctype}"')
        if not isinstance(cell.get('metadata'), dict):
            raise ValueError(f'Cell {idx}: metadata must be an object')
        if data['nbformat'] == 4 and data['nbformat_minor'] >= 5:
            cell_id = cell.get('id')
            if not isinstance(cell_id, str) or not CELL_ID_RE.fullmatch(cell_id):
                raise ValueError(f'Cell {idx}: nbformat 4.5+ requires a non-empty cell id')
            if cell_id in cell_ids:
                raise ValueError(f'Cell {idx}: duplicate cell id "{cell_id}"')
            cell_ids.add(cell_id)
        counts[ctype if ctype in counts else 'other'] += 1
        src = _source_text(cell.get('source'), idx)

        if SECRET_RE.search(src):
            risk_flags.append(f'Cell {idx}: Potential hardcoded credential or API token')

        if ctype == 'code':
            ec = cell.get('execution_count')
            if ec is not None and (not isinstance(ec, int) or isinstance(ec, bool)):
                raise ValueError(f'Cell {idx}: execution_count must be an integer or null')
            outputs = cell.get('outputs')
            if not isinstance(outputs, list):
                raise ValueError(f'Cell {idx}: outputs must be a list')
            imports.update(_extract_imports(src))
            for m in RISKY_CALL_RE.finditer(src):
                risk_flags.append(f'Cell {idx}: Risky/dynamic or network call "{m.group(1)}"')
            if UNSAFE_YAML_RE.search(src):
                risk_flags.append(f'Cell {idx}: Unsafe yaml.load() without SafeLoader')

            if ec is None and outputs:
                stale_output_cells.append(idx)
            elif isinstance(ec, int):
                if exec_numbers and ec <= exec_numbers[-1]:
                    out_of_order = True
                exec_numbers.append(ec)

            for out in outputs:
                _validate_output(out, idx)
                out_data = out.get('data') or {}
                if isinstance(out_data, dict):
                    for mime in ('text/html', 'application/javascript'):
                        if mime in out_data:
                            html_output_cells += 1
                            val = out_data[mime]
                            txt = ''.join(val) if isinstance(val, list) else str(val)
                            if HTML_SCRIPT_RE.search(txt):
                                risk_flags.append(f'Cell {idx}: Untrusted script/event-handler inside saved HTML output')
                            if SECRET_RE.search(txt):
                                risk_flags.append(f'Cell {idx}: Potential secret leaked in saved cell output')
                    for txt in _flatten_strings(out_data):
                        if SECRET_RE.search(txt):
                            risk_flags.append(f'Cell {idx}: Potential secret leaked in saved cell output')
                if out.get('output_type') == 'stream':
                    stream_text = out.get('text', '')
                    txt = ''.join(stream_text) if isinstance(stream_text, list) else str(stream_text)
                    if SECRET_RE.search(txt):
                        risk_flags.append(f'Cell {idx}: Potential secret leaked in saved stream output')
        elif ctype == 'markdown' and HTML_SCRIPT_RE.search(src):
            warnings.append(f'Cell {idx}: Markdown contains embedded <script> or inline event handler')

    metadata_text = json.dumps(data['metadata'], ensure_ascii=True)
    if SECRET_RE.search(metadata_text):
        risk_flags.append('Notebook metadata: Potential hardcoded credential or API token')

    if out_of_order:
        warnings.append('Code cell execution_count values are out of top-to-bottom order')
    if stale_output_cells:
        warnings.append(f'Cells with saved outputs but null execution_count: {stale_output_cells[:20]}')
    if html_output_cells:
        warnings.append(f'{html_output_cells} saved HTML/JS output block(s) found; treat notebook outputs as untrusted')

    return {
        'file': resolved.name,
        'nbformat': data.get('nbformat'),
        'cell_counts': counts,
        'imports': sorted(imports),
        'execution_order_ok': not out_of_order and not stale_output_cells,
        'passed_security_scan': not risk_flags,
        'risk_flags': risk_flags,
        'warnings': warnings,
        'note': 'Static inspection only; no notebook code was imported or executed.',
    }


def main():
    p = argparse.ArgumentParser(description='Static .ipynb security and reproducibility auditor (never runs Jupyter).')
    p.add_argument('notebook', type=Path)
    p.add_argument('--fail-on-risk', action='store_true', help='Exit with status 2 if security/secret risk flags are found')
    a = p.parse_args()
    try:
        res = inspect_notebook(a.notebook)
        print(json.dumps(res, indent=2))
        if a.fail_on_risk and not res['passed_security_scan']:
            raise SystemExit(2)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
