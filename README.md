# Data Analysis Agent Skills

A lightweight, local-first collection of five [Agent Skills](https://agentskills.io/specification) for **Excel**, **Power BI**, **Python**, **SQL**, and **Cross-Tool Data Analysis**, compatible with **Codex** and **Antigravity**.

## Included Skills

| Skill | Coverage | Bundled Helpers (`scripts/`) |
|---|---|---|
| [`data-analysis`](.agents/skills/data-analysis/SKILL.md) | Framing, EDA, math/stats, A/B testing, forecasting, viz, governance, reconciliation | `profile_csv.py`, `reconcile.py` |
| [`excel-analysis`](.agents/skills/excel-analysis/SKILL.md) | Formulas, dynamic arrays, `LET`/`LAMBDA`, Power Query M, Power Pivot, Solver, QA | `csv_to_workbook.py`, `inspect_workbook.py`, `sales_workbook.py` |
| [`power-bi-analysis`](.agents/skills/power-bi-analysis/SKILL.md) | Star schema, DAX context, time intelligence, PBIP/PBIR/TMDL, RLS/OLS, VertiPaq | `validate_pbip.py` |
| [`python-analysis`](.agents/skills/python-analysis/SKILL.md) | NumPy, pandas, Polars, DuckDB, SciPy, statsmodels, sklearn, viz, `.ipynb` safety | `analyze_csv.py`, `duckdb_query.py`, `inspect_notebook.py`, `sales_summary.py` |
| [`sql-analysis`](.agents/skills/sql-analysis/SKILL.md) | Joins, CTEs, window SQL, cohorts/funnels/RFM, 7-dialect matrix, SCD2, safety | `lint_sql.py`, `sqlite_readonly.py` |

## Installation (Codex & Antigravity)

Copy the skill folders from `.agents/skills/` into your workspace or user skills directory—no installer required:

- **Project-local (Codex & Antigravity)**: copy `.agents/skills/` into `<your-project>/.agents/skills/`:
  ```powershell
  Copy-Item -Recurse .\.agents\skills\* "C:\Path\To\YourProject\.agents\skills\"
  ```
  ```bash
  mkdir -p /path/to/your-project/.agents/skills
  cp -R .agents/skills/* /path/to/your-project/.agents/skills/
  ```
- **User-level**:
  - **Codex**: copy the folders under `.agents/skills/` to `~/.codex/skills/` (or `$CODEX_HOME/skills/`).
  - **Antigravity**: copy the folders under `.agents/skills/` to `~/.gemini/config/skills/`.

## Usage & Local Helper Scripts

Ask your agent directly (for example: `Use data-analysis to profile examples/orders_edge_cases.csv`) or call the bundled Python 3.10+ stdlib helpers locally:

```bash
python .agents/skills/data-analysis/scripts/profile_csv.py examples/orders_edge_cases.csv --deep
python .agents/skills/data-analysis/scripts/reconcile.py examples/sales.csv examples/sales.csv --sum-cols revenue,cost --key-cols order_id --fail-on-mismatch
python .agents/skills/excel-analysis/scripts/csv_to_workbook.py examples/case_study_retail.csv retail.xlsx --chart
python .agents/skills/excel-analysis/scripts/inspect_workbook.py retail.xlsx
python .agents/skills/power-bi-analysis/scripts/validate_pbip.py examples/pbip_sales --fail-on-error --strict
python .agents/skills/python-analysis/scripts/analyze_csv.py kpi examples/sales.csv --group-by region --metric cost --denominator revenue
python .agents/skills/python-analysis/scripts/inspect_notebook.py .agents/skills/python-analysis/assets/eda_template.ipynb --fail-on-risk
python .agents/skills/sql-analysis/scripts/lint_sql.py examples/sales.sql --fail-on-error --strict
```

## Optional Dependencies & Security

- **Optional Packages**: Skill loading requires zero Python packages. Core scripts use Python 3.10+ stdlib; optional XLSX workbook helpers (`XlsxWriter`, `openpyxl`) are listed in [requirements-optional.txt](requirements-optional.txt), and `duckdb_query.py` uses `duckdb` when installed.
- **Security**: Scripts make no network calls, treat dataset/workbook/notebook contents as untrusted, prevent spreadsheet formula injection (`=`, `+`, `-`, `@`, `\t`, `\r`), guard read-only SQLite/DuckDB execution, and reject XML DTD/XXE, zip-ratio bombs, and zip/symlink traversal.
- **Validation**: `python -m unittest discover -s tests -v`

## License

Licensed under the [MIT License](LICENSE).
