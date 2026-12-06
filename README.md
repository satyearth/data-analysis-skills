# Data Analysis Agent Skills · v0.1.0

A portable suite of five skills for Excel, Power BI, Python, SQL, and cross-tool data analysis. Built on the open [Agent Skills specification](https://agentskills.io/specification) with progressive disclosure, local-first execution, and zero mandatory paid APIs. Your agent host still requires its own model access and may process prompts remotely; do not use sensitive data in remote environments without authorization.

## Install
Python 3.10+ is required for the installer and helper scripts, not for instruction-only skills. From the repository root:

```powershell
# Project-local install into an existing workspace
python install.py "C:\Users\YourName\MyProject"

# Preview without writing files, include AGENTS.md, or update existing skills
python install.py "C:\Users\YourName\MyProject" --dry-run --with-agents-md
python install.py "C:\Users\YourName\MyProject" --update
python install.py "C:\Users\YourName\MyProject" --verify

# User-scope install (host: agents | codex | antigravity)
python install.py --scope user --host codex
python install.py --scope user --host antigravity
```

If a destination skill already exists without `--update`, the installer refuses the operation rather than overwriting files. Open/reopen the destination workspace in Codex or Antigravity. If using this repository directly as your workspace, no installation is needed.

## Invoke
Common prompt: `Use the data-analysis skill. Inspect my sales dataset, define KPIs, validate calculations, and prepare the requested report.`

Specialized names: `excel-analysis`, `power-bi-analysis`, `python-analysis`, `sql-analysis`. Use the host's skill picker or request by exact name. Antigravity supports `/data-analysis` on supported surfaces; Codex invocation depends on the surface (skill picker or `$data-analysis` where supported).

## Try the sample
From the repository root:

```shell
python .agents/skills/data-analysis/scripts/profile_csv.py examples/sales.csv
python .agents/skills/python-analysis/scripts/sales_summary.py examples/sales.csv
python -m unittest discover -s tests -v
```

Optional Excel demonstration (install optional dependencies in an isolated virtual environment first):

```shell
python .agents/skills/excel-analysis/scripts/sales_workbook.py examples/sales.csv sales-report.xlsx
```

For SQLite see [examples/sales.sql](examples/sales.sql) and `test_sql` in [tests/test_suite.py](tests/test_suite.py). For Power BI import `examples/sales.csv` into Desktop, rename the table and columns to match the included DAX, create a Date dimension, then use the report spec and theme. The Power BI assets are templates, not a runnable PBIX/PBIP file.

## Scope
Skills instruct an agent to perform tasks; they do not guarantee correctness or confer application, database, or network access. The bundled scripts provide bounded CSV profiling, a sample sales summary, a sample XLSX report, and read-only local SQLite queries—they are not universal ETL/BI engines. Native Excel pivots, VBA, Power Query refresh, Power BI rendering, and host activation require verification in the relevant applications. No GitHub or PyPI publication has been performed.

## Licensing (Pending Approval)
No `LICENSE` file has been finalized yet pending maintainer approval.
- **Recommended license: MIT License** — maximizes compatibility with Agent Skills ecosystems, Codex/Antigravity plugins, commercial and open-source analytics workflows, and downstream remixing with minimal friction.
- **Alternative: Apache-2.0** — preferred if explicit patent-grant and `NOTICE` protections are desired for enterprise contributors.

## Standards and documentation
- https://agentskills.io/specification
- https://developers.openai.com/codex/skills
- https://antigravity.google/docs/skills
- https://learn.microsoft.com/power-bi/developer/projects/projects-overview
- Planning & verification docs: [AGENTS.md](AGENTS.md), [AUDIT.md](docs/AUDIT.md), [BLUEPRINT.md](docs/BLUEPRINT.md), [ROADMAP.md](docs/ROADMAP.md), [PROGRESS.md](docs/PROGRESS.md), [VALIDATION.md](docs/VALIDATION.md), [EVALUATION.md](docs/EVALUATION.md).
