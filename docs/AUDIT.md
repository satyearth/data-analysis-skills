# Repository Audit (`v0.1.0` Baseline)

**Audit Date:** 2026-12-07  
**Environment Observed:** Windows, Python 3.14.10, Git 2.55.0 (`openpyxl` installed; `xlsxwriter` not installed; `PyYAML` installed).  
**Scope:** Full read of all 42 existing workspace files and local execution of `tests/test_suite.py` and sample CLI scripts.

---

## 1. Existing Inventory & Verified Baseline

| Area | Files | Observed Status |
|---|---|---|
| Root & Installer | `README.md`, `install.py`, `requirements-optional.txt` | Functional project-only installer; no license file, no `.gitignore`, no `pyproject.toml`. |
| Master Skill | `.agents/skills/data-analysis/` (`SKILL.md`, 7 references, 2 assets, `scripts/profile_csv.py`) | Concise 33-line `SKILL.md`; `profile_csv.py` works on `examples/sales.csv`. |
| Excel Skill | `.agents/skills/excel-analysis/` (`SKILL.md`, 3 references, `scripts/sales_workbook.py`) | 27-line `SKILL.md`; script requires optional `XlsxWriter`; hardcoded 6-column schema. |
| Power BI Skill | `.agents/skills/power-bi-analysis/` (`SKILL.md`, 3 references, 3 assets) | 27-line `SKILL.md`; minimal template assets (`report-theme.json`, `sales-measures.dax`, `report-spec.md`). |
| Python Skill | `.agents/skills/python-analysis/` (`SKILL.md`, 2 references, `scripts/sales_summary.py`) | 26-line `SKILL.md`; `sales_summary.py` works on `examples/sales.csv`; hardcoded 6-column schema. |
| SQL Skill | `.agents/skills/sql-analysis/` (`SKILL.md`, 3 references, `scripts/sqlite_readonly.py`) | 27-line `SKILL.md`; SQLite read-only helper uses URI `mode=ro`, authorizer, and progress handler. |
| Examples, Docs & Tests | `examples/sales.{csv,sql}`, `docs/{EVALUATION,VALIDATION}.md`, `tests/test_suite.py` | 12 unit tests; **9 passed, 2 skipped (`xlsxwriter` missing), 1 ERROR on Windows (`test_sql`)**. |

### Directly Observed Test & CLI Output
- `python -m unittest discover -s tests -v`:
  - **ERROR in `test_sql`** (`tests/test_suite.py:29-37`): `PermissionError: [WinError 32] The process cannot access the file because it is being used by another process: '...\\sales.db'` during `TemporaryDirectory` cleanup. Root cause: `with sqlite3.connect(p) as db:` commits/rolls back transactions on context exit—it does **not** close the connection handle, leaving `sales.db` locked on Windows.
  - **Skipped**: `test_excel`, `test_excel_formula_injection` (`xlsxwriter` absent).
  - **Passed**: `test_installer`, `test_invalid_amount`, `test_manifests`, `test_profile`, `test_profile_blanks_duplicates`, `test_profile_invalid`, `test_profile_limit`, `test_summary`, `test_theme_json`.
- `python .agents/skills/data-analysis/scripts/profile_csv.py examples/sales.csv`: Exited 0 (`rows_profiled: 5`, `truncated: false`, `duplicate_rows_in_sample: 0`).
- `python .agents/skills/python-analysis/scripts/sales_summary.py examples/sales.csv`: Exited 0 (`revenue: "430.00"`, `cost: "258.00"`, `profit: "172.00"`, `orders: 5`, `East.margin: null`).

---

## 2. Official Agent Skills Spec & Cross-Platform Compliance

### Passing Checks
- Skill directory names (`data-analysis`, `excel-analysis`, `power-bi-analysis`, `python-analysis`, `sql-analysis`) conform to `^[a-z0-9]+(?:-[a-z0-9]+)*$`, `<= 64` chars, and match `name:` in `SKILL.md`.
- All `description` fields are non-empty and well within the `1024`-character hard limit.
- All `SKILL.md` files are `26-33` lines (`<= 500` lines spec ceiling).
- `.agents/skills/` discovery root is recognized by both Codex and Antigravity.

