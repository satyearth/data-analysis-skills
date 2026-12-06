# Data Analysis Agent Skills

A lightweight, platform-independent collection of five open-standard [Agent Skills](https://agentskills.io/specification) for **cross-tool data analysis**, **Excel**, **Power BI**, **Python**, and **SQL**. Works across **OpenAI Codex**, **Google Antigravity**, **Claude Code**, **VS Code GitHub Copilot**, **Cursor**, **Gemini CLI**, and other Agent Skills-compatible agents.

## What These Skills Do & Why Install Them

General-purpose coding agents often introduce subtle analytical bugs: stripping leading zeros from string IDs (`00412` → `412`), reporting `0%` margin on zero revenue instead of `null`, silently amplifying totals across many-to-many joins, or losing decimal precision on currency.

Installing these skills gives your agent structured workflows, statistical and modeling references, QA checklists, and starter templates—plus optional local Python utilities—loaded progressively only when an analytical task matches.

## Skill Instructions vs. Optional Local Helpers

- **Skill instructions (`SKILL.md`, `references/`, `assets/`):** Pure Markdown guidance, formulas, DAX/Power Query patterns, SQL templates, and a starter notebook template. **Requires zero Python packages or runtime dependencies.**
- **Optional executable helpers (`scripts/`):** Focused Python 3.10+ CLI tools inside each skill for repeatable CSV profiling, cross-tool reconciliation, workbook inspection, SQL/PBIP linting, read-only SQLite/DuckDB queries, and notebook auditing.
- **Sample fixtures ([`examples/`](examples/)):** Small CSVs, SQL, and a static PBIP/TMDL structure fixture for trying prompts and scripts.

## Included Skills

| Skill | Coverage | Optional Scripts (`scripts/`) |
|---|---|---|
| [`data-analysis`](.agents/skills/data-analysis/SKILL.md) | Problem framing, EDA, math/stats, A/B testing, forecasting, viz, governance, reconciliation | `profile_csv.py`, `reconcile.py` |
| [`excel-analysis`](.agents/skills/excel-analysis/SKILL.md) | Formulas, dynamic arrays, `LET`/`LAMBDA`, Power Query M, Power Pivot, Solver, workbook QA | `csv_to_workbook.py`, `inspect_workbook.py`, `sales_workbook.py` |
| [`power-bi-analysis`](.agents/skills/power-bi-analysis/SKILL.md) | Star schema, DAX filter context, time intelligence, PBIP/PBIR/TMDL, RLS/OLS, VertiPaq | `validate_pbip.py` |
| [`python-analysis`](.agents/skills/python-analysis/SKILL.md) | NumPy, pandas, Polars, DuckDB, SciPy, statsmodels, scikit-learn, plotting, `.ipynb` audits | `analyze_csv.py`, `duckdb_query.py`, `inspect_notebook.py`, `sales_summary.py` |
| [`sql-analysis`](.agents/skills/sql-analysis/SKILL.md) | Joins, CTEs, windows, cohorts/funnels/RFM, 7-dialect matrix, SCD2, query tuning | `lint_sql.py`, `sqlite_readonly.py` |

## Agent Compatibility & Installation Paths

All five skills live once under [`.agents/skills/`](.agents/skills/) in standard `agentskills.io` layout (`SKILL.md`, `references/`, `assets/`, `scripts/`). Copy the folders into whichever scope your agent reads, or use `npx skills`:

| Agent / Host | Project-Level Path | Global / Personal Path | Invocation |
|---|---|---|---|
| **OpenAI Codex** ([docs](https://developers.openai.com/codex/skills)) | `.agents/skills/` | `~/.agents/skills/` | Auto, `$skill-name`, or `/skills` |
| **Google Antigravity** ([docs](https://antigravity.google/docs/skills)) | `.agents/skills/` | `~/.gemini/config/skills/` *(IDE also reads `~/.gemini/antigravity/skills/`)* | Auto or `/skill-name` |
| **Claude Code** ([docs](https://code.claude.com/docs/en/skills)) | `.claude/skills/` | `~/.claude/skills/` | Auto or `/skill-name` |
| **VS Code GitHub Copilot** ([docs](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference#_skill-locations)) | `.github/skills/` | `~/.copilot/skills/` | Auto or `/skill-name` |
| **Cursor** ([docs](https://cursor.com/docs/context/skills)) | `.agents/skills/` or `.cursor/skills/` | `~/.agents/skills/` or `~/.cursor/skills/` | Auto or `/` menu |
| **Gemini CLI** ([docs](https://geminicli.com/docs/cli/skills)) | `.agents/skills/` or `.gemini/skills/` | `~/.agents/skills/` or `~/.gemini/skills/` | Auto (`/skills list`, `/skills reload`) |
| **Other compatible agents** | Agent's project skills folder | Agent's user skills folder | Per host specification |

- **Project-level install** scopes skills to one repository (committable in Git for teams).
- **Global install** makes skills available across all projects on your machine.

## Installation Options

### Option 1: Standard `npx skills` CLI (Node.js)

Inspect available skills without installing:

```bash
npx skills add satyearth/data-analysis-skills --list
```

Install interactively for detected agents (or globally / selectively):

```bash
# Project-level install (interactive agent/skill prompt)
npx skills add satyearth/data-analysis-skills

# Global install, or install a single skill
npx skills add satyearth/data-analysis-skills -g
npx skills add satyearth/data-analysis-skills --skill sql-analysis
```

### Option 2: Git Clone or Direct `v1.0.0` Download + Folder Copy

First, get the files via **Git** or **direct ZIP download**:

```bash
# Git clone (published v1.0.0 release)
git clone --branch v1.0.0 https://github.com/satyearth/data-analysis-skills.git
cd data-analysis-skills
```

Without Git, download the [`v1.0.0` source ZIP](https://github.com/satyearth/data-analysis-skills/archive/refs/tags/v1.0.0.zip) from the [v1.0.0 Release](https://github.com/satyearth/data-analysis-skills/releases/tag/v1.0.0), unzip it, and open a terminal inside the extracted folder.

Next, copy the five skill folders from `.agents/skills/` to your chosen destination path from the compatibility table above:

#### Windows (PowerShell)

```powershell
# Choose one target path from the compatibility table:
#   Shared project (.agents):        "C:\Path\To\YourProject\.agents\skills"
#   Codex / Cursor / Gemini global:  "$HOME\.agents\skills"
#   Antigravity global:              "$HOME\.gemini\config\skills"
#   Claude Code (project / global):  "C:\Path\To\YourProject\.claude\skills"  |  "$HOME\.claude\skills"
#   VS Code Copilot (proj / global): "C:\Path\To\YourProject\.github\skills"  |  "$HOME\.copilot\skills"
$dest = "$HOME\.agents\skills"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item -Recurse -Force .\.agents\skills\* $dest
```

#### macOS / Linux (Bash / Zsh)

```bash
# Choose one target path from the compatibility table:
#   Shared project (.agents):        "/path/to/your-project/.agents/skills"
#   Codex / Cursor / Gemini global:  "$HOME/.agents/skills"
#   Antigravity global:              "$HOME/.gemini/config/skills"
#   Claude Code (project / global):  "/path/to/your-project/.claude/skills"  |  "$HOME/.claude/skills"
#   VS Code Copilot (proj / global): "/path/to/your-project/.github/skills"  |  "$HOME/.copilot/skills"
DEST="$HOME/.agents/skills"
mkdir -p "$DEST"
cp -R .agents/skills/* "$DEST/"
```

To install only selected skills, replace `*` with a specific folder (such as `.agents/skills/sql-analysis`). Start a new agent session if your host does not reload added skills automatically.

## Explicit Invocation & Example Prompts

Describe your task naturally to trigger matching skills automatically, or invoke explicitly (`$skill-name` in Codex, `/skill-name` in Antigravity, Claude Code, VS Code Copilot, or Cursor):

| Skill | Prompt Example |
|---|---|
| `data-analysis` | `Use data-analysis to profile examples/orders_edge_cases.csv for leading-zero IDs, sentinel strings, missing costs, and duplicate order rows.` |
| `excel-analysis` | `Use excel-analysis to convert examples/case_study_retail.csv into an XLSX workbook with dynamic summary formulas, formatting, and a chart.` |
| `power-bi-analysis` | `Use power-bi-analysis to design a star schema, CALENDAR date table, and DIVIDE-safe revenue and YoY margin measures for retail orders.` |
| `python-analysis` | `Use python-analysis to summarize examples/sales.csv using Decimal totals and audit .agents/skills/python-analysis/assets/eda_template.ipynb.` |
| `sql-analysis` | `Use sql-analysis to review examples/sales.sql for null traps and convert it into a PostgreSQL monthly cohort retention query.` |

### Running Optional Helper Scripts Directly

Core helpers run with **Python 3.10+ standard library**:

```bash
python .agents/skills/data-analysis/scripts/profile_csv.py examples/orders_edge_cases.csv --deep
python .agents/skills/data-analysis/scripts/reconcile.py examples/sales.csv examples/sales.csv --sum-cols revenue,cost --key-cols order_id --fail-on-mismatch
python .agents/skills/power-bi-analysis/scripts/validate_pbip.py examples/pbip_sales --fail-on-error --strict
python .agents/skills/python-analysis/scripts/analyze_csv.py kpi examples/sales.csv --group-by region --metric cost --denominator revenue
python .agents/skills/python-analysis/scripts/inspect_notebook.py .agents/skills/python-analysis/assets/eda_template.ipynb --fail-on-risk
python .agents/skills/sql-analysis/scripts/lint_sql.py examples/sales.sql --fail-on-error --strict
```

With optional Excel packages installed, generate and inspect `.xlsx` files locally:

```bash
python .agents/skills/excel-analysis/scripts/csv_to_workbook.py examples/case_study_retail.csv retail.xlsx --chart
python .agents/skills/excel-analysis/scripts/inspect_workbook.py retail.xlsx
```

## Optional Dependencies

- **Skill instructions only:** No Python dependencies required.
- **Core helper scripts:** Python 3.10+ standard library only (`inspect_workbook.py` also includes a stdlib XML fallback).
- **Optional Excel libraries ([`requirements-optional.txt`](requirements-optional.txt)):** Lists `XlsxWriter>=3.2,<4` and `openpyxl>=3.1,<4`, used by `csv_to_workbook.py`, `sales_workbook.py`, and `openpyxl` mode in `inspect_workbook.py`:
  ```bash
  pip install -r requirements-optional.txt
  ```
- **Optional DuckDB (`duckdb`):** Not included in `requirements-optional.txt`. Install `pip install duckdb` only to run `.agents/skills/python-analysis/scripts/duckdb_query.py` (otherwise it raises an informative `ImportError`).
- **Other Python data libraries:** [`python-analysis`](.agents/skills/python-analysis/references/libraries.md) includes guidance for `pandas`, `polars`, `numpy`, `scipy`, `statsmodels`, and `scikit-learn` when installed in your own project environment.

## Standard Compatibility vs. Verified Runtime Behavior

- **Verified in this repository:**
  - All `5` `SKILL.md` manifests conform to the `agentskills.io` specification (`agentskills validate` passes on every skill in GitHub Actions CI and local checks).
  - All `10` consolidated unit and security tests pass in [`tests/`](tests/), verifying script behavior, link integrity, CSV bounds, SQLite read-only/authorizer checks, formula-prefix quoting, XML DTD/zip-traversal/zip-ratio guards, and `.ipynb`/PBIP/SQL static checks.
  - `npx skills add satyearth/data-analysis-skills --list` cleanly discovers all `5` skills from the public GitHub repository.
- **Standards-based compatibility (not runtime-tested across every client):**
  - Cross-agent compatibility with Codex, Antigravity, Claude Code, VS Code GitHub Copilot, Cursor, and Gemini CLI is established via `agentskills.io` spec compliance and official vendor documentation rather than automated end-to-end suites inside each client application.
- **Practical limitations:**
  - Generated `.xlsx` formulas are stored un-recalculated until opened in Excel or LibreOffice Calc; PivotTables and Power Query refreshes require Microsoft Excel Desktop.
  - [`validate_pbip.py`](.agents/skills/power-bi-analysis/scripts/validate_pbip.py) checks static text structure only ([`examples/pbip_sales/`](examples/pbip_sales/) has no loaded data partitions); visual rendering, refresh, DAX evaluation, and RLS require Power BI Desktop on Windows.
  - Script input/read-only guardrails reduce risks in the bundled scripts themselves; they are not an OS sandbox, and your AI host sends read workspace context to its configured model provider.

## Local Test Check & License

```bash
python -m unittest discover -s tests -v
```

Licensed under the [MIT License](LICENSE).
