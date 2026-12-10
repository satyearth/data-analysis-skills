# Python Libraries & Selection Matrix

## Core Tabular, Array & Analytical Stack
- **NumPy**: Vectorized arrays, linear algebra (`np.linalg`), matrix ops, broadcasting, seeded RNG (`np.random.default_rng(42)`).
- **Pandas**: Medium in-memory tables (`< 1–2 GB`). Read with explicit `dtype={"id": "string"}`, `parse_dates`, `na_values`; prefer `.pipe()` / `.assign()`, `merge(..., validate="many_to_one")`, and `groupby(..., dropna=False)`.
- **Polars**: Lazy columnar pipelines (`pl.scan_parquet(...)`, `pl.scan_csv(...)`) for multi-GB speed and low memory via predicate/projection pushdown.
- **DuckDB**: In-process SQL over Parquet, CSV, Arrow, and other supported sources; ideal for large joins/windows. The bundled `scripts/duckdb_query.py` helper disables external access by default. Reviewed local CSV/Parquet reads require `--allow-local-files --allow-path PATH` (repeat for each approved regular file), or `allow_local_files=True, allowed_paths=[path]` in Python, and a compatible DuckDB version with `allowed_paths`. The helper is not a general-purpose SQL sandbox.
- **PyArrow**: Zero-copy Arrow tables, strict Parquet schemas (`pyarrow.parquet`), partitioned dataset filtering, and preserving exact types/nulls across Polars/DuckDB/pandas.
- **Financial precision**: Never sum currency in binary float when exact reconciliation is required—use `decimal.Decimal` or integer minor units (`cents`).

## Visualization & Spreadsheet Interop
- **Matplotlib**: Fine-grained publication static charts (`fig, ax = plt.subplots(...)`, explicit DPI, zero-baseline bars, clean spines, direct labels).
- **Seaborn**: Exploratory distributions (`histplot`, `boxplot`, `violinplot`), bivariate (`scatterplot`, `regplot`), matrices (`heatmap`, `pairplot`), and facets.
- **Plotly**: Interactive HTML dashboards (`plotly.express` / `graph_objects`, hover templates, Sankey, geographic maps, funnel/waterfall); verify static export/privacy before sharing.
- **OpenPyXL / XlsxWriter**: Use `XlsxWriter` for fast new formatted workbooks (`strings_to_formulas: False`); use `openpyxl` (`read_only=True`) to inspect existing `.xlsx`. Neither evaluates live Excel formulas.

## Web Collection & Optional Local Integrations
- **Requests + BeautifulSoup**: Use **only** for explicitly authorized targets with `timeout=(5, 15)`, `Session` headers, rate limiting, `response.raise_for_status()`, and robots/ToS compliance—never scrape private/authenticated data or bypass blocks.