### Spec & Portability Gaps
1. **Missing optional spec metadata**: None of the 5 `SKILL.md` manifests declare `license` or `compatibility` (`<= 500` chars) to clarify Python 3.10+, OS expectations, and optional tool requirements (`Excel Desktop`, `Power BI Desktop`). No root `LICENSE` file exists for open-source distribution.
2. **Incomplete link validation**: `test_manifests` (`tests/test_suite.py:13`) only verifies markdown links matching `references/...`. Links to `scripts/...` and `assets/...` are either plain backtick text or untested.
3. **Unverified `skills-ref` compliance**: `docs/VALIDATION.md` confirms the official `skills-ref` validator was never executed.
4. **Installer limitations (`install.py`)**:
   - Supports only project-local `.agents/skills/` installation; no user/global scope option (`~/.codex/skills` or `~/.gemini/config/skills`), no `--dry-run`, `--verify`, `--update`/`--force`, or `--uninstall`.
   - No `AGENTS.md` or companion documentation deployment option.
5. **No CI / Windows validation**: `docs/VALIDATION.md` was recorded on Linux only; Windows compatibility was untested and failed immediately on `test_sql`.

---

## 3. Architectural Issues & Token-Efficiency Gaps

1. **Verbatim Duplicated Guardrails (~450 redundant tokens)**:
   - All 5 `SKILL.md` files repeat the exact same 4-bullet `## Guardrails` block verbatim (lines 19–24 in `data-analysis`, 17–22 in the other four). This wastes tokens whenever multiple skills load and dilutes tool-specific risk emphasis.
2. **Sample-Only Scripts vs. Reusable Production Tools**:
   - `sales_summary.py` and `sales_workbook.py` hardcode `['order_id','date','region','product','revenue','cost']`. They are demos, not general utilities for arbitrary datasets.
   - `profile_csv.py` lacks type inference (numeric/date/boolean/leading-zero ID strings), numeric min/max/quantiles, sentinel detection (`NA`, `NULL`, `-999`), delimiter/encoding detection (`;`, `\t`, `cp1252`), and key-uniqueness checks.
3. **Missing Core Cross-Tool Capabilities**:
   - **No Excel read/QA inspector**: `excel-analysis` can write a sample `.xlsx`, but has no safe read-only CLI inspector (`openpyxl` read-only) to audit sheets, tables, formulas, `#REF!`/`#DIV/0!`/`#VALUE!` error cells, external links, defined names, hidden sheets, or VBA macro presence.
   - **No `.ipynb` static inspector**: `python-analysis` warns against running untrusted notebooks, but lacks a static JSON parser to inspect cells, imports, secrets, or stale execution order safely without kernel execution.
   - **No PBIP/PBIR/TMDL or DAX static validator**: `power-bi-analysis` relies purely on prose; no JSON/TMDL structure validator, expanded theme template, or calendar/star-schema asset templates exist.
   - **No DuckDB or SQL static analyzer**: `sql-analysis` supports SQLite only; no local DuckDB read-only runner (for CSV/Parquet/SQLite analytics) and no SQL lint/dialect/safety preflight checker.
   - **No automated cross-tool reconciliation script**: Reconciling CSV vs. SQLite vs. XLSX totals, grain, and signed amounts is described in `EVALUATION.md`, not automated.

---

## 4. Security & Reliability Risks

| Severity | Location | Finding & Impact |
|---|---|---|
| **High** | `tests/test_suite.py:31-35` | Unclosed `sqlite3.Connection` via `with sqlite3.connect(p) as db:` causes `PermissionError [WinError 32]` on Windows `TemporaryDirectory` cleanup. |
| **Medium** | `sql-analysis/scripts/sqlite_readonly.py:12-18` | `SQLITE_FUNCTION` blocks 5 functions (`load_extension`, `writefile`, `readfile`, `fts3_tokenizer`, `edit`), but allows `zeroblob`/`randomblob` (potential multi-hundred-MB memory DoS inside `progress_handler` window) and does not validate `--params` is a `list` or `dict` before `db.execute`. |
| **Medium** | `data-analysis/scripts/profile_csv.py:5-23` | No upper cap on `--limit` (only `< 1` rejected), no `csv.field_size_limit` cap, and `seen = set()` + `distinct = [set() ...]` stores all sampled rows and unique values in RAM—unbounded memory risk on wide/large inputs or large `--limit`. Fixed `utf-8-sig` and comma delimiter fail on valid Windows `cp1252`/semicolon/TSV exports. |
| **Medium** | `excel-analysis/scripts/sales_workbook.py:12-27` | Safe against formula injection for the 6 hardcoded columns (`write_string` + `strings_to_formulas: False`), **but** generalizing to arbitrary headers or values without explicit `=`, `+`, `-`, `@`, `\t`, `\r` prefix sanitization would reintroduce formula injection. Also lacks `csv.field_size_limit` protection. |
| **Medium** | Untrusted file metadata | Cell comments, Excel defined names, SQLite table/column names, and `.ipynb` markdown cells are not sanitized/fenced in any helper output, creating indirect prompt-injection risk when read by an agent. |
| **Low** | `requirements-optional.txt` | Open version bounds (`>=3.2,<4`, `>=3.1,<4`) with no lock/hash option and no `pip-audit` check recorded. |

