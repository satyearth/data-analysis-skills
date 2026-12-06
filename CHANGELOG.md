# Changelog

All notable changes to **Data Analysis Agent Skills** are documented in this file.

## [1.0.0-rc.1] — 2026-12-07 (Release Candidate)

### Added
- **Sample PBIP Project (`examples/pbip_sales/`)**: Representative `Sales.pbip`, `definition.pbir`, `AnalystSlate.json`, `model.tmdl`, `relationships.tmdl`, `FactSales.tmdl`, `Date.tmdl`, `DimRegion.tmdl`, and `NorthOnly.tmdl` role validated strictly by `validate_pbip.py`.
- **Excel Chart Generation**: Optional `--chart` column chart support in `csv_to_workbook.py`, verified natively via Excel Desktop COM alongside structured column escaping and `QA!B5` `=ROWS(Table[col])` reconciliation.
- **Core & Cross-Tool (`data-analysis`)**:
  - `scripts/reconcile.py` for local cross-tool reconciliation across CSV, JSON, read-only SQLite, and optional XLSX (`Decimal` sums, string-preserved hashed key overlap, nulls, grouped totals).
  - Expanded `profile_csv.py --deep` mode (type inference, leading-zero ID flags, sentinel counts, candidate unique-key detection, date range, exact `Decimal` min/max/mean, bounded IQR/Tukey outliers).
  - Beginner-to-advanced references across data quality/EDA, math/statistics, experimentation/causality, time-series forecasting, visualization/reporting, domain metrics, and governance.
  - Edge-case and golden retail case-study fixtures (`examples/orders_edge_cases.csv`, `examples/customers_dim.csv`, `examples/case_study_retail.csv`, `examples/case_study_golden.json`).
- **Excel (`excel-analysis`)**:
  - `scripts/inspect_workbook.py` read-only static `.xlsx`/`.xlsm` inspector (`openpyxl` + pure stdlib XML/zipfile fallback with DTD/XXE and zip-traversal defenses).
  - `scripts/csv_to_workbook.py` schema-independent CSV-to-XLSX converter with `Data`, `Summary`, and `QA` tabs and formula-injection protection.
  - Expanded references & assets (`formula-catalog.md`, `pq-patterns.pq`, `workbook-qa-checklist.md`).
- **Power BI (`power-bi-analysis`)**:
  - `scripts/validate_pbip.py` static PBIP/PBIR/TMDL/theme/DAX/M validator (JSON checks, TMDL indentation & active-relationship checks, `DIVIDE`/`IFERROR`/balance DAX lint, M secret checks).
  - Expanded DAX/modeling, PBIP/TMDL, and report/RLS/performance references plus `date-table.dax`, `m-starters.pq`, `rls-patterns.dax`, and `visualStyles` theme defaults.
- **Python (`python-analysis`)**:
  - `scripts/inspect_notebook.py` static `.ipynb` security and execution-order auditor.
  - `scripts/analyze_csv.py` schema-independent stdlib KPI, Welch's `t` / Cohen's `d` / Mann-Whitney `U`, and Pearson/Spearman analyzer.
  - `scripts/duckdb_query.py` guarded read-only local DuckDB runner (optional `duckdb` with graceful missing-package fallback).
  - Added `statistics-ml.md` and `assets/eda_template.ipynb`.
- **SQL (`sql-analysis`)**:
  - `scripts/lint_sql.py` static SQL safety, null-trap, sargability, and dialect-marker linter.
  - Added `references/dialects.md` (7-dialect matrix) and `assets/kpi-reconciliation-template.sql`.
- **Governance, Testing & Packaging**:
  - Finalized MIT `LICENSE`, `AGENTS.md`, `pyproject.toml`, `.github/workflows/ci.yml`, `package_release.py`, and test suites (`test_manifests.py`, `test_security.py`, `test_installer.py`, `test_tools.py`, `test_excel_powerbi.py`, `test_python_sql.py`, `test_integration.py`, `test_release.py`, `tests/benchmark.py`).

### Changed
- Optimized `profile_csv.py --full --deep` and `reconcile.py` with streaming ingestion, per-column low-cardinality bypass, and sequential disk-backed SQLite hash spill (full `1,000,000`-row verification at `~67–68 MiB` OS peak RSS).
- Upgraded `install.py` with `--scope project|user`, `--host agents|codex|antigravity` (`$CODEX_HOME` support), `--skills` subset installs, `--dry-run`, atomic rollback `--update`, `--verify`, `--uninstall`, and `--with-agents-md`.
- Deduplicated repeated guardrail boilerplate across specialized `SKILL.md` files while keeping every skill standalone-portable and compliant with `agentskills.io` (`skills-ref 0.1.1`).

### Fixed
- Fixed Windows `PermissionError [WinError 32]` in `tests/test_suite.py` (`test_sql`) by closing `sqlite3.Connection` explicitly.
- Hardened CSV field size/limit bounds, SQLite `zeroblob`/`randomblob` DoS protections, and parameter validation across helper CLIs.

## [0.1.0] — Initial Baseline
- Initial five skills (`data-analysis`, `excel-analysis`, `power-bi-analysis`, `python-analysis`, `sql-analysis`), basic sample scripts, and 12 unit tests.
