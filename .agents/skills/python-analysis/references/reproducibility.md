# Reproducibility, Scale & Notebook Safety

## Reproducible Pipeline Architecture
- Separate `raw/` (read-only), `interim/`, `processed/`, `scripts/`, `notebooks/`, and `reports/`.
- Use `pathlib.Path`, explicit `encoding="utf-8-sig"`, deterministic seeds (`np.random.default_rng(42)`), and atomic/exclusive file writes; record `sys.version` and package versions alongside outputs.
- Use `scripts/analyze_csv.py` (`--help`) for zero-dependency stdlib grouped KPIs, two-group tests (Welch `t`, Cohen's `d`, Mann-Whitney `U`), and Pearson/Spearman correlations on local CSVs.

## Scaling Beyond RAM
- **Pandas**: Pass `usecols`, narrow `dtype` (`category`, `float32`, string IDs), or stream with `chunksize=100_000`.
- **Polars / DuckDB / PyArrow**: Prefer Parquet over huge CSVs; filter early and project only needed columns (`scan_parquet` or `duckdb_query.py`). Verify logic on small fixtures via `reconcile.py`.

## Jupyter Notebook Hygiene & Security
- **Audit before trusting**: Run `scripts/inspect_notebook.py <notebook.ipynb>` before opening or running any unfamiliar notebook to detect `eval`/`exec`/`pickle`, network calls, secret leaks, out-of-order execution, or `<script>` payloads in saved outputs.
- Never load untrusted `pickle` / `joblib` / `torch.load` files.
- Before sharing an `.ipynb`, strip secrets/PII from cell outputs and **Restart & Run All** in a clean kernel so `execution_count` is strictly sequential (`1..N`).
