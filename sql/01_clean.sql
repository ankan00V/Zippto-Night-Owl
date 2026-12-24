# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

-- 01_clean.sql : raw -> typed -> cleaned. Run by src/pipeline.py (DuckDB).
-- Every rule below is counted in dq_log, so nothing is dropped silently.

-- 1. Load as text. Types are cast explicitly so a bad value fails loudly.
CREATE OR REPLACE TABLE raw_orders AS
SELECT row_number() OVER () AS raw_row, *
FROM read_csv('data/raw/orders.csv', all_varchar = true, header = true);

CREATE OR REPLACE TABLE stores     AS SELECT * FROM read_csv('data/raw/stores.csv');
CREATE OR REPLACE TABLE customers  AS SELECT * FROM read_csv('data/raw/customers.csv');
CREATE OR REPLACE TABLE riders     AS SELECT * FROM read_csv('data/raw/riders.csv');
CREATE OR REPLACE TABLE assignment AS SELECT * FROM read_csv('data/raw/experiment_assignment.csv');
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv');
CREATE OR REPLACE TABLE cost_sheet AS SELECT * FROM read_json('data/raw/cost_sheet.json');

-- Keys are lower-cased and trimmed: two raw spellings differ only by a trailing space
-- ('bengaluru ', 'hyderabad '). tests/ asserts every row maps, and matches its store's city.
CREATE OR REPLACE TABLE city_map(raw_key VARCHAR, city VARCHAR);
INSERT INTO city_map VALUES
  ('bengaluru','Bengaluru'),('bangalore','Bengaluru'),('blr','Bengaluru'),
  ('mumbai','Mumbai'),('bombay','Mumbai'),
  ('gurugram','Gurugram'),('gurgaon','Gurugram'),
  ('hyderabad','Hyderabad'),('hyd','Hyderabad');

-- 2. Type, convert to IST, standardise city.
--    legacy_pos writes UTC ("...T..Z"); app writes IST wall-clock time. UTC + 330 min = IST.
CREATE OR REPLACE TABLE typed_orders AS
SELECT
  o.raw_row, o.order_id, o.customer_id, o.store_id, o.rider_id,
  o.city AS raw_city, m.city,
  o.created_at AS raw_created_at, o.source_system,
  right(o.created_at, 1) = 'Z' AS is_utc,
  CASE WHEN right(o.created_at, 1) = 'Z'
       THEN strptime(o.created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
       ELSE strptime(o.created_at, '%Y-%m-%d %H:%M:%S') END AS ts_ist,
  o.status,
  o.gmv::DECIMAL(12,2) AS gmv, o.discount::DECIMAL(12,2) AS discount,
  o.delivery_fee::DECIMAL(12,2) AS delivery_fee,
  o.promo_code, o.promised_minutes::INT AS promised_minutes,
  o.delivered_minutes::DOUBLE AS delivered_minutes,
  o.is_test = 'True' AS is_test
FROM raw_orders o LEFT JOIN city_map m ON m.raw_key = lower(trim(o.city));

-- 3. Deduplicate on order_id. Refunds have their own id ("O0000001-R"), so a refund is never
--    mistaken for a copy of its order. Copies agree on every business field after steps 1-2
--    (asserted in tests/), so which copy survives does not change any number.
CREATE OR REPLACE TABLE dedup_orders AS
SELECT * FROM typed_orders
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY raw_row) = 1;

-- 4. Split. Refund rows are linked to the order they reverse, and take that order's time.
CREATE OR REPLACE TABLE refunds AS
SELECT order_id AS refund_id, regexp_replace(order_id, '-R$', '') AS order_id,
       ts_ist AS refund_ts_ist, -gmv AS refund_gmv
FROM dedup_orders WHERE status = 'REFUNDED' AND NOT is_test;

CREATE OR REPLACE TABLE clean_orders AS
SELECT
  o.order_id, o.customer_id, o.store_id, o.rider_id, o.city, o.source_system, o.ts_ist,
  CAST(o.ts_ist AS DATE) AS order_date, hour(o.ts_ist) AS hr,
  date_diff('day', DATE '2026-08-03', CAST(o.ts_ist AS DATE)) // 7 + 1 AS week,
  o.ts_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
  CASE WHEN hour(o.ts_ist) < 4 THEN 'night' ELSE 'day' END AS daypart,
  CASE WHEN hour(o.ts_ist) < 4  THEN '00-04 Night'
       WHEN hour(o.ts_ist) < 11 THEN '06-11 Morning'
       WHEN hour(o.ts_ist) < 16 THEN '11-16 Midday'
       WHEN hour(o.ts_ist) < 22 THEN '16-22 Evening'
       ELSE '22-24 Late' END AS hour_band,
  o.gmv, o.discount, o.delivery_fee, o.promo_code,
  o.promised_minutes, o.delivered_minutes,
  o.delivered_minutes <= o.promised_minutes AS on_time,
  coalesce(r.refund_gmv, 0) AS refund_gmv,
  a.experiment_group
FROM dedup_orders o
LEFT JOIN refunds r USING (order_id)
LEFT JOIN assignment a USING (customer_id)
WHERE o.status = 'DELIVERED' AND NOT o.is_test;
