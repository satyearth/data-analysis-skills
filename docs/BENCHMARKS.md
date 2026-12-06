# Benchmarks & Token Efficiency Measurements

**Measured Environment:** Windows 11 (`Windows-11-10.0.26300-SP0`), Python `3.14.10` (`tests/benchmark.py`)  
*Note: Timings include Python `tracemalloc` instrumentation overhead for peak memory measurement.*

## 1. Progressive Disclosure Token Footprint

| Skill | `SKILL.md` Lines | `SKILL.md` Bytes | Est. Startup Tokens (`chars/4`) | `references/` Bytes | Est. Reference Tokens (`chars/4`) |
|---|---:|---:|---:|---:|---:|
| `data-analysis` | 32 | 2,781 | ~695 | 14,290 | ~3,572 |
| `excel-analysis` | 28 | 2,624 | ~656 | 7,546 | ~1,886 |
| `power-bi-analysis` | 28 | 2,506 | ~626 | 6,985 | ~1,746 |
| `python-analysis` | 28 | 2,454 | ~614 | 5,752 | ~1,438 |
| `sql-analysis` | 30 | 2,380 | ~594 | 8,764 | ~2,191 |
| **Total (all 5)** | **146** | **12,745** | **~3,185** | **43,337** | **~10,833** |

- **Measured startup ratio**: `12,745 / (12,745 + 43,337) = 0.227` (**22.7%**). At skill activation, only the activated `SKILL.md` (`~594–695` est. tokens) enters context; specialized `references/` load strictly on demand.

## 2. Synthetic CSV Workload Scaling (`10K`, `100K`, `1M` Rows)

| Workload | `profile_csv.py --deep` | `sales_summary.py` | `reconcile.py` (`CSV <-> CSV` with keys) |
|---|---|---|---|
| **10,000 rows** | `1.5903s` · `2.85 MiB` peak (`10,000` profiled) | `0.2651s` · `1.63 MiB` peak | `0.5138s` · `13.32 MiB` peak (`passed: true`) |
| **100,000 rows** | `13.6975s` · `17.01 MiB` peak (`100,000` profiled) | `3.5101s` · `16.83 MiB` peak | `5.5941s` · `134.16 MiB` peak (`passed: true`) |
| **1,000,000 rows** | `12.4155s` · `17.02 MiB` peak (`100,000` profiled; `truncated: true`) | `26.7768s` · `110.89 MiB` peak | Guarded at `MAX_ROWS=200,000` (use DuckDB/SQLite) |

## Limitations
- Hardware-dependent single-machine measurement; `tracemalloc` inflates pure runtime relative to uninstrumented CLI execution.
- Native Excel Desktop, Power BI Desktop, Polars, and DuckDB multi-million-row runs were not benchmarked in this environment.
