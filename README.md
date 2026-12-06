# Data Analysis Agent Skills · v0.1.0

A portable first release of five skills for Excel, Power BI, Python, SQL and cross-tool data analysis. Uses the open Agent Skills format and progressive disclosure. No mandatory paid API, external service or AI SDK. Your agent host still needs its own access and may process prompts remotely. Do not use sensitive data in remote environments without authorization.

## Install
Extract the complete ZIP. Python 3.10+ is needed for the installer and helpers, not for instruction-only skills. Open a terminal in the extracted folder and run:

```powershell
python install.py "C:\Users\YourName\MyProject"
```

Or manually copy all five folders from `.agents/skills/` into your existing project's `.agents/skills/`. If a destination skill exists, the installer refuses the operation rather than replacing it. Open/reopen the destination workspace in Codex or Antigravity. If using this extracted directory as your workspace, no installation is needed. The master skill can locate its four siblings.

## Invoke
Common prompt: `Use the data-analysis skill. Inspect my sales dataset, define KPIs, validate calculations, and prepare the requested report.`

Specialized names: `excel-analysis`, `power-bi-analysis`, `python-analysis`, `sql-analysis`. Use the host's skill picker or request by exact name. Antigravity supports `/data-analysis` on supported surfaces; Codex invocation depends on the surface (skill picker or `$data-analysis` where supported).

## Try the sample
From the extracted root:

```shell
python .agents/skills/data-analysis/scripts/profile_csv.py examples/sales.csv
python .agents/skills/python-analysis/scripts/sales_summary.py examples/sales.csv
python -m unittest discover -s tests -v
```

Optional Excel demonstration (install XlsxWriter in your own environment first):

```shell
python .agents/skills/excel-analysis/scripts/sales_workbook.py examples/sales.csv sales-report.xlsx
```

For SQLite see `examples/sales.sql` and the test fixture in `tests/test_suite.py`. For Power BI import the sample CSV into Desktop, rename the table and columns to match the included DAX, create a Date dimension, then use the report spec and theme. The Power BI assets are templates, not a PBIX/PBIP file.

## Scope
Skills instruct an agent to perform tasks; they do not guarantee correctness or confer application, database or network access. The scripts implement bounded CSV profiling, a sample sales summary, a sample XLSX report, and read-only SQLite queries. They are not universal ETL/BI engines. Native Excel pivots, VBA, Power Query refresh, Power BI rendering and host activation require verification in the relevant applications. The reference library is a compact practical foundation, not an exhaustive course. No GitHub or PyPI publication has been performed.

## Optional integrations
SatyArt and SatyPDF can be used only if already installed, explicitly requested and verified against their local documentation. No dependencies on them are included. No mandatory third-party integration.

## Standards and documentation
- https://agentskills.io/specification
- https://developers.openai.com/codex/skills
- https://antigravity.google/docs/skills
- https://learn.microsoft.com/power-bi/developer/projects/projects-overview

## Testing
See `docs/VALIDATION.md` for what was actually tested and `docs/EVALUATION.md` for manual agent evaluation cases. No native Windows or agent-runtime testing was performed during packaging.
