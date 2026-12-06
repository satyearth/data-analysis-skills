# Architecture Blueprint

## 1. Design Goals

Build a **production-grade, open-source, platform-independent** Data Analysis Agent Skills suite covering **Cross-Tool Analysis, Excel, Power BI, Python, and SQL** from beginner to advanced while preserving every existing working capability in `v0.1.0`.

Core constraints:
- **Official Spec Compliance**: Full conformance with `agentskills.io/specification` (`SKILL.md` frontmatter, directory layout, link integrity, character/line limits).
- **Dual-Host Portability**: First-class support for **Codex** and **Antigravity** on Windows, macOS, and Linux via `.agents/skills/` and `AGENTS.md`.
- **Local-First & Zero Mandatory Paid APIs**: Python 3.10+ stdlib baseline for all core inspection, profiling, SQLite, and reconciliation helpers; optional open-source packages (`openpyxl`, `XlsxWriter`, `duckdb`, `pandas`, `polars`, `scipy`) enhance capabilities without breaking minimal environments.
- **Progressive Disclosure & Minimal Tokens**: Keep entrypoints ultra-lean; load deep references and executable helpers strictly on demand.

---

## 2. Target Repository Architecture

```text
Skills-Dataanalysis/
├── AGENTS.md                          # Shared repo & agent governance rules (Antigravity + Codex)
├── LICENSE                            # OSI-approved open-source license (MIT or Apache-2.0)
├── README.md                          # Quickstart, dual-host install, capability matrix
├── pyproject.toml                     # Optional dev/lint/test metadata (no mandatory build deps)
├── requirements-optional.txt          # Documented optional Python extras
├── install.py                         # Cross-platform project & user-scope installer (--dry-run, --verify, --update)
├── .github/workflows/ci.yml           # Windows + Linux test, manifest, link & security checks
├── docs/
│   ├── AUDIT.md                       # v0.1.0 baseline audit
│   ├── BLUEPRINT.md                   # Target architecture & curriculum
│   ├── ROADMAP.md                     # Phased milestones, acceptance criteria & tests
│   ├── PROGRESS.md                    # Live execution tracker
│   ├── VALIDATION.md                  # Verified automated & native test evidence
│   └── EVALUATION.md                  # Codex + Antigravity prompt evaluation matrix
├── examples/
│   ├── sales.csv                      # Existing baseline fixture (preserved)
│   ├── sales.sql                      # Existing SQLite baseline query (preserved)
│   └── ...                            # Expanded multi-table / edge-case fixtures (nulls, returns, dates)
├── tests/
│   ├── test_suite.py                  # Core regression suite (preserved + Windows fix)
│   ├── test_manifests.py              # Spec, frontmatter, link & token-budget validation
│   ├── test_security.py               # Formula injection, DoS, path traversal, SQLite authorizer tests
│   ├── test_tools.py                  # General profiler, XLSX inspector, IPYNB inspector, reconciler, PBIP lint
│   └── fixtures/                      # Adversarial & edge-case test fixtures
└── .agents/skills/
    ├── data-analysis/
    ├── excel-analysis/
    ├── power-bi-analysis/
    ├── python-analysis/
    └── sql-analysis/
```

---

## 3. Progressive Disclosure & Token Budget Architecture

| Layer | Target Size | Loading Behavior | Responsibility |
|---|---|---|---|
| **Frontmatter (`name`, `description`)** | `<= 300` chars description (hard cap `1024`) | Always indexed by host | Accurate trigger routing & negative-trigger precision |
| **`SKILL.md` Body** | `30–90` lines (hard cap `500`) | Loaded on skill activation | Workflow, tool selection, script commands (`--help`), delta guardrails, reference index |
| **`references/<topic>.md`** | `40–150` lines per file | Loaded selectively by task | Focused Beginner -> Advanced guides (no giant monoliths) |
| **`assets/`** | Templates only | Copied/adapted on demand | Plan templates, metric dictionary, PBIP theme, DAX/M starters, QA checklists |
| **`scripts/`** | Stdlib-first CLIs | Executed via `--help` / CLI | Deterministic local profiling, inspection, validation & reconciliation (JSON out) |

