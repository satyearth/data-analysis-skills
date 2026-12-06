-- SQLite; revenue_cents and cost_cents are integer minor units.
SELECT region, SUM(revenue_cents) AS revenue_cents,
       SUM(revenue_cents-cost_cents) AS profit_cents,
       COUNT(DISTINCT order_id) AS orders
FROM sales GROUP BY region ORDER BY region;
