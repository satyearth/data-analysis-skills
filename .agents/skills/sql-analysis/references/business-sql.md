# Business & Advanced Analytical SQL

## Cohort Retention, Funnels & Churn
- **Cohort retention**: Anchor each entity in `cohort_base AS (SELECT user_id, MIN(month_start) AS cohort_month ...)`, join monthly activity, compute elapsed month `k`, count `DISTINCT user_id`, and divide by `cohort_size` using `NULLIF(cohort_size, 0)`. Mark incomplete current months.
- **Funnel**: Join ordered steps with explicit timestamps (`step2_ts >= step1_ts AND step2_ts <= step1_ts + INTERVAL '7 days'`), deduplicating `COUNT(DISTINCT user_id)` at each stage.
- **Churn / Retention**: Identify base active in period `t-1`, left-join period `t`, and distinguish newly acquired, retained, churned, and reactivated users.

## RFM, Market Basket & Period-over-Period
- **RFM**: Aggregate at customer grain as of an explicit `:as_of_date` (`MAX(order_date)`, `COUNT(DISTINCT order_id)`, `SUM(net_revenue)`), then apply `NTILE(5)` with documented sort direction.
- **Market basket**: Self-join deduplicated `(order_id, product_id)` pairs on `a.order_id = b.order_id AND a.product_id < b.product_id`; compute `support`, `confidence`, and `lift` against distinct total orders.
- **Period-over-Period (MoM/QoQ/YoY)**: Build a complete calendar spine and `LEFT JOIN` aggregated metrics by `(period_start)` and `(prior_period_start)`—never use `LAG(..., 1)` on gapped series!

## Recursive CTEs & Gaps-and-Islands
- **SQLite date-spine example** (adapt date functions and interval syntax to the target dialect):
  ```sql
  WITH RECURSIVE dates(dt) AS (
    SELECT DATE('2026-01-01')
    UNION ALL
    SELECT DATE(dt, '+1 day') FROM dates WHERE dt < DATE('2026-01-31')
  ) SELECT dt FROM dates;
  ```
- **Gaps-and-islands (consecutive active streaks)**: Group consecutive days/sequences using `dt - ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY dt)` (or `DATE_SUB`/`julianday` offset) so consecutive intervals share a constant group key.
- **Validation**: Test every complex query against tiny fixtures containing returns, duplicate keys, missing dates, ties, and zero denominators.
