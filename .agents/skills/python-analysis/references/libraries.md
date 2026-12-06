# Python Libraries & Selection Matrix

## Core Tabular, Array & Analytical Stack
- **NumPy**: Vectorized arrays, linear algebra (`np.linalg`), matrix ops, broadcasting, seeded RNG (`np.random.default_rng(42)`).
- **Pandas**: Medium in-memory tables (`< 1–2 GB`). Read with explicit `dtype={"id": "string"}`, `parse_dates`, `na_values`; prefer `.pipe()` / `.assign()`, `merge(..., validate="many_to_one")`, and `groupby(..., dropna=False)`.
- **Polars**: Lazy columnar pipelines (`pl.scan_parquet(...)`, `pl.scan_csv(...)`) for multi-GB speed and low memory via predicate/projection pushdown.
- **DuckDB**: In-process SQL over Parquet, CSV, Arrow, and SQLite (`scripts/duckdb_query.py`); ideal for large joins/windows without loading entire tables into RAM.
- **PyArrow**: Zero-copy Arrow tables, strict Parquet schemas (`pyarrow.parquet`), partitioned dataset filtering, and preserving exact types/nulls across Polars/DuckDB/pandas.
- **Financial precision**: Never sum currency in binary float when exact reconciliation is required—use `decimal.Decimal` or integer minor units (`cents`).

## Visualization & Spreadsheet Interop
- **Matplotlib**: Fine-grained publication static charts (`fig, ax = plt.subplots(...)`, explicit DPI, zero-baseline bars, clean spines, direct labels).
- **Seaborn**: Exploratory distributions (`histplot`, `boxplot`, `violinplot`), bivariate (`scatterplot`, `regplot`), matrices (`heatmap`, `pairplot`), and facets.
- **Plotly**: Interactive HTML dashboards (`plotly.express` / `graph_objects`, hover templates, Sankey, geographic maps, funnel/waterfall); verify static export/privacy before sharing.
- **OpenPyXL / XlsxWriter**: Use `XlsxWriter` for fast new formatted workbooks (`strings_to_formulas: False`); use `openpyxl` (`read_only=True`) to inspect existing `.xlsx`. Neither evaluates live Excel formulas.

## Web Collection & Optional Local Integrations
- **Requests + BeautifulSoup**: Use **only** for explicitly authorized targets with `timeout=(5, 15)`, `Session` headers, rate limiting, `response.raise_for_status()`, and robots/ToS compliance—never scrape private/authenticated data or bypass blocks.
- **Optional SatyArt / SatyPDF**: Use only if already installed, explicitly requested by the user, and verified against their local API documentation. Zero mandatory dependencies on them exist in this suite.
