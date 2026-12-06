# Validation Record

**Last Verified:** 2026-12-07 (`v1.0.0-rc.1` — **Release Candidate**)  
**Environment:** Windows 11 (`Windows-11-10.0.26300-SP0`), Python `3.14.10`

## Automated & Runtime Checks Executed
- **Full suite with optional dependencies (`.venv`: `XlsxWriter 3.3.5`, `openpyxl`, `duckdb 2.0.1`, `polars 2.2.0`, `pandas`, `numpy`, `scipy`, `PyYAML`, `skills-ref 0.1.1`)**:
  - Command: `.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v`
  - Result: **47 passed, 0 failed, 0 errors, 0 skipped** across `test_suite.py` (12), `test_manifests.py` (4), `test_security.py` (6), `test_installer.py` (4), `test_tools.py` (4), `test_excel_powerbi.py` (5), `test_python_sql.py` (4), `test_integration.py` (2), `test_release.py` (1), and `test_runtime_analytics.py` (5).
- **Multi-Version Local Python Matrix (`3.10.22`, `3.11.18`, `3.12`, `3.13.18`, `3.14.10`)**:
  - Verified all 5 Python minor versions pass `47` unit tests (`skipped=6` where optional external packages are absent from standalone runtimes).
  - Fixed Python `3.10` `sqlite3.Warning` on multi-statement SQLite rejections in `sqlite_readonly.py` and `reconcile.py` (`sqlite3.ProgrammingError` parity across `3.10–3.14`).
  - Note: Official `skills-ref 0.1.1` requires `Python >=3.11` (`Requires-Python: >=3.11`), while all skills and core stdlib scripts support `Python >=3.10`.
- **Remote GitHub Actions CI (`https://github.com/satyearth/data-analysis-skills`, Run `47708909597` on commit `4c7e397`)**:
  - `test (ubuntu-latest, 3.10)`: **success**
  - `test (ubuntu-latest, 3.13)`: **success** (includes optional Excel deps, `skills-ref`, `ruff`, `pip-audit`)
  - `test (windows-latest, 3.10)`: **success**
  - `test (windows-latest, 3.13)`: **success** (includes optional Excel deps, `skills-ref`, `ruff`, `pip-audit`)
- **Native Excel Desktop COM Verification (`EXCEL.EXE` Office 16 via `win32com.client`)**:
  - Opened `sales_workbook.py` output (`sales.xlsx`): recalculated `Summary` (`rev=430.0`, `cost=258.0`, `profit=172.0`, `margin=0.4`).
  - Opened `csv_to_workbook.py --chart` output (`case_study_retail.csv` & `orders_edge_cases.csv`): caught and fixed `QA!B5` (`=ROWS(RetailData)` `#NAME?` -> `=ROWS(RetailData[order_id])`), then re-verified `charts=1`, `units_sum=10.0`, `cost_sum=320.0`, `qa_b4=6.0`, `qa_b5=6.0`, `qa_b6='MATCH'`, and leading-zero preservation (`'00101'`, `'00412'`).
  - Created and refreshed a real native **PivotTable** (`PivotCaches().Create` + `CreatePivotTable` on `SalesData` -> `East: 0.0 / 0.0`, `North: 250.0 / 150.0`, `South: 180.0 / 108.0`, `Grand Total: 430.0 / 258.0`).
  - Executed and refreshed a real native **Power Query (M)** query (`wb.Queries.Add` + `QueryTables.Add` via `Microsoft.Mashup.OleDb.1` reading `examples/sales.csv` with `Csv.Document`, `Table.PromoteHeaders`, `Table.TransformColumnTypes(..., "en-US")` -> `6` rows loaded with typed date and numbers).
- **Representative PBIP Validation**: `validate_pbip.py` passed strictly (`0` errors, `0` warnings) on [examples/pbip_sales](../examples/pbip_sales) (`3` tables, `7` measures, `2` relationships, marked `Date` table, `NorthOnly` RLS role).
- **Official Agent Skills Validator (`skills-ref 0.1.1`)**: `.\.venv\Scripts\agentskills.exe validate` → **5/5 Valid skill**.
- **Linter & Dependency Audit**: `ruff check .` and extended `ruff check --select F401,F811,F841,PIE,B,SIM,ARG,ERA001 .` → **All checks passed**; `.\.venv\Scripts\pip-audit.exe --local` and `-r requirements-optional.txt` → **No known vulnerabilities found**.
- **Full `10K`/`100K`/`1M` Benchmarks**: Measured real worker speed and OS peak RSS in [BENCHMARKS.md](BENCHMARKS.md) (`1M` `profile_csv --full --deep` in `30.13s` / `68.47 MiB`; `1M` `reconcile` in `19.04s` / `66.82 MiB`).
- **Release Packaging**: Reproducible `dist/data-analysis-agent-skills-v1.0.0-rc.1.zip` verified for deterministic SHA-256 across independent builds and clean archive-extracted `install.py` + `--verify`.
- **Host Integration Observed**: Antigravity IDE automatically discovered `AGENTS.md` and all 5 `.agents/skills/*/SKILL.md` manifests in this workspace.

## Not Yet Run / External Scope (Basis for Retaining `v1.0.0-rc.1`)
- **Native Power BI Desktop GUI**: `PBIDesktopStore.exe` is installed on Windows, but lacks a headless automation API; interactive import/refresh, DAX visual totals, cross-filtering, and *View as* RLS role tests require GUI interaction and remain **Not Run**.
- **Excel Desktop Interactive UI Features**: Interactive ribbon workflows (`Solver`, `Goal Seek` dialogs, `VBA`/`Office Scripts` execution, and slicer mouse clicks) remain **Not Run** interactively (PivotTable and Power Query M refresh passed via headless COM).
- **Live Codex & Antigravity Evaluations (`docs/EVALUATION.md`)**: `codex` CLI is not installed locally (and `wsl` has no registered distro); fresh-session multi-turn prompt evaluations (`E01`–`E11`) in both hosts require user-initiated fresh chat sessions and remain **Not Run**.
- No network requests are made by any bundled helper scripts.
