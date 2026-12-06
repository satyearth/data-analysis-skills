# Validation Record

**Last Verified:** 2026-12-07 (Phase 2 complete)  
**Environment:** Windows, Python 3.14.10

## Automated Checks Executed
- **Full suite with optional dependencies (`.venv` with `XlsxWriter 3.3.5`, `openpyxl`, `PyYAML`, `skills-ref 0.1.1`)**:
  - Command: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`
  - Result: **26 passed, 0 failed, 0 errors, 0 skipped** across `test_suite.py` (12), `test_manifests.py` (3), `test_security.py` (4), `test_installer.py` (3), and `test_tools.py` (4).
  - Includes 50,000-row `--deep` profiling benchmark (`< 2.0s`) and cross-tool CSV/JSON/SQLite/XLSX reconciliation checks.
- **Official Agent Skills validator (`skills-ref 0.1.1`)**:
  - Command: `.\.venv\Scripts\agentskills.exe validate <skill-dir>` on all 5 skills.
  - Result: **5/5 Valid skill** (`data-analysis`, `excel-analysis`, `power-bi-analysis`, `python-analysis`, `sql-analysis`).
- **Linter**: `ruff check .` — **All checks passed**.
- **Dependency vulnerability audit**: `.\.venv\Scripts\pip-audit.exe -r requirements-optional.txt` — **No known vulnerabilities found**.
- **CLI smoke runs**: Verified `profile_csv.py --deep examples/orders_edge_cases.csv`, `reconcile.py examples/sales.csv examples/sales.csv --sum-cols revenue,cost --key-cols order_id --group-by region --fail-on-mismatch`, `sales_summary.py`, `sales_workbook.py`, and `install.py` (`--dry-run`, `--with-agents-md`, `--verify`).

## Not Yet Run / Native Scope
- Linux CI matrix execution (workflow configured in `.github/workflows/ci.yml`; pending remote GitHub Actions run).
- Codex / Antigravity live prompt evaluations (`docs/EVALUATION.md`), native Excel Desktop recalculation/pivots, Power BI Desktop import/theme/DAX/RLS validation, and multi-million-row benchmarks.
- No network requests are made by any bundled helper scripts.
