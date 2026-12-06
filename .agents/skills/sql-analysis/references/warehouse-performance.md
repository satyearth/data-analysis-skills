# Warehousing, Optimization & Execution Safety

## Database Design & Dimensional Modeling
- **Normalization vs Dimensional**: Transactional OLTP systems use `3NF` to prevent update anomalies; analytical warehouses model **Star Schemas** (`Fact` at declared event grain + conformed `Dim` tables).
- **Keys & SCD Type 2**: Validate natural vs surrogate keys; for slowly changing dimensions (`SCD2`), join fact timestamps using half-open effective bounds: `f.order_ts >= d.valid_from AND f.order_ts < d.valid_to` (or `d.is_current = 1` only for as-is reporting).
- **Views vs Materialized Views**: Standard views store query definitions (always fresh, zero storage, no speedup); materialized views persist precomputed results (faster reads, require refresh scheduling and lineage tracking).

## Indexes, Execution Plans & Query Tuning
- **Reading `EXPLAIN`**: Watch for full table scans (`Seq Scan`) on selective filters, underestimated row counts causing bad nested-loop vs hash joins, high-memory external sorts/spills, and join cardinality explosions. Note `EXPLAIN ANALYZE` actually runs the query—use only on reviewed read-only `SELECT` statements.
- **Index & partition hygiene**: Keep predicates **sargable** (`order_date >= '2026-01-01' AND order_date < '2026-02-01'` rather than `YEAR(order_date) = 2026`). Match composite index/clustering key prefix order (`equality cols -> range cols`) and avoid adding indexes without workload evidence.
- **Incremental ETL**: Use high-watermarks with idempotent `MERGE` or delete-window + insert inside a transaction; never run destructive DDL/DML without explicit approval.

## Security & Execution Integrity
- **Parameterization**: Never interpolate untrusted inputs into SQL strings—always use engine bind parameters (`?`, `$1`, `@p`).
- **Local vs remote separation**: `scripts/sqlite_readonly.py` runs strictly against local SQLite files with `mode=ro`, `query_only=ON`, `trusted_schema=OFF`, progress timeout, and authorizer. For PostgreSQL/Snowflake/BigQuery/SQL Server/DuckDB without an active connection, run `scripts/lint_sql.py` statically and clearly report execution status as `not run`.
