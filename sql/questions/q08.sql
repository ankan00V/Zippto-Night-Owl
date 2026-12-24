# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

WITH n AS (SELECT customer_id, count(*) AS k FROM fct_orders
           WHERE since_launch AND daypart = 'night' GROUP BY customer_id)
SELECT count(*) AS night_customers, count(*) FILTER (k >= 2) AS repeat_customers,
       round(100.0 * count(*) FILTER (k >= 2) / count(*), 2) AS night_repeat_rate_pct FROM n;