---

## 5. Knowledge Gaps (Beginner -> Advanced)

Current `references/` files total only ~10 KB across all 5 skills. While token-frugal, critical practical depth is missing:

| Skill | Beginner Gaps | Intermediate Gaps | Advanced Gaps |
|---|---|---|---|
| **data-analysis** | Measurement scales (nominal/ordinal/interval/ratio), structured data-cleaning SOP, workspace folder conventions. | MCAR/MAR/MNAR taxonomy, IQR/MAD/z-score outlier checks, join cardinality explosion proofs, KPI driver trees. | A/B test sizing/MDE, SRM chi-square, FDR/Bonferroni correction, CUPED, DiD/observational causal caveats, bootstrap CIs. |
| **excel-analysis** | Structured Table design (`Ctrl+T`), formatting standards, PivotTable & chart setup checklists. | `XLOOKUP` vs `INDEX/MATCH`, dynamic arrays (`FILTER`/`UNIQUE`/`SORT`/`#SPILL!`), Power Query M recipes (unpivot, merge types, folding). | `LET`, `LAMBDA`, `MAP`/`REDUCE`/`SCAN`/`BYROW`, Power Pivot DAX relationships, Solver/Goal Seek/Data Tables, volatile function avoidance, safe static workbook QA. |
| **power-bi-analysis** | Star schema rules, M vs DAX boundary, explicit vs implicit measures. | Evaluation context & context transition, `CALCULATE`/`KEEPFILTERS`/`REMOVEFILTERS`, Date dimension & Time Intelligence, field parameters, drill-through. | Calculation groups, `USERELATIONSHIP`/`TREATAS`, DAX window functions (`WINDOW`/`OFFSET`/`INDEX`), PBIP/PBIR/TMDL Git structure, dynamic RLS/OLS, VertiPaq cardinality tuning. |
| **python-analysis** | Explicit `dtype`/`parse_dates`/`na_values`, tidy reshaping, clean `matplotlib` standards. | Method chaining, `merge(validate=...)`, `groupby(dropna=False)`, DuckDB over Parquet/CSV, Polars lazy pipelines, `scipy`/`statsmodels` diagnostics. | Out-of-core chunking & partitioned Parquet, leak-free `sklearn` `Pipeline`/`ColumnTransformer`, time-series rolling backtesting, `.ipynb` static audit, zero-dep validation patterns. |
| **sql-analysis** | `WHERE` vs `HAVING`, `JOIN` null/duplication traps, `NULLIF`, integer division. | Window frames (`ROWS` vs `RANGE`), deduplication tie-breakers, half-open intervals, cohort/funnel/RFM SQL patterns. | Cross-dialect matrix (SQLite, DuckDB, Postgres, T-SQL, MySQL, BigQuery, Snowflake), SCD Type 2 joins, gaps-and-islands, recursive CTEs, `EXPLAIN` plan reading, sargability. |

---

## 6. Prioritized Remediation Summary

- **P0 (Immediate Foundation)**: Fix Windows SQLite lock bug in tests; add `LICENSE`, `AGENTS.md`, CI workflow, manifest/link validator (`scripts/` + `assets/` + `references/`), and `SKILL.md` `license`/`compatibility` fields.
- **P1 (Security & Architecture)**: Deduplicate `SKILL.md` guardrails; harden `profile_csv.py`, `sqlite_readonly.py`, and `sales_workbook.py` (bounds, encodings, Blobs DoS, param validation); add general CSV/XLSX/IPYNB/PBIP inspection & cross-tool reconciliation scripts while preserving existing CLI contracts.
- **P2 (Knowledge Expansion)**: Upgrade `references/` and `assets/` progressively (Beginner -> Intermediate -> Advanced) without bloating `SKILL.md` entrypoints.
- **P3 (Verification & Packaging)**: Run adversarial/security tests, multi-OS CI (Windows + Linux), optional `skills-ref` check, `install.py` enhancements, and execute manual Codex + Antigravity `EVALUATION.md` runs.

---

## 7. Final Capability & Verification Classification (`v1.0.0-rc.1`)

