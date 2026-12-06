# SQL Patterns (Beginner to Intermediate)

## Beginner — Query Structure, Joins & Aggregations
- **Execution order**: `FROM/JOIN` -> `WHERE` (row filter) -> `GROUP BY` -> `HAVING` (group filter) -> `SELECT` (window functions) -> `DISTINCT` -> `ORDER BY` -> `LIMIT`.
- **Nulls & counting**: `COUNT(*)` counts rows; `COUNT(col)` ignores `NULL`; `COUNT(DISTINCT col)` ignores `NULL`. Never compare with `= NULL`; use `IS NULL` / `IS NOT NULL`.
- **Safe division & casts**: Guard every ratio with `NULLIF(denom, 0)` and explicit decimal/float scaling (`1.0 * num / NULLIF(denom, 0)` or `CAST(num AS NUMERIC)`), because SQLite, PostgreSQL, and SQL Server truncate integer division (`5 / 2 = 2`)!
- **Join safety**: Always verify cardinality (`1:1`, `1:N`, `M:N`) before joining. Putting a right-table filter in `WHERE` turns a `LEFT JOIN` into an `INNER JOIN`—place optional right-table predicates in the `ON` clause instead.
- **Anti-joins**: Prefer `WHERE NOT EXISTS (...)` over `NOT IN (SELECT ...)` because a single `NULL` in the subquery makes `NOT IN` evaluate to unknown/empty.
- **Set ops**: `UNION ALL` retains duplicates and avoids sort/hash overhead; `UNION`, `INTERSECT`, and `EXCEPT` deduplicate.

## Intermediate — CTEs, Windows, Pivots & Cleaning
- **Staged CTEs**: Pre-aggregate fact tables at target grain inside CTEs before joining dimensions or other facts to prevent fan-out amplification.
- **Window functions**:
  - Ranking with deterministic tie-breaker: `ROW_NUMBER() OVER (PARTITION BY region ORDER BY rev DESC, order_id ASC)`. Use `RANK` (gaps) vs `DENSE_RANK` (no gaps) when ties share rank.
  - Period comparison: `LAG(metric, 1) OVER (PARTITION BY segment ORDER BY month_start)` (ensure contiguous months first—`LAG` skips missing rows!).
  - Running total: `SUM(rev) OVER (ORDER BY dt ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` (`ROWS` avoids grouping tied dates unlike default `RANGE`).
- **Date filtering**: Always use half-open intervals `[start, end)`: `order_ts >= '2026-01-01' AND order_ts < '2026-02-01'` (never `BETWEEN` on timestamps!).
- **Cleaning & portable pivoting**: Use `TRIM`, `COALESCE` (only with documented meaning), `NULLIF(TRIM(col), '')`; pivot portably using conditional aggregation `SUM(CASE WHEN region = 'North' THEN revenue ELSE 0 END)`.
