# Validation Record

**Last Verified:** 2026-12-07 (Phase 1 complete)  
**Environment:** Windows, Python 3.14.10

## Automated Checks Executed
- **Full suite with optional Excel dependencies (`.venv` with `XlsxWriter 3.3.5`, `openpyxl`, `PyYAML`)**:
  - Command: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`
  - Result: **21 passed, 0 failed, 0 errors, 0 skipped** across `test_suite.py` (12), `test_manifests.py` (2), `test_security.py` (4), `test_installer.py` (3).
- **Base Python environment without `XlsxWriter`**:
  - Command: `python -m unittest discover -s tests -v`
  - Result: **19 passed, 0 failed, 0 errors, 2 skipped** (`test_excel`, `test_excel_formula_injection` skipped cleanly because `XlsxWriter` is optional and not installed globally).
- **Linter**: `ruff check .` — **All checks passed** (`pyproject.toml` config).
- **Dependency vulnerability audit**: `pip-audit -r requirements-optional.txt` — **No known vulnerabilities found**.
- **Sample CLI smoke runs**: Verified `profile_csv.py`, `sales_summary.py`, `sales_workbook.py`, and `install.py` (`--dry-run`, `--with-agents-md`, `--verify`) against `examples/sales.csv`.
- **Manifest & Spec Validation**: `tests/test_manifests.py` verified YAML frontmatter via `PyYAML`, `name` format/length, `description` and `compatibility` limits, <=150-line `SKILL.md` budget, link integrity (`references/`, `scripts/`, `assets/`, sibling `SKILL.md` links), and removal of verbatim guardrail boilerplate.

## Not Yet Run / Native Scope
- Official external `skills-ref` CLI binary (not installed locally; covered structurally by `tests/test_manifests.py` + `PyYAML`).
- Linux CI matrix execution (workflow added in `.github/workflows/ci.yml`; pending remote GitHub Actions run).
- Codex / Antigravity live prompt evaluations (`docs/EVALUATION.md`), native Excel Desktop recalculation/pivots, Power BI Desktop import/theme/DAX/RLS validation, and large-dataset benchmarks.
- No network requests are made by any bundled helper scripts.
