# Benchmarks & Token Efficiency Measurements

**Measured Environment:** Windows 11 (`Windows-11-10.0.26300-SP0`), Python `3.14.10` (`tests/benchmark.py`)  
*Method:* Clean worker subprocess per run (`runpy.run_path`), measuring wall-clock duration (`time.perf_counter`) and actual OS peak working set via Windows `K32GetProcessMemoryInfo` (`PeakWorkingSetSize`, MiB).

## 1. Progressive Disclosure Token Footprint

| Skill | `SKILL.md` Lines | `SKILL.md` Bytes | Est. Startup Tokens (`chars/4`) | `references/` Bytes | Est. Reference Tokens (`chars/4`) |
|---|---:|---:|---:|---:|---:|
| `data-analysis` | 32 | 2,781 | ~695 | 14,290 | ~3,572 |
| `excel-analysis` | 28 | 2,624 | ~656 | 7,546 | ~1,886 |
| `power-bi-analysis` | 28 | 2,506 | ~626 | 6,985 | ~1,746 |
| `python-analysis` | 28 | 2,454 | ~614 | 5,752 | ~1,438 |
| `sql-analysis` | 30 | 2,380 | ~594 | 8,764 | ~2,191 |
| **Total (all 5)** | **146** | **12,745** | **~3,185** | **43,337** | **~10,833** |

- **Measured startup ratio**: `12,745 / (12,745 + 43,337) = 0.227` (**22.7%**). Only the activated `SKILL.md` loads upfront (`~594–695` est. tokens); `references/` load selectively when needed.

## 2. Full-Dataset CSV Workload Scaling (`10K`, `100K`, `1M` Rows)

| Workload | `profile_csv.py --deep --full` | `sales_summary.py` | `reconcile.py` (`CSV <-> CSV`, `--key-cols order_id`) |
|---|---|---|---|
| **10,000 rows** | `0.2275s` · `28.18 MiB` peak RSS | `0.1444s` · `24.74 MiB` peak RSS | `0.2444s` · `27.73 MiB` peak RSS |
| **100,000 rows** | `1.8493s` · `45.58 MiB` peak RSS | `0.7689s` · `39.91 MiB` peak RSS | `2.0012s` · `44.48 MiB` peak RSS |
| **1,000,000 rows (full)** | `30.1305s` · `68.47 MiB` peak RSS | `7.9849s` · `133.13 MiB` peak RSS | `19.0434s` · `66.82 MiB` peak RSS |

## Architecture Notes & Sampling vs. Full Processing
- **Default `profile_csv.py`** profiles a bounded sample (`--limit 10000`, `scope: "sampled"` when truncated) for fast interactive triage; **`--full`** scans up to `2,000,000` rows (`scope: "full"`), spilling only high-cardinality (`>10K` unique) hash sets sequentially to a temporary disk SQLite database while reservoir-sampling quantiles (`MAX_NUMERIC_SAMPLE=50,000`) and keeping exact `min`, `max`, `mean`, counts, duplicates, and distinct counts.
- **`reconcile.py`** streams rows one-by-one (`DEFAULT_MAX_ROWS=1,000,000`, `--max-rows` up to `5,000,000`) and spills keys (`>50K`) sequentially to temporary SQLite (`66.82 MiB` peak RSS across `1,000,000` rows on both sides).
- Hardware-dependent single-machine measurement; multi-million-row analytics should still prefer DuckDB/Polars/SQL databases over row-wise CSV Python loops.
