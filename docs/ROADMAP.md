# Implementation Roadmap

This roadmap governs all post-audit phases. **Phase 0 is complete** with the creation of `AGENTS.md` and `docs/{AUDIT,BLUEPRINT,ROADMAP,PROGRESS}.md`. Do not start Phase 1+ until explicitly authorized.

---

## Phase 0 — Audit & Planning *(Complete)*
- **Scope**: Full codebase inspection, baseline test execution, spec compliance check, security/architecture audit, and planning documentation.
- **Deliverables**: `AGENTS.md`, `.gitignore`, `docs/AUDIT.md`, `docs/BLUEPRINT.md`, `docs/ROADMAP.md`, `docs/PROGRESS.md`.
- **Acceptance Criteria**:
  - Every existing file audited; exact Windows/Python baseline test results recorded honestly.
  - All phases, acceptance criteria, and testing requirements defined.
  - Repository initialized in Git with clean atomic commits.

---

## Phase 1 — Foundation, Spec Compliance & Critical Bug Fixes *(Complete; LICENSE pending approval)*
- **Scope**: Fix observed bugs, establish open-source & Agent Skills spec metadata, deduplicate `SKILL.md` guardrails, and harden existing scripts without breaking CLI compatibility.
- **Deliverables**:
  - Fix `tests/test_suite.py` (`db.close()` in `test_sql`) so all non-optional tests pass on Windows & Linux.
  - Document recommended open-source license (MIT vs Apache-2.0) without finalizing `LICENSE` until approved; add minimal `pyproject.toml` (metadata/ruff/unittest config, zero mandatory runtime deps).
  - Add `compatibility` fields to all 5 `SKILL.md` files (with `license` deferred pending approval); deduplicate repeated `## Guardrails` while preserving standalone skill portability; link `scripts/` and `assets/` explicitly.
  - Upgrade `install.py` with `--scope project|user`, `--host`, `--dry-run`, `--update`, `--verify`, `--uninstall`, and `--with-agents-md`.
  - Harden existing scripts (`profile_csv.py`: max `--limit` cap, `csv.field_size_limit`, delimiter/encoding options, bounded hashing; `sqlite_readonly.py`: block `zeroblob`/`randomblob`/`fts5`, validate `--params` type, optional `--allowed-root`; `sales_workbook.py`: `csv.field_size_limit` & header formula-injection guard; `sales_summary.py`: `csv.field_size_limit` & row limit).
  - Add `.github/workflows/ci.yml`, `tests/test_manifests.py`, `tests/test_security.py`, and `tests/test_installer.py`.
- **Acceptance Criteria**:
  - `python -m unittest discover -s tests -v` exits `0` on **both** Windows and Linux with **0 errors and 0 failures**.
  - `SKILL.md` total character/line footprint shrinks relative to `v0.1.0` while passing all spec checks.
  - Existing CLI output formats for `profile_csv.py`, `sales_summary.py`, `sales_workbook.py`, and `sqlite_readonly.py` remain backward-compatible.
- **Testing Requirements**:
  - Regression tests for `test_sql` resource cleanup on Windows.
  - Security unit tests for `zeroblob` DoS denial, malformed `--params`, oversized CSV limit/fields, and CSV encoding/delimiter variants.
  - Automated manifest & link integrity check across all 5 skills.

---

## Phase 2 — Cross-Tool Core & Shared Local Utilities *(Complete)*
- **Scope**: Build the shared local-first analytical toolkit (stdlib-first) and expand `data-analysis` references from beginner to advanced.
- **Deliverables**:
  - `data-analysis/scripts/reconcile.py` (compare row counts, key uniqueness, signed `Decimal` totals, and null counts across CSV/JSON/SQLite/optional XLSX).
  - Enhanced `profile_csv.py` `--deep` mode (type inference, leading-zero ID warnings, sentinel values, numeric min/max/IQR, unique-key candidate detection) with bounded memory.
  - Expanded `data-analysis/references/*` covering Beginner -> Advanced (missingness taxonomy, outlier diagnostics, A/B experimentation/MDE/SRM/FDR, causal caveats, time-series backtesting, chart grammar).
  - Expanded `examples/` fixtures (multi-table/edge-case CSVs with returns, nulls, leading-zero IDs, and date gaps).
- **Acceptance Criteria**:
  - `reconcile.py` detects intentional mismatches (row drop, join amplification, sign flip, precision drift, missing zero-denominator handling) and passes on matching fixtures.
  - `profile_csv.py --deep` runs in bounded memory on 50k+ generated rows in `< 2s`.
  - Every `data-analysis` reference file remains concise (`<= 150` lines) and linked from `SKILL.md`.
- **Testing Requirements**:
  - Unit tests for `reconcile.py` (matching & mismatching CSV/SQLite fixtures, leading-zero preservation).
  - Performance/bounded-memory test for `profile_csv.py` on synthetic multi-thousand-row CSVs.

---

## Phase 3 — Excel & Power BI Skills Expansion *(Complete)*
- **Scope**: Upgrade `excel-analysis` and `power-bi-analysis` to beginner-to-advanced production depth with safe static inspection/validation tools.
- **Deliverables**:
  - `excel-analysis/scripts/inspect_workbook.py` (read-only static inspector via `openpyxl` or stdlib `zipfile`+XML fallback: sheets, tables, defined names, formulas, error cells, external links, hidden sheets, macro detection).
  - `excel-analysis/references/*` & `assets/` (Beginner tables/pivots -> `XLOOKUP`/dynamic arrays -> `LET`/`LAMBDA`/Power Query M folding/Power Pivot DAX/Solver/QA checklist).
  - `power-bi-analysis/scripts/validate_pbip.py` (stdlib PBIP/PBIR JSON validator, theme validator, DAX static lint patterns).
  - `power-bi-analysis/references/*` & `assets/` (evaluation context, time intelligence, calculation groups, window functions, RLS/OLS, VertiPaq tuning, expanded theme & Date-table DAX asset).
