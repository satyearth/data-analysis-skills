# SQL Cross-Dialect Reference Matrix

Always verify engine version and label every delivered query with its target dialect.

| Feature | PostgreSQL | DuckDB | SQLite | SQL Server (T-SQL) | MySQL 8+ | BigQuery | Snowflake |
|---|---|---|---|---|---|---|---|
| Identifier quote | `"col"` | `"col"` | `"col"` | `[col]` / `"col"` | `` `col` `` | `` `col` `` | `"col"` |
| Bind placeholder | `$1` | `$1` / `?` | `?` / `:name` | `@p1` | `?` / `%s` | `@p1` | `?` / `:1` |
| Row limit | `LIMIT n` | `LIMIT n` | `LIMIT n` | `TOP (n)` / `FETCH NEXT` | `LIMIT n` | `LIMIT n` | `LIMIT n` |
| Month truncate | `DATE_TRUNC('month', d)` | `DATE_TRUNC('month', d)` | `strftime('%Y-%m-01', d)` | `DATETRUNC(month, d)` | `DATE_FORMAT(d, '%Y-%m-01')` | `DATE_TRUNC(d, MONTH)` | `DATE_TRUNC('MONTH', d)` |
| Safe divide | `n / NULLIF(d,0)` | `n / NULLIF(d,0)` | `1.0*n / NULLIF(d,0)` | `1.0*n / NULLIF(d,0)` | `n / NULLIF(d,0)` | `SAFE_DIVIDE(n, d)` | `DIV0NULL(n, d)` |
| String agg | `STRING_AGG(x, ',')` | `STRING_AGG(x, ',')` | `GROUP_CONCAT(x, ',')` | `STRING_AGG(x, ',')` | `GROUP_CONCAT(x)` | `STRING_AGG(x, ',')` | `LISTAGG(x, ',')` |
| Case-insens LIKE | `ILIKE` | `ILIKE` | `LIKE` (ASCII default) | `COLLATE` / `LOWER()` | Case-insens collation | `LOWER()` / `REGEXP` | `ILIKE` |
| Window filter | Subquery / CTE | `QUALIFY` | Subquery / CTE | Subquery / CTE | Subquery / CTE | `QUALIFY` | `QUALIFY` |
| Generate dates | `GENERATE_SERIES(...)` | `GENERATE_SERIES(...)` | Recursive CTE | `GENERATE_SERIES` (2022+) | Recursive CTE | `GENERATE_DATE_ARRAY` | `GENERATOR` / CTE |
| Unpivot | `CROSS JOIN LATERAL (VALUES ...)` | `UNPIVOT` | `UNION ALL` per col | `UNPIVOT` / `CROSS APPLY` | `UNION ALL` | `UNPIVOT` | `UNPIVOT` |

## Portability Guardrails
- **Integer division**: SQLite, PostgreSQL, and SQL Server perform integer division on integer operands; DuckDB `/` returns a decimal/double result and `//` performs integer division; MySQL `/` yields float/decimal. Cast explicitly!
- **`NULL` sort order**: PostgreSQL/DuckDB/Oracle sort `NULLS LAST` ascending by default unless reversed; SQLite/MySQL/SQL Server sort `NULLS FIRST` ascending—use explicit `NULLS LAST` where supported or `CASE WHEN col IS NULL THEN 1 ELSE 0 END`.
- **Distinct on**: `DISTINCT ON (...)` is PostgreSQL/DuckDB specific; use `ROW_NUMBER() OVER (...) = 1` or `QUALIFY` elsewhere.
