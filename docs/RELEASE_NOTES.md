# Release Notes — v1.0.0-rc.1 (Release Candidate)

**Release Version:** `v1.0.0-rc.1` (PEP 440 `1.0.0rc1`)  
**Status:** **Release Candidate** (retains release-candidate versioning pending live Codex/Antigravity session evaluations and interactive Power BI Desktop GUI validation)  
**License:** MIT ([LICENSE](../LICENSE))

## Highlights
- **Five Portable Skills**: `data-analysis`, `excel-analysis`, `power-bi-analysis`, `python-analysis`, and `sql-analysis`, all passing `agentskills validate` (`skills-ref 0.1.1`).
- **Local-First & Zero Mandatory Paid APIs**: All core scripts run on Python 3.10+ stdlib; optional `XlsxWriter`, `openpyxl`, `duckdb`, `polars`, `pandas`, `numpy`, and `scipy` are runtime-verified in `.venv` and degrade gracefully when absent.
- **Full 1M-Row Streaming & Spill Support**: `profile_csv.py --full --deep` and `reconcile.py` stream rows and spill high-cardinality hash sets sequentially to temporary SQLite (`~67–68 MiB` OS peak RSS at `1,000,000` rows).
- **Native Excel Desktop Verified**: Generated `sales_workbook.py` and `csv_to_workbook.py --chart` outputs, native PivotTable creation/refresh (`North 250 / South 180 / East 0 / Total 430`), and native Power Query M (`Csv.Document` + `en-US` typed transform) refresh all verified in `EXCEL.EXE` COM.
- **Pre-Publication Hygiene Verified**: All 47 automated tests (including repo-wide markdown link & portability checks), `ruff` extended dead-code checks, `agentskills validate` (`5/5`), `pip-audit`, and secret/PII scans pass with zero leaked local paths or caches.
- **Security-Hardened**: Bounded CSV/ZIP/SQL/JSON inputs, XXE/DTD rejection, zip-ratio bomb & traversal defenses, formula-injection protection, read-only SQLite + DuckDB guards, non-executing `.ipynb` auditing, and symlink-safe atomic rollback installation.
- **Sample PBIP Project Included**: [examples/pbip_sales](../examples/pbip_sales) validated cleanly with `validate_pbip.py`.

## Installation
From an extracted `data-analysis-agent-skills-v1.0.0-rc.1` directory:
```powershell
# Project-local install (all 5 skills + AGENTS.md)
python install.py "C:\path\to\workspace" --with-agents-md

# Preview, install selected skills independently, atomic rollback update, verify, or uninstall
python install.py "C:\path\to\workspace" --dry-run
python install.py "C:\path\to\workspace" --skills excel-analysis,sql-analysis
python install.py "C:\path\to\workspace" --update --verify
python install.py "C:\path\to\workspace" --uninstall

# User-level install (Codex uses $CODEX_HOME/skills or ~/.codex/skills; Antigravity uses ~/.gemini/config/skills)
python install.py --scope user --host codex
python install.py --scope user --host antigravity
```

## Known Limitations & Release-Candidate Caveats
- **Compatibility**: Core skills and stdlib scripts support `Python >=3.10` (verified locally across `3.10–3.14` and on GitHub Actions `ubuntu-latest` & `windows-latest` `3.10`/`3.13`, run `47708909597`); external `skills-ref` requires `Python >=3.11`.
- **Power BI Desktop GUI**: Interactive refresh, visual rendering, and *View as* RLS roles are **not automated** and remain unverified in Power BI Desktop GUI.
- **Excel Desktop Interactive UI**: Interactive Solver, slicer UI clicks, and VBA/Office Scripts remain instruction/template-only and untested in interactive Excel UI (PivotTable and Power Query M refresh passed via COM).
- **Live Agent Evaluations**: Fresh-session multi-turn Codex & Antigravity evaluations (`docs/EVALUATION.md`) remain `Not Run` (`codex` CLI and WSL distro unavailable locally).
