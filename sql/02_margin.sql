# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

-- 02_margin.sql : contribution margin per order, following cost_sheet.json.
--   net revenue = 22% x (GMV - discount) + delivery fee
--   margin      = net revenue - rider cost(hour) - packaging - night store cost

-- Every enabled store x every night since launch pays the store cost, whether or not it sold anything.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, CAST(d.day AS DATE) AS night_date,
       (SELECT night_store_cost_per_store_per_night_inr FROM cost_sheet) AS store_cost,
       (SELECT count(*) FROM clean_orders o
         WHERE o.store_id = s.store_id AND o.daypart = 'night'
           AND o.order_date = CAST(d.day AS DATE)) AS orders
FROM stores s
CROSS JOIN (SELECT unnest(generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY)) AS day) d
WHERE s.night_enabled;

CREATE OR REPLACE TABLE fct_orders AS
SELECT o.*,
  c.gross_margin_on_goods * (o.gmv - o.discount)                  AS goods_margin,
  c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
  rc.rider_cost_per_order                                         AS rider_cost,
  c.packaging_cost_per_order                                      AS packaging_cost,
  CASE WHEN o.daypart = 'night' AND o.since_launch
       THEN sn.store_cost / sn.orders ELSE 0 END                  AS store_cost,
  c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee
    - rc.rider_cost_per_order - c.packaging_cost_per_order        AS margin_before_store,
  c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee
    - rc.rider_cost_per_order - c.packaging_cost_per_order
    - CASE WHEN o.daypart = 'night' AND o.since_launch
           THEN sn.store_cost / sn.orders ELSE 0 END              AS margin
FROM clean_orders o
CROSS JOIN cost_sheet c
JOIN rider_cost rc ON rc.hour = o.hr
LEFT JOIN store_nights sn
  ON sn.store_id = o.store_id AND sn.night_date = o.order_date AND o.daypart = 'night';

-- Store cost for a slice = cost of its store-nights, including any that sold nothing.
CREATE OR REPLACE VIEW unallocated_store_cost AS
SELECT city, sum(store_cost) AS cost, count(*) AS empty_store_nights
FROM store_nights WHERE orders = 0 GROUP BY city;