- **Acceptance Criteria**:
  - `inspect_workbook.py` detects formula errors, external links, hidden sheets, and macros **without executing Excel or macros**, including stdlib fallback when `openpyxl` is absent.
  - `validate_pbip.py` catches invalid theme JSON, malformed PBIR metadata, and common DAX anti-patterns (`/` instead of `DIVIDE` on ratios, `IFERROR` masking) on synthetic fixtures.
  - All reference files respect progressive disclosure budgets (`<= 150` lines each).
- **Testing Requirements**:
  - Tests with synthetic `.xlsx` / `.xlsm`-like zip fixtures (verifying zero macro execution, error-cell detection, external-link flagging).
  - Tests for `validate_pbip.py` against valid and intentionally broken PBIP/theme/DAX fixtures.

---

## Phase 4 — Python & SQL Skills Expansion *(Complete)*
- **Scope**: Upgrade `python-analysis` and `sql-analysis` to beginner-to-advanced coverage with safe static auditing utilities.
- **Deliverables**:
  - `python-analysis/scripts/inspect_notebook.py` (stdlib `.ipynb` static auditor: imports, secret/network heuristics, execution-order/stale-output checks, untrusted HTML flags without running Jupyter).
  - Optional `python-analysis/scripts/duckdb_query.py` (guarded read-only local DuckDB runner when `duckdb` is installed; graceful clear message when absent).
  - `python-analysis/references/*` (added `statistics-ml.md`: `scipy`/`statsmodels` diagnostics, leak-free `sklearn` pipelines, time-series CV; upgraded `libraries.md` & `reproducibility.md` with pandas/Polars/DuckDB/chunking).
  - `sql-analysis/scripts/lint_sql.py` (stdlib static SQL safety & portability linter: mutating statements, `SELECT *`, `NOT IN` null trap, integer division heuristics, dialect differences).
  - `sql-analysis/references/*` (added `dialects.md` cross-engine matrix for SQLite/DuckDB/Postgres/T-SQL/MySQL/BigQuery/Snowflake; upgraded `patterns.md`, `business-sql.md`, `warehouse-performance.md` with SCD Type 2, recursive CTEs, gaps-and-islands, `EXPLAIN`).
- **Acceptance Criteria**:
  - `inspect_notebook.py` flags `eval`/`exec`/network imports, out-of-order cells, and suspected secrets in synthetic `.ipynb` files without importing or executing notebook code.
  - `lint_sql.py` flags destructive DDL/DML and common analytical bugs (`NOT IN` with nullable subquery, `SELECT *`) with zero false positives on `examples/sales.sql`.
- **Testing Requirements**:
  - Unit tests for `inspect_notebook.py`, `lint_sql.py`, and graceful fallback when `duckdb` is unavailable.

---

## Phase 5 — Comprehensive Testing, Security Hardening & CI *(Complete)*
- **Scope**: Consolidate adversarial security testing, token-budget enforcement, cross-OS CI, and formal validation records.
- **Deliverables**:
  - `.github/workflows/ci.yml` running on `windows-latest` and `ubuntu-latest` across Python `3.10` and `3.13` (both stdlib-only and with `requirements-optional.txt`).
  - `tests/test_security.py` (prompt-injection fencing in outputs, path traversal checks, formula injection, SQLite authorizer bypass attempts, CSV/XLSX resource-exhaustion bounds).
  - Optional `skills-ref` validation script/CI step when available.
  - Updated `docs/EVALUATION.md` (automated + manual rubric covering Beginner/Intermediate/Advanced prompts and negative triggers for Codex & Antigravity).
- **Acceptance Criteria**:
  - CI workflow passes cleanly on both Windows and Linux matrices (0 errors, 0 failures, explicit reporting of any optional skips).
  - Security suite covers all findings logged in `docs/AUDIT.md`.
- **Testing Requirements**:
  - Full `unittest` suite (`test_suite.py`, `test_manifests.py`, `test_security.py`, `test_tools.py`) verified locally and via CI config validation.

---

## Phase 6 — Packaging, Installer & Release Readiness *(Complete — Release Candidate)*
- **Scope**: Polish cross-platform installation, documentation, and release readiness (without publishing or deploying unless requested).
- **Deliverables**:
  - Enhanced `install.py` supporting `--scope project|user`, `--host codex|antigravity|auto`, `--dry-run`, `--verify`, `--update`, `--uninstall`, plus optional `AGENTS.md` installation.
  - Updated `README.md` with clear capability matrix, beginner-to-advanced index, Codex & Antigravity setup instructions, and honest validation summary in `docs/VALIDATION.md`.
  - Release checklist (local tag/archive dry-run only; no remote push/publish).
- **Acceptance Criteria**:
  - `install.py` tested for project & temporary user-scope installs, `--dry-run`, `--verify`, collision safety, symlink refusal, and clean `--uninstall`.
  - All `docs/` (`AUDIT.md`, `BLUEPRINT.md`, `ROADMAP.md`, `PROGRESS.md`, `VALIDATION.md`, `EVALUATION.md`) consistent and free of unverified claims.
- **Testing Requirements**:
  - End-to-end installer tests covering all flags and error paths on Windows and Linux.