### Deduplication Strategy
Remove the repeated 4-bullet generic Guardrails block from the 4 specialized `SKILL.md` files:
- **Master (`data-analysis/SKILL.md`)** + **`AGENTS.md`**: Own the universal analytical contract (grain/units/timezone, untrusted data, preserve sources, reconciliation, honest reporting).
- **Specialized skills**: Keep only a 1-line pointer to core guardrails plus **tool-specific** safety rules (e.g., macros/formula injection in Excel; credentials/fake PBIX in Power BI; `pickle`/notebook execution in Python; read-only/parameterization in SQL).

### `SKILL.md` Frontmatter Standard
Every `SKILL.md` will standardize on:
- `name`: exact directory name (`^[a-z0-9]+(?:-[a-z0-9]+)*$`)
- `description`: crisp trigger + scope (`<= 300` chars where possible)
- `license`: matching repository `LICENSE`
- `compatibility`: concise runtime/tool note (`<= 500` chars, e.g., `Python 3.10+ stdlib for core scripts; optional Excel Desktop / openpyxl / XlsxWriter for native XLSX.`)
- `metadata.version`: semantic version synced across release

---

## 4. Planned Capabilities & Modular Utilities

All existing v0.1.0 scripts (`profile_csv.py`, `sales_summary.py`, `sales_workbook.py`, `sqlite_readonly.py`) keep their exact CLI flags and JSON output contracts for backward compatibility. New capabilities extend—never break—them:

| Skill | Preserved Script | New / Enhanced Local Utilities (Stdlib-First) |
|---|---|---|
| `data-analysis` | `scripts/profile_csv.py` (hardened: bounded `--limit`, `field_size_limit`, delimiter/encoding fallback, optional `--deep` type/min/max/quantiles/key-candidate profiling) | `scripts/reconcile.py` — Cross-tool reconciliation comparing CSV, JSON, SQLite query output, and optional XLSX totals, row counts, signed amounts, nulls, and key uniqueness. |
| `excel-analysis` | `scripts/sales_workbook.py` (hardened: field limits, header formula-injection guard) | `scripts/inspect_workbook.py` — Safe read-only XLSX/XLSM static inspector (using `openpyxl` if installed, or stdlib `zipfile` + `xml.etree.ElementTree` fallback): lists sheets, tables, defined names, formula cells, error cells (`#REF!`, `#DIV/0!`, etc.), external links, hidden sheets, and VBA macro (`vbaProject.bin`) detection without execution. |
| `power-bi-analysis` | *(none previously)* | `scripts/validate_pbip.py` — Static validator for PBIP/PBIR JSON, `report-theme.json`, and basic TMDL/DAX lint checks (unbalanced brackets, discouraged `IFERROR` masking, implicit division `/` vs `DIVIDE`, missing Date-table checks) using Python stdlib only. |
| `python-analysis` | `scripts/sales_summary.py` (preserved) | `scripts/inspect_notebook.py` — Safe static `.ipynb` auditor (stdlib `json`): lists cell count, code imports, potential hardcoded secrets/network calls, out-of-order/stale execution counts, and untrusted HTML/output flags without running a kernel. Optional `scripts/duckdb_query.py` if `duckdb` is installed locally. |
| `sql-analysis` | `scripts/sqlite_readonly.py` (hardened: block blob-DoS functions, validate `--params` type, optional path containment) | `scripts/lint_sql.py` — Static SQL safety & portability linter (stdlib): detects mutating DDL/DML (`DROP`, `DELETE`, `TRUNCATE`, `UPDATE`, `INSERT`, `ALTER`), `SELECT *`, unparameterized string-concat heuristics, `NOT IN`, integer division risks, and dialect-specific syntax flags. |

---

## 5. Comprehensive Knowledge Curriculum (Beginner -> Advanced)

To keep token usage minimal, references are organized by skill and tiered cleanly inside topic files:

