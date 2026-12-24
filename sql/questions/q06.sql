# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

-- Store cost comes from store_nights (all enabled stores x all nights), not from orders,
-- so a store-night with no orders would still be charged.
WITH t AS (
  SELECT daypart, count(*) AS orders, sum(margin_before_store) AS margin_before_store
  FROM fct_orders WHERE since_launch GROUP BY daypart),
s AS (SELECT 'night' AS daypart, sum(store_cost) AS store_cost FROM store_nights)
SELECT t.daypart, t.orders,
       round(t.margin_before_store / t.orders, 2) AS margin_before_store_per_order,
       round(coalesce(s.store_cost, 0) / t.orders, 2) AS store_cost_per_order,
       round((t.margin_before_store - coalesce(s.store_cost, 0)) / t.orders, 2) AS margin_per_order
FROM t LEFT JOIN s USING (daypart) ORDER BY t.daypart DESC;
