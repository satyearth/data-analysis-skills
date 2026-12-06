# Data Analysis Agent Skills

A lightweight, open-standard ([Agent Skills specification](https://agentskills.io/specification)) collection of five modular skills for **cross-tool data analysis**, **Excel**, **Power BI**, **Python**, and **SQL**—built for **OpenAI Codex** and **Google Antigravity**.

## Why Install These Skills?

General-purpose coding agents often make subtle analytical mistakes: stripping leading zeros from string IDs (`00412` → `412`), reporting `0%` margin when revenue is zero instead of `null`, silently amplifying rows on many-to-many joins, or rounding currency with floats.

These skills give your agent concise analytical workflows, domain references, checklists, and templates—plus optional local Python helpers—while using progressive disclosure so only the activated skill loads into context.

## Skill Instructions vs. Optional Helpers

- **Skill instructions (`SKILL.md`, `references/`, `assets/`):** Pure Markdown guidance, formulas, DAX/M patterns, SQL templates, and notebook templates. **No Python environment or packages are required** if you only want agent guidance.
- **Optional executable helpers (`scripts/`):** Focused Python 3.10+ command-line utilities that you or your agent can run locally for deterministic profiling, reconciliation, SQL/PBIP linting, workbook inspection, or notebook safety audits.
- **Sample fixtures ([`examples/`](examples/)):** Small CSVs, a SQLite query sample, and a static PBIP/TMDL structure fixture for testing prompts and scripts.

## Included Skills

| Skill | Focus & Domain Knowledge | Optional Scripts (`scripts/`) |
|---|---|---|
| [`data-analysis`](.agents/skills/data-analysis/SKILL.md) | Problem framing, EDA, statistics, A/B testing, forecasting, visualization, governance, reconciliation | `profile_csv.py`, `reconcile.py` |
| [`excel-analysis`](.agents/skills/excel-analysis/SKILL.md) | Formulas, dynamic arrays, `LET`/`LAMBDA`, Power Query M, Power Pivot, Solver, workbook QA | `csv_to_workbook.py`, `inspect_workbook.py`, `sales_workbook.py` |
| [`power-bi-analysis`](.agents/skills/power-bi-analysis/SKILL.md) | Star schema, DAX filter context, time intelligence, PBIP/PBIR/TMDL, RLS/OLS, VertiPaq | `validate_pbip.py` |
| [`python-analysis`](.agents/skills/python-analysis/SKILL.md) | NumPy, pandas, Polars, DuckDB, SciPy, statsmodels, scikit-learn, plotting, `.ipynb` safety | `analyze_csv.py`, `duckdb_query.py`, `inspect_notebook.py`, `sales_summary.py` |
| [`sql-analysis`](.agents/skills/sql-analysis/SKILL.md) | Joins, CTEs, window functions, cohorts/funnels/RFM, 7-dialect matrix, SCD2, tuning | `lint_sql.py`, `sqlite_readonly.py` |

## Download

Choose either option to get the repository locally:

- **Git clone (`v1.0.0` release):**
  ```bash
  git clone --branch v1.0.0 https://github.com/satyearth/data-analysis-skills.git
  cd data-analysis-skills
  ```
- **Direct download (no Git required):**
  Download the [`v1.0.0` source ZIP](https://github.com/satyearth/data-analysis-skills/archive/refs/tags/v1.0.0.zip) from the [v1.0.0 GitHub Release](https://github.com/satyearth/data-analysis-skills/releases/tag/v1.0.0), extract it, and open a terminal inside the extracted folder.

## Installation (Codex & Antigravity)

You can install skills **per project** (recommended for team repos) or **globally** (for all projects on your machine).

### Which Scope Should You Pick?

| Scope | Path | Behavior |
|---|---|---|
| **Project-level** (Codex & Antigravity) | `<your-project>/.agents/skills/` | Shared in Git; automatically discovered in that repository. |
| **Global — OpenAI Codex** | `~/.agents/skills/` (`$HOME/.agents/skills/`) | Personal skills available across all projects in Codex CLI, IDE, and app ([Codex docs](https://developers.openai.com/codex/skills)). |
| **Global — Google Antigravity** | `~/.gemini/config/skills/` | Shared across Antigravity App, CLI, and IDE ([Antigravity docs](https://antigravity.google/docs/skills); IDE also checks `~/.gemini/antigravity/skills/`). |

Run the copy commands from inside the downloaded `data-analysis-skills` directory:

#### Windows (PowerShell)

```powershell
# 1. Project-level install (works for both Codex and Antigravity)
$target = "C:\Path\To\YourProject\.agents\skills"
New-Item -ItemType Directory -Force -Path $target | Out-Null
Copy-Item -Recurse -Force .\.agents\skills\* $target

# 2a. Global install for OpenAI Codex ($HOME\.agents\skills)
$codexGlobal = "$HOME\.agents\skills"
New-Item -ItemType Directory -Force -Path $codexGlobal | Out-Null
Copy-Item -Recurse -Force .\.agents\skills\* $codexGlobal

# 2b. Global install for Google Antigravity ($HOME\.gemini\config\skills)
$agyGlobal = "$HOME\.gemini\config\skills"
New-Item -ItemType Directory -Force -Path $agyGlobal | Out-Null
Copy-Item -Recurse -Force .\.agents\skills\* $agyGlobal
```

#### macOS / Linux (Bash / Zsh)

```bash
# 1. Project-level install (works for both Codex and Antigravity)
mkdir -p /path/to/your-project/.agents/skills
cp -R .agents/skills/* /path/to/your-project/.agents/skills/

# 2a. Global install for OpenAI Codex
mkdir -p ~/.agents/skills
cp -R .agents/skills/* ~/.agents/skills/

# 2b. Global install for Google Antigravity
mkdir -p ~/.gemini/config/skills
cp -R .agents/skills/* ~/.gemini/config/skills/
```

To install only specific skills, copy individual subfolders instead of `*` (for example, `.\.agents\skills\sql-analysis`). Restart or open a new session if your host does not hot-reload added skills (in Antigravity CLI, run `/skills reload`).

## Usage & Example Prompts

Both hosts trigger skills **automatically** when your request matches a skill description, or **explicitly**:

- **OpenAI Codex:** Type `$skill-name` (Codex CLI / IDE extension), use `/skills`, or `@` in ChatGPT.
- **Google Antigravity:** Type `/skill-name` directly in chat.

| Skill | Explicit Invocation | Example Prompt |
|---|---|---|
| `data-analysis` | `$data-analysis` / `/data-analysis` | `Profile examples/orders_edge_cases.csv for leading-zero IDs, sentinels, and duplicates, and reconcile revenue across SQL and Excel.` |
| `excel-analysis` | `$excel-analysis` / `/excel-analysis` | `Turn examples/case_study_retail.csv into an XLSX workbook with dynamic summary formulas, formatting checks, and a chart.` |
| `power-bi-analysis` | `$power-bi-analysis` / `/power-bi-analysis` | `Design a star schema, CALENDAR date table, and DIVIDE-safe revenue and YoY margin measures for a retail orders fact table.` |
| `python-analysis` | `$python-analysis` / `/python-analysis` | `Summarize examples/sales.csv using Decimal totals and check .agents/skills/python-analysis/assets/eda_template.ipynb before execution.` |
| `sql-analysis` | `$sql-analysis` / `/sql-analysis` | `Review examples/sales.sql for null-division or grain bugs and convert it into a PostgreSQL cohort retention query.` |

### Running Optional Local Helper Scripts

All core helpers run with **Python 3.10+ standard library**:

```bash
python .agents/skills/data-analysis/scripts/profile_csv.py examples/orders_edge_cases.csv --deep
python .agents/skills/data-analysis/scripts/reconcile.py examples/sales.csv examples/sales.csv --sum-cols revenue,cost --key-cols order_id --fail-on-mismatch
python .agents/skills/power-bi-analysis/scripts/validate_pbip.py examples/pbip_sales --fail-on-error --strict
python .agents/skills/python-analysis/scripts/analyze_csv.py kpi examples/sales.csv --group-by region --metric cost --denominator revenue
python .agents/skills/python-analysis/scripts/inspect_notebook.py .agents/skills/python-analysis/assets/eda_template.ipynb --fail-on-risk
python .agents/skills/sql-analysis/scripts/lint_sql.py examples/sales.sql --fail-on-error --strict
```

With optional Excel packages installed (`requirements-optional.txt`), you can also generate workbooks locally:

```bash
python .agents/skills/excel-analysis/scripts/csv_to_workbook.py examples/case_study_retail.csv retail.xlsx --chart
python .agents/skills/excel-analysis/scripts/inspect_workbook.py retail.xlsx
```

## Optional Dependencies

- **Zero dependencies required for skill discovery/instructions:** Markdown skills, references, and templates require no Python packages.
- **Python 3.10+ standard library:** Powers `profile_csv.py`, `reconcile.py`, `validate_pbip.py`, `analyze_csv.py`, `sales_summary.py`, `inspect_notebook.py`, `lint_sql.py`, `sqlite_readonly.py`, and stdlib XML inspection in `inspect_workbook.py`.
- **Optional Excel workbook packages ([`requirements-optional.txt`](requirements-optional.txt)):** Lists `XlsxWriter>=3.2,<4` and `openpyxl>=3.1,<4`, required only by `csv_to_workbook.py` and `sales_workbook.py` to write `.xlsx` files (and for `openpyxl` mode in `inspect_workbook.py`):
  ```bash
  pip install -r requirements-optional.txt
  ```
- **Optional DuckDB (`duckdb` package):** Not listed in `requirements-optional.txt`. Install `pip install duckdb` only if you want to run `python .agents/skills/python-analysis/scripts/duckdb_query.py query.sql --allow-local-files` (without `duckdb`, the script exits with a clear `ImportError` explaining the missing package).
- **Broader Python analytics libraries:** Reference guides in [`python-analysis`](.agents/skills/python-analysis/references/libraries.md) cover `pandas`, `polars`, `numpy`, `scipy`, `statsmodels`, and `scikit-learn` for code you or your agent write in your own project environment.

## Limitations & Scope

- **Static templates vs. desktop apps:** Scripted `.xlsx` files store un-recalculated Excel formulas until opened in Microsoft Excel (or LibreOffice Calc); PivotTables and Power Query M refreshes require Excel Desktop. Power BI checks in `validate_pbip.py` perform offline static linting only ([`examples/pbip_sales/`](examples/pbip_sales/) is a lightweight structure fixture without data partitions)—data refresh, visual rendering, DAX evaluation, and RLS verification require Power BI Desktop on Windows.
- **Script guardrails are not a sandbox:** Bundled scripts make no network requests, enforce configurable row/field bounds, prefix spreadsheet formula characters (`=`, `+`, `-`, `@`, `\t`, `\r`) when exporting text cells, open SQLite read-only (`mode=ro` plus authorizer checks), block XML DTD/XXE and zip path-traversal/compression-ratio anomalies, and flag risky constructs in `.ipynb`/SQL inputs. They reduce common hazards inside the helper scripts but do not sandbox arbitrary code executed by your agent or user shell.
- **Host data handling:** Codex and Antigravity still transmit prompts and inspected workspace context to your configured AI provider under that client's privacy settings.
- **Test coverage:** Repository CI validates all `5` skill manifests (`agentskills validate`) and the `10` consolidated unit/security tests in [`tests/`](tests/); Power BI Desktop GUI checks and live end-to-end multi-turn host benchmarks are outside automated CI.

## Development Check & License

Run the local test suite after edits:

```bash
python -m unittest discover -s tests -v
```

Licensed under the [MIT License](LICENSE).