1. **`data-analysis/references/`**:
   - `data-quality-eda.md` (scales, missingness MCAR/MAR/MNAR, outlier rules, join cardinality, key/grain proofs)
   - `mathematics-statistics.md` (rates/ratios, parametric vs nonparametric tests, assumption checks, multiple-testing corrections, regression diagnostics)
   - `business-advanced.md` (KPI trees, cohorts, funnels, RFM, CLV, market basket, A/B experimentation, MDE/SRM/CUPED, observational causality)
   - `time-series.md` (calendar alignment, decomposition, stationarity, baselines, rolling/expanding backtests, error metrics)
   - `visualization-reporting.md` (chart grammar, executive storytelling, accessibility, audit appendix)
   - `domains.md` & `governance.md` (expanded domain pitfalls, PII minimization, bias/reproducibility)
2. **`excel-analysis/references/`** + **`assets/`**:
   - `formulas.md` (Beginner basics -> `XLOOKUP`/dynamic arrays -> `LET`/`LAMBDA`/`MAP`/`REDUCE`/`SCAN`)
   - `power-query-model.md` (M transformations, folding, Power Pivot star schema & DAX, Solver/Goal Seek/Data Tables)
   - `workbook-qa.md` (volatile functions, 1900/1904 dates, formula injection, static vs native QA)
   - `assets/workbook-qa-checklist.md` & `assets/pq-patterns.pq`
3. **`power-bi-analysis/references/`** + **`assets/`**:
   - `dax-modeling.md` (star schema, row/filter context, `CALCULATE`, time intelligence, calculation groups, window functions)
   - `pbip-tmdl.md` (PBIP/PBIR/TMDL layout, Git collaboration, static vs Desktop verification)
   - `report-design-security.md` (accessibility, RLS/OLS, VertiPaq optimization, Import vs DirectQuery vs Direct Lake)
   - `assets/`: expanded `report-theme.json`, `date-table.dax`, `sales-measures.dax`, `report-spec.md`, `rls-patterns.dax`
4. **`python-analysis/references/`** + **`assets/`**:
   - `libraries.md` (pandas/Polars/DuckDB/PyArrow selection matrix, `merge(validate=...)`, Decimal financial math)
   - `statistics-ml.md` (SciPy/statsmodels diagnostics, leak-free `sklearn` pipelines, time-series CV, bootstrap CIs)
   - `reproducibility.md` (project layout, `.ipynb` safety, chunking/streaming, deterministic seeds)
5. **`sql-analysis/references/`**:
   - `patterns.md` (joins/CTEs/windows, deduplication, half-open dates, cohorts/funnels/RFM)
   - `dialects.md` (cross-dialect table: SQLite, DuckDB, PostgreSQL, SQL Server, MySQL, BigQuery, Snowflake)
   - `warehouse-performance.md` (SCD Type 2, recursive CTEs, gaps-and-islands, `EXPLAIN` plans, sargability, incremental idempotency)

---

## 6. Security & Verification Architecture

- **Defense-in-Depth**: Every script validates input paths, caps memory/rows/time, uses explicit encodings, avoids `eval`/`exec`/shell interpolation, neutralizes formula prefixes (`=`, `+`, `-`, `@`, `\t`, `\r`), and fences untrusted schema/cell strings.
- **Verification Layers**:
  1. **Automated Unit & Security Suite** (`unittest` stdlib runner, zero mandatory external packages; optional Excel suite runs when `openpyxl`/`XlsxWriter` installed).
  2. **Manifest, Link & Budget Gate** (validates YAML frontmatter, `name` regex, char/line limits, and all relative links across `references/`, `scripts/`, `assets/`).
  3. **Cross-Platform CI** (GitHub Actions on `windows-latest` and `ubuntu-latest`, Python `3.10` and `3.13+`).
  4. **Agent Evaluation Suite** (`docs/EVALUATION.md` run across Codex and Antigravity, measuring routing accuracy, negative triggers, adversarial resilience, and token efficiency).
