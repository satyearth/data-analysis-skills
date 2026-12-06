# Project Progress Tracker

**Current Phase:** Phase 1 — Foundation, Spec Compliance & Critical Bug Fixes *(Complete)*  
**Next Phase:** Phase 2 — Cross-Tool Core & Shared Local Utilities *(Awaiting Authorization)*  
**Last Updated:** 2026-12-07

---

## Phase Status Overview

| Phase | Title | Status | Notes |
|---|---|---|---|
| **Phase 0** | Audit & Planning | **Done** | Inspected all 42 files; ran baseline tests/CLIs; created `AGENTS.md`, `.gitignore`, `AUDIT.md`, `BLUEPRINT.md`, `ROADMAP.md`, `PROGRESS.md`; initialized Git. |
| **Phase 1** | Foundation, Spec Compliance & Critical Fixes | **Done** | Fixed `test_sql` Windows handle leak; hardened all 4 scripts; upgraded `install.py`; deduplicated `SKILL.md` guardrails + added `compatibility`; added `pyproject.toml`, CI workflow, `test_manifests.py`, `test_security.py`, `test_installer.py`; ran `unittest` (21/21 pass in `.venv`), `ruff`, and `pip-audit`. License documented (MIT recommended), pending approval before creating `LICENSE`. |
| **Phase 2** | Cross-Tool Core & Shared Local Utilities | Pending | Build `reconcile.py`, `--deep` bounded profiler, expanded `data-analysis` references & `examples/`. |
| **Phase 3** | Excel & Power BI Skills Expansion | Pending | Build `inspect_workbook.py`, `validate_pbip.py`, expanded references & Power BI/Excel assets. |
| **Phase 4** | Python & SQL Skills Expansion | Pending | Build `inspect_notebook.py`, `lint_sql.py`, optional `duckdb_query.py`, `dialects.md`, `statistics-ml.md`. |
| **Phase 5** | Comprehensive Testing, Security & CI | Pending | Expand adversarial tests, optional `skills-ref` CI step, `EVALUATION.md` updates. |
| **Phase 6** | Packaging, Installer & Release Readiness | Pending | Final documentation polish & release checks (no publish/deploy without approval). |

---

## Phase 1 Completion Checklist

- [x] Fix Windows SQLite connection cleanup in `tests/test_suite.py`
- [x] Verify all 12 baseline tests + 9 new Phase 1 tests pass (`21 passed, 0 failed, 0 skipped` in `.venv` with `XlsxWriter 3.3.5`)
- [x] Validate all 5 `SKILL.md` manifests against official Agent Skills spec (`tests/test_manifests.py` + `PyYAML`)
- [x] Eliminate verbatim `## Guardrails` duplication while keeping each skill standalone-portable
- [x] Harden `profile_csv.py`, `sqlite_readonly.py`, `sales_workbook.py`, and `sales_summary.py`
- [x] Upgrade `install.py` with `--scope`, `--host`, `--dry-run`, `--update`, `--verify`, `--uninstall`, `--with-agents-md`
- [x] Add `.github/workflows/ci.yml` and `pyproject.toml`
- [x] Run `ruff check .` and `pip-audit -r requirements-optional.txt` (0 vulnerabilities found)
- [x] Document recommended open-source license (`MIT License` recommended, `Apache-2.0` alternative) without finalizing `LICENSE`
- [x] Update `README.md`, `docs/VALIDATION.md`, `docs/ROADMAP.md`, and `docs/PROGRESS.md`

## Known Environment Notes & Pending Approvals
- **License Approval Pending**: `LICENSE` file and `SKILL.md` `license:` frontmatter are intentionally left unfinalized pending maintainer approval of **MIT** (recommended) vs **Apache-2.0**.
- **Unrun External Checks**: External `skills-ref` CLI binary is not installed locally; GitHub Actions Linux/Windows CI workflow has not yet been triggered remotely; native Excel/Power BI Desktop and live host agent evaluations (`docs/EVALUATION.md`) remain unrun.