| Capability Area | Classification | Evidence / Exact Boundary |
|---|---|---|
| Bounded & full 1M-row CSV profiling (`profile_csv.py`) | **Implemented & Runtime-Verified** | Streaming + SQLite spill (`10K`, `100K`, `1M` full runs verified; `68.47 MiB` peak RSS at `1M`) |
| Cross-tool reconciliation (`reconcile.py`) | **Implemented & Runtime-Verified** | Streaming + SQLite key spill across CSV, JSON, SQLite, XLSX (`1M` rows verified at `66.82 MiB` peak RSS) |
| Schema-independent CSV->XLSX (`csv_to_workbook.py`, `sales_workbook.py`) | **Native Excel Desktop Verified** | `EXCEL.EXE` COM opened, recalculated (`430.0`, `172.0`, `0.4`, `QA!B6='MATCH'`), verified leading zeros `'00101'`/`'00412'` and native column chart |
| Excel PivotTables & Power Query M (`pq-patterns.pq`) | **Native Excel Desktop Verified (COM)** | `EXCEL.EXE` COM created/refreshed native PivotTable (`East 0 / North 250 / South 180 / Total 430`) and refreshed `Csv.Document`+`Table.TransformColumnTypes` M query (`6` rows) |
| Excel Interactive Solver, Slicer UI, VBA/Office Scripts | **Instruction-Only / Templates** | Reference guides & checklists only; require interactive Excel Desktop UI |
| Static `.xlsx`/`.xlsm` audit (`inspect_workbook.py`) | **Implemented & Runtime-Verified** | `openpyxl` + stdlib XML/zip fallback; detects macros/links/errors/1904; blocks DTD/XXE, zip ratio bombs & path traversal |
| Power BI PBIP/PBIR/TMDL/DAX/Theme validation (`validate_pbip.py`) | **Statically Validated** | Strict pass on `examples/pbip_sales/` (`0` errors, `0` warnings) & catches synthetic broken fixtures |
| Power BI Desktop refresh, visual rendering & *View as* RLS | **Unsupported Headless / Not Run** | `PBIDesktopStore.exe` present on Windows, no headless automation API; GUI checks remain unrun |
| Python runtime stack (`DuckDB`, `Polars`, `Pandas`, `NumPy`, `SciPy`, `analyze_csv.py`) | **Implemented & Runtime-Verified** | Real `duckdb 2.0.1`, `polars 2.2.0`, `pandas`, `numpy`, `scipy` cross-validated in `test_runtime_analytics.py` |
| Static `.ipynb` auditing (`inspect_notebook.py`) | **Implemented & Runtime-Verified** | Audits `eda_template.ipynb` & flags `eval`/`pickle`/`requests`/secrets/stale order/`<script>` without running Jupyter |
| SQL static lint & read-only SQLite (`lint_sql.py`, `sqlite_readonly.py`) | **Implemented & Runtime-Verified** | Executed locally on SQLite (`mode=ro`, authorizer, `zeroblob` block); 7-dialect SQL matrix statically documented |
| Remote DB dialects (PostgreSQL, T-SQL, MySQL, BigQuery, Snowflake) | **Dialect Examples & Static Lint Only** | Covered in `references/dialects.md` and `lint_sql.py`; not executed against live remote database servers |
| Agent Skills Spec & Host Discovery | **Spec Validated / Partial Host** | `5/5` pass `skills-ref 0.1.1`; Antigravity workspace discovery observed; live Codex/Antigravity `E01–E11` sessions Not Run |

## 8. Pre-Publication Cleanup & Hygiene Audit (`v1.0.0-rc.1`)
- **Secrets & PII scan**: Zero API keys, private keys, or credentials found in tracked files, `dist/`, or Git diffs. Caught and removed two leaked local absolute URI paths (`c:/Users/...`) in `docs/VALIDATION.md` and `docs/RELEASE_NOTES.md`, replacing them with portable relative links (`../examples/pbip_sales`). Note: Git commit author metadata retains local commit author identity (Git history was preserved untouched without rewriting).
- **Dead code & lint hygiene**: Removed unused `LEADING_WILDCARD_RE` (`lint_sql.py`), unused `archive_meta` param (`inspect_workbook.py`), unused `SAMPLE` (`test_runtime_analytics.py`), dead `tracemalloc` benchmark helpers (`tests/benchmark.py`), and prefixed unused SQLite authorizer parameters (`_a`, `_c`, `_d`).
- **Exclusions & caches**: Aligned `package_release.py` and `.gitignore` exclusions (`env/`, `htmlcov/`, `*.egg-info`, `.ruff_cache/`, `.DS_Store`, `Thumbs.db`, `desktop.ini`, `.coverage`), purged 7 `__pycache__` directories and `.ruff_cache`, and prevented `.ruff_cache/` leakage into `dist/` ZIPs.
- **Link & portability regression guard**: Added `test_all_repo_markdown_links_and_portability` (`tests/test_manifests.py`) checking every `.md` file for broken links, absolute local file URIs, or local user paths.
