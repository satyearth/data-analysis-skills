# Release Notes — v1.0.0-rc.1 (Release Candidate)

**Release Version:** `1.0.0` (Status: **Release Candidate `v1.0.0-rc.1`** pending native Desktop & live agent host verification)  
**License:** MIT ([LICENSE](../LICENSE))

## Highlights
- **Five Portable Skills**: `data-analysis`, `excel-analysis`, `power-bi-analysis`, `python-analysis`, and `sql-analysis`, all validated with `agentskills validate` (`skills-ref 0.1.1`).
- **Local-First & Zero Mandatory Paid APIs**: All core profilers, auditors, linters, validators, reconcilers, and installers run on Python 3.10+ standard library; optional open-source packages (`XlsxWriter`, `openpyxl`, `duckdb`, `pandas`, `polars`, `scipy`, etc.) degrade gracefully.
- **Security-Hardened**: Bounded CSV/ZIP/SQL/JSON inputs, XXE/DTD rejection, zip path-traversal defense, Excel formula-injection protection, read-only SQLite authorizer + `zeroblob`/`randomblob` blocks, non-executing `.ipynb` auditing, and symlink-safe atomic rollback installation.

## Installation
From an extracted release directory:
```powershell
# Project-local install (all 5 skills)
python install.py "C:\path\to\workspace" --with-agents-md

# Preview, independent skill install, or safe rollback update
python install.py "C:\path\to\workspace" --dry-run
python install.py "C:\path\to\workspace" --skills excel-analysis,sql-analysis
python install.py "C:\path\to\workspace" --update --verify

# User-level install (agents | codex | antigravity)
python install.py --scope user --host codex
python install.py --scope user --host antigravity
```

## Compatibility
- **Hosts**: OpenAI Codex (`.agents/skills/`, `~/.codex/skills`, `$CODEX_HOME/skills`) and Google Antigravity (`.agents/skills/`, `~/.gemini/config/skills`, `AGENTS.md`).
- **OS & Runtime**: Windows, macOS, and Linux with Python 3.10+ (`SKILL.md` instructions require no Python runtime).

## Known Limitations & Release-Candidate Caveats
- **Native Desktop Apps**: Excel Desktop live formula recalculation/pivots/Power Query refresh and Power BI Desktop PBIX import/theme/DAX/RLS rendering are **not automated** and remain unverified in native GUI applications.
- **Live Agent Evaluations**: Automated tests validate scripts, manifests, security guards, and golden arithmetic; live multi-turn Codex & Antigravity prompt evaluations (`docs/EVALUATION.md`) are marked `Not Run`.
- **Optional Libraries**: `duckdb` and `polars` are not installed in the local test environment; `duckdb_query.py` missing-dependency fallback was tested via mocking.
- **CI Matrix**: `.github/workflows/ci.yml` YAML was validated locally; remote GitHub Actions Linux/Windows execution occurs upon repository push.
