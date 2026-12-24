# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

WITH t AS (
  SELECT city, count(*) AS orders, sum(margin_before_store) AS m
  FROM fct_orders WHERE since_launch AND daypart = 'night' GROUP BY city),
s AS (SELECT city, sum(store_cost) AS store_cost, count(*) AS store_nights FROM store_nights GROUP BY city)
SELECT rank() OVER (ORDER BY (m - store_cost) / orders) AS rank, city, orders,
       round(orders / store_nights, 1) AS orders_per_store_night,
       round((m - store_cost) / orders, 2) AS margin_per_order
FROM t JOIN s USING (city) ORDER BY rank;
