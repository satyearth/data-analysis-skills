# Data Analysis Agent Skills · v1.0.0-rc.1

A portable, local-first, open-source suite of five skills for **Excel**, **Power BI**, **Python**, **SQL**, and **Cross-Tool Data Analysis** from beginner to advanced. Built on the official [Agent Skills specification](https://agentskills.io/specification) with progressive disclosure, minimal startup token overhead, and zero mandatory paid APIs.

> **Privacy notice:** Your AI host (Codex or Antigravity) still requires its own model access and may process prompts remotely; do not expose sensitive data in remote environments without authorization.

---

## Included Skills & Capabilities

| Skill | Focus & Coverage | Bundled Local Utilities (`scripts/`) |
|---|---|---|
| [`data-analysis`](.agents/skills/data-analysis/SKILL.md) | Framing, EDA, math/stats, experimentation, causality, forecasting, visuals, governance, reconciliation | [profile_csv.py](.agents/skills/data-analysis/scripts/profile_csv.py) (`--deep`), [reconcile.py](.agents/skills/data-analysis/scripts/reconcile.py) |
| [`excel-analysis`](.agents/skills/excel-analysis/SKILL.md) | Formulas, dynamic arrays, `LET`/`LAMBDA`, Power Query M, Power Pivot, Solver, dashboards, workbook QA | [inspect_workbook.py](.agents/skills/excel-analysis/scripts/inspect_workbook.py), [csv_to_workbook.py](.agents/skills/excel-analysis/scripts/csv_to_workbook.py), [sales_workbook.py](.agents/skills/excel-analysis/scripts/sales_workbook.py) |
| [`power-bi-analysis`](.agents/skills/power-bi-analysis/SKILL.md) | Star schema, DAX context, time intelligence, calculation groups, PBIP/PBIR/TMDL, RLS/OLS, VertiPaq | [validate_pbip.py](.agents/skills/power-bi-analysis/scripts/validate_pbip.py) |
| [`python-analysis`](.agents/skills/python-analysis/SKILL.md) | NumPy, pandas, Polars, DuckDB, PyArrow, SciPy, statsmodels, sklearn, viz, `.ipynb` safety | [inspect_notebook.py](.agents/skills/python-analysis/scripts/inspect_notebook.py), [analyze_csv.py](.agents/skills/python-analysis/scripts/analyze_csv.py), [duckdb_query.py](.agents/skills/python-analysis/scripts/duckdb_query.py), [sales_summary.py](.agents/skills/python-analysis/scripts/sales_summary.py) |
| [`sql-analysis`](.agents/skills/sql-analysis/SKILL.md) | Joins, CTEs, recursive/window SQL, cohorts/funnels/RFM, 7-dialect matrix, SCD2, plans, safety | [lint_sql.py](.agents/skills/sql-analysis/scripts/lint_sql.py), [sqlite_readonly.py](.agents/skills/sql-analysis/scripts/sqlite_readonly.py) |

---

## Installation (Codex & Antigravity)
Python 3.10+ is required for `install.py` and local helper scripts (instruction-only `SKILL.md` loading needs no Python).

```powershell
# Project-local install into a workspace (.agents/skills/)
python install.py "C:\Users\YourName\MyProject" --with-agents-md

# Preview changes, install specific skills only, update atomically, verify, or uninstall
python install.py "C:\Users\YourName\MyProject" --dry-run
python install.py "C:\Users\YourName\MyProject" --skills excel-analysis,sql-analysis
python install.py "C:\Users\YourName\MyProject" --update --verify
python install.py "C:\Users\YourName\MyProject" --uninstall

# User-level install (Codex uses $CODEX_HOME/skills or ~/.codex/skills; Antigravity uses ~/.gemini/config/skills)
python install.py --scope user --host codex
python install.py --scope user --host antigravity
```

Existing unrelated user skills are never overwritten or deleted; symlinked target paths are refused.

## Usage & Sample Workflows
- **Activate**: Ask `Use the data-analysis skill to profile examples/case_study_retail.csv and reconcile SQLite and Excel totals.` (Antigravity supports `/data-analysis`; Codex supports `$data-analysis` or skill picker.)
- **Run local helpers directly**:
  ```shell
  python .agents/skills/data-analysis/scripts/profile_csv.py examples/orders_edge_cases.csv --deep
  python .agents/skills/data-analysis/scripts/reconcile.py examples/sales.csv examples/sales.csv --sum-cols revenue,cost --key-cols order_id --fail-on-mismatch
  python .agents/skills/sql-analysis/scripts/lint_sql.py examples/sales.sql --fail-on-error --strict
  python .agents/skills/python-analysis/scripts/analyze_csv.py kpi examples/sales.csv --group-by region --metric cost --denominator revenue
  python -m unittest discover -s tests -v
  ```

## Compatibility, Security & Known Limitations
- **Cross-Platform**: Validated on Windows (Python 3.14.10) across pure Python stdlib and optional `XlsxWriter`/`openpyxl`; GitHub Actions CI workflow covers `ubuntu-latest` & `windows-latest` (`3.10`, `3.13`).
- **Security**: Treats data/comments/formulas/metadata/notebooks as untrusted; prevents formula injection, SQL mutations/`zeroblob` DoS, XML DTD/XXE, zip path traversal, and accidental overwrites.
- **Optional Integrations**: `XlsxWriter`, `openpyxl`, `duckdb`, `polars`, and optional `SatyArt`/`SatyPDF` are never mandatory.
- **Release-Candidate Caveats**: Native Excel Desktop recalculation/pivots, Power BI Desktop rendering/RLS, and live Codex/Antigravity evaluations are **not run** in local CLI verification. See [docs/VALIDATION.md](docs/VALIDATION.md), [docs/EVALUATION.md](docs/EVALUATION.md), and [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md).

## License & Documentation
Licensed under the [MIT License](LICENSE).

- Governance & Spec: [AGENTS.md](AGENTS.md) · [CHANGELOG.md](CHANGELOG.md) · [docs/AUDIT.md](docs/AUDIT.md) · [docs/BLUEPRINT.md](docs/BLUEPRINT.md)
- Roadmap & Verification: [docs/ROADMAP.md](docs/ROADMAP.md) · [docs/PROGRESS.md](docs/PROGRESS.md) · [docs/VALIDATION.md](docs/VALIDATION.md) · [docs/BENCHMARKS.md](docs/BENCHMARKS.md) · [docs/EVALUATION.md](docs/EVALUATION.md) · [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md)
