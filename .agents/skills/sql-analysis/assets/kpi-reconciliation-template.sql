-- Portable SQL Reconciliation Template (adapt date/cast syntax to target dialect)
-- Check: total rows, distinct primary keys, null key count, and signed monetary totals.
WITH base AS (
    SELECT
        order_id,
        region,
        revenue,
        cost
    FROM sales
    WHERE date >= '2026-01-01' AND date < '2026-03-01'
)
SELECT
    COUNT(*) AS total_rows,
    COUNT(order_id) AS non_null_keys,
    COUNT(DISTINCT order_id) AS distinct_keys,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_or_null_key_rows,
    SUM(revenue) AS net_revenue,
    SUM(cost) AS total_cost,
    SUM(revenue - cost) AS gross_profit,
    1.0 * SUM(revenue - cost) / NULLIF(SUM(revenue), 0) AS gross_margin
FROM base;
