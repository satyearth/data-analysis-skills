"""Static Jupyter Notebook (.ipynb) security and reproducibility auditor (never executes cells)."""
import argparse
import ast
import json
import re
from pathlib import Path

MAX_NOTEBOOK_BYTES = 20 * 1024 * 1024
MAX_CELLS = 2_000
RISKY_CALL_RE = re.compile(
    r'\b(eval|exec|compile|__import__|os\.system|os\.popen|subprocess\.\w+|pickle\.loads?|dill\.loads?|marshal\.loads?|requests\.\w+|urllib\.request\.urlopen|urlopen)\s*\('
)
UNSAFE_YAML_RE = re.compile(r'\byaml\.load\s*\((?!.*Loader\s*=\s*(?:Safe|CSafe)Loader)')
SECRET_RE = re.compile(
    r'(?i)(?:api_key|apikey|secret_key|client_secret|password|passwd|access_token|auth_token)\s*=\s*["\'][^"\']{6,}["\']'
    r'|\b(?:sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z\-_]{25,}|ghp_[A-Za-z0-9]{20,})'
)
HTML_SCRIPT_RE = re.compile(r'(?i)<\s*script\b|on(?:error|load|click)\s*=')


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

    data = json.loads(resolved.read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict) or not isinstance(data.get('cells'), list):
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

    for idx, cell in enumerate(cells, 1):
        if not isinstance(cell, dict):
            continue
        ctype = cell.get('cell_type', 'other')
        counts[ctype if ctype in counts else 'other'] += 1
        src_raw = cell.get('source', '')
        src = ''.join(src_raw) if isinstance(src_raw, list) else str(src_raw)

        if SECRET_RE.search(src):
            risk_flags.append(f'Cell {idx}: Potential hardcoded credential or API token')

        if ctype == 'code':
            imports.update(_extract_imports(src))
            for m in RISKY_CALL_RE.finditer(src):
                risk_flags.append(f'Cell {idx}: Risky/dynamic or network call "{m.group(1)}"')
            if UNSAFE_YAML_RE.search(src):
                risk_flags.append(f'Cell {idx}: Unsafe yaml.load() without SafeLoader')

            ec = cell.get('execution_count')
            outputs = cell.get('outputs') or []
            if ec is None and outputs:
                stale_output_cells.append(idx)
            elif isinstance(ec, int):
                if exec_numbers and ec <= exec_numbers[-1]:
                    out_of_order = True
                exec_numbers.append(ec)

            for out in outputs:
                if not isinstance(out, dict):
                    continue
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
        elif ctype == 'markdown' and HTML_SCRIPT_RE.search(src):
            warnings.append(f'Cell {idx}: Markdown contains embedded <script> or inline event handler')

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
