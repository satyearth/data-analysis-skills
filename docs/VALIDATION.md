# Validation Record

**Last Verified:** 2026-12-07 (`v1.0.0-rc.1` — **Release Candidate**)  
**Environment:** Windows 11 (`Windows-11-10.0.26300-SP0`), Python `3.14.10`

## Automated & Runtime Checks Executed
- **Full suite with optional dependencies (`.venv`: `XlsxWriter 3.3.5`, `openpyxl`, `duckdb 2.0.1`, `polars 2.2.0`, `pandas`, `numpy`, `scipy`, `PyYAML`, `skills-ref 0.1.1`)**:
  - Command: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`
  - Result: **46 passed, 0 failed, 0 errors, 0 skipped** across `test_suite.py` (12), `test_manifests.py` (3), `test_security.py` (6), `test_installer.py` (4), `test_tools.py` (4), `test_excel_powerbi.py` (5), `test_python_sql.py` (4), `test_integration.py` (2), `test_release.py` (1), and `test_runtime_analytics.py` (5).
- **Base Python environment (`python` without `XlsxWriter`/`duckdb`/`polars`)**:
  - Verifies zero mandatory runtime dependencies (stdlib/SQLite/PBIP/manifest/security/installer/packaging tests pass while optional library tests skip cleanly).
- **Native Excel Desktop COM Verification (`EXCEL.EXE` Office 16 via `win32com.client`)**:
  - Opened `sales_workbook.py` output (`sales.xlsx`): recalculated `Summary` (`rev=430.0`, `cost=258.0`, `profit=172.0`, `margin=0.4`).
  - Opened `csv_to_workbook.py --chart` output (`case_study_retail.csv` & `orders_edge_cases.csv`): caught and fixed `QA!B5` (`=ROWS(RetailData)` `#NAME?` -> `=ROWS(RetailData[order_id])`), then re-verified `charts=1`, `units_sum=10.0`, `cost_sum=320.0`, `qa_b4=6.0`, `qa_b5=6.0`, `qa_b6='MATCH'`, and leading-zero preservation (`'00101'`, `'00412'`).
- **Representative PBIP Validation**: `validate_pbip.py` passed strictly (`0` errors, `0` warnings) on [examples/pbip_sales](file:///c:/Users/Satya/Skills-Dataanalysis/examples/pbip_sales) (`3` tables, `7` measures, `2` relationships, marked `Date` table, `NorthOnly` RLS role).
- **Official Agent Skills Validator (`skills-ref 0.1.1`)**: `.\.venv\Scripts\agentskills.exe validate` → **5/5 Valid skill**.
- **Linter & Dependency Audit**: `ruff check .` → **All checks passed**; `.\.venv\Scripts\pip-audit.exe --local` and `-r requirements-optional.txt` → **No known vulnerabilities found**.
- **Full `10K`/`100K`/`1M` Benchmarks**: Measured real worker speed and OS peak RSS in [BENCHMARKS.md](BENCHMARKS.md) (`1M` `profile_csv --full --deep` in `30.13s` / `68.47 MiB`; `1M` `reconcile` in `19.04s` / `66.82 MiB`).
- **Release Packaging**: Reproducible `dist/data-analysis-agent-skills-v1.0.0-rc.1.zip` verified for deterministic SHA-256 across independent builds and clean archive-extracted `install.py` + `--verify`.
- **Host Integration Observed**: Antigravity IDE automatically discovered `AGENTS.md` and all 5 `.agents/skills/*/SKILL.md` manifests in this workspace.

## Not Yet Run / External Scope (Basis for `RELEASE CANDIDATE` Status)
- **Native Power BI Desktop GUI**: `PBIDesktopStore.exe` is installed on Windows, but lacks a headless automation API; interactive PBIP open, refresh, visual rendering, and *View as* RLS role tests remain **Not Run**.
- **Excel Desktop Interactive UI Features**: PivotTable creation, Power Query UI refresh, Solver UI, and VBA/Office Scripts remain instruction/template-only and **Not Run** interactively.
- **Live Codex & Antigravity Evaluations (`docs/EVALUATION.md`)**: Standalone `codex` CLI is not installed locally; multi-turn fresh-session prompt evaluations (`E01`–`E11`) across both hosts remain **Not Run**.
- **Remote GitHub Actions CI Run**: `.github/workflows/ci.yml` YAML validated locally; remote Linux/Windows matrix run awaits repository push.
- No network requests are made by any bundled helper scripts.
