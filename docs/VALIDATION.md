# Validation Record

**Last Verified:** 2026-12-07 (`v1.0.0-rc.1` — Phase 6 Complete; **Release Candidate**)  
**Environment:** Windows 11 (`Windows-11-10.0.26300-SP0`), Python `3.14.10`

## Automated Checks Executed
- **Full suite with optional Excel dependencies (`.venv`: `XlsxWriter 3.3.5`, `openpyxl`, `PyYAML`, `skills-ref 0.1.1`)**:
  - Command: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`
  - Result: **40 passed, 0 failed, 0 errors, 0 skipped** across `test_suite.py` (12), `test_manifests.py` (3), `test_security.py` (5), `test_installer.py` (4), `test_tools.py` (4), `test_excel_powerbi.py` (5), `test_python_sql.py` (4), `test_integration.py` (2), and `test_release.py` (1).
- **Base Python environment (`python` without `XlsxWriter`)**:
  - Verified graceful degradation (optional `XlsxWriter` tests skip cleanly while all stdlib/security/manifest/SQL/Power BI/Python/packaging tests execute).
- **Official Agent Skills validator (`skills-ref 0.1.1`)**:
  - Command: `.\.venv\Scripts\agentskills.exe validate <skill-dir>` on all 5 skills.
  - Result: **5/5 Valid skill** (`data-analysis`, `excel-analysis`, `power-bi-analysis`, `python-analysis`, `sql-analysis`).
- **Linter**: `ruff check .` — **All checks passed** (covers Python scripts, tests, and `eda_template.ipynb`).
- **Dependency vulnerability audit**: `.\.venv\Scripts\pip-audit.exe -r requirements-optional.txt` — **No known vulnerabilities found**.
- **CI YAML Check**: `yaml.safe_load(open('.github/workflows/ci.yml'))` succeeded.
- **Benchmarks & Token Footprint**: Executed `tests/benchmark.py` at `10K`, `100K`, and `1M` rows (results recorded in [BENCHMARKS.md](BENCHMARKS.md)).
- **Release Packaging**: Verified deterministic ZIP generation (`package_release.py`), clean archive contents, SHA-256 checksums, and clean install/verify from extracted archive (`test_release.py`).

## Not Yet Run / External Scope (Basis for `RELEASE CANDIDATE` Status)
- **Native Excel Desktop**: Live formula recalculation (`Ctrl+Alt+F9`), PivotTables, slicers, and Power Query refresh.
- **Native Power BI Desktop**: `.pbix`/`.pbip` import, theme rendering, DAX visual totals, and *View as* RLS verification.
- **Live Agent Host Evaluations**: Fresh-session prompt evaluations on Codex and Antigravity (`docs/EVALUATION.md` cases `E01`–`E11`).
- **Optional Libraries Not Installed Locally**: `duckdb` and `polars` (tested for missing-dependency graceful fallback in `test_duckdb_query_validation_and_missing_dependency_graceful`).
- **Remote GitHub Actions CI Run**: `.github/workflows/ci.yml` covers `ubuntu-latest` and `windows-latest`, awaiting remote push/CI trigger.
- No network requests are made by any bundled helper scripts.
