# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

-- 03_data_quality.sql : one row per issue, and the row-count waterfall.
CREATE OR REPLACE TABLE dq_log AS
SELECT * FROM (VALUES
 (1, 'Duplicate order rows',
  (SELECT count(*) FROM typed_orders) - (SELECT count(*) FROM dedup_orders),
  'Keep one row per order_id, after time and city are standardised'),
 (2, 'Duplicates that are not byte-identical (part of issue 1)',
  (SELECT count(*) FROM typed_orders) - (SELECT count(*) FROM dedup_orders)
   - ((SELECT count(*) FROM raw_orders) - (SELECT count(*) FROM (SELECT DISTINCT * EXCLUDE (raw_row) FROM raw_orders))),
  'Same order written by both systems, or with two city spellings. SELECT DISTINCT misses these'),
 (3, 'Timestamps in UTC (legacy_pos)',
  (SELECT count(*) FROM typed_orders WHERE is_utc),
  'Add 5 h 30 min to get IST'),
 (4, 'Non-standard city spelling',
  (SELECT count(*) FROM typed_orders WHERE raw_city <> city),
  '13 raw spellings mapped to 4 cities, including two with a trailing space'),
 (5, 'Test orders',
  (SELECT count(*) FROM typed_orders WHERE is_test),
  'Remove. All belong to customer C_TEST_QA, all have GMV of 1 rupee'),
 (6, 'Refunds stored as negative rows',
  (SELECT count(*) FROM typed_orders WHERE status = 'REFUNDED'),
  'Take out of the order count. Join back to the order by removing the -R suffix'),
 (7, 'Refunds stamped 6 hours after their order',
  (SELECT count(*) FROM typed_orders r JOIN dedup_orders o ON o.order_id = regexp_replace(r.order_id, '-R$', '')
    WHERE r.status = 'REFUNDED' AND r.ts_ist = o.ts_ist + INTERVAL 6 HOUR),
  'Use the time of the original order, so a refund lands in the right day or night bucket'),
 (8, 'Cancelled orders',
  (SELECT count(*) FROM typed_orders WHERE status = 'CANCELLED'),
  'Remove. The questions cover delivered orders only')
) t(id, issue, rows_affected, fix);

CREATE OR REPLACE TABLE dq_waterfall AS
SELECT * FROM (VALUES
 (1, 'Raw rows',                  (SELECT count(*) FROM raw_orders), 0),
 (2, 'Remove duplicate rows',     (SELECT count(*) FROM dedup_orders),
     (SELECT count(*) FROM dedup_orders) - (SELECT count(*) FROM raw_orders)),
 (3, 'Remove test orders',        (SELECT count(*) FROM dedup_orders WHERE NOT is_test),
     -(SELECT count(*) FROM dedup_orders WHERE is_test)),
 (4, 'Move refund rows to their order', (SELECT count(*) FROM dedup_orders WHERE NOT is_test AND status <> 'REFUNDED'),
     -(SELECT count(*) FROM dedup_orders WHERE NOT is_test AND status = 'REFUNDED')),
 (5, 'Remove cancelled orders',   (SELECT count(*) FROM clean_orders),
     -(SELECT count(*) FROM dedup_orders WHERE NOT is_test AND status = 'CANCELLED'))
) t(step, stage, rows_after, change);

-- What each issue would have done to a headline answer if it had been left in.
CREATE OR REPLACE TABLE dq_impact AS
WITH naive_time AS (  -- UTC rows read as if they were IST
  SELECT *, CASE WHEN is_utc THEN ts_ist - INTERVAL 330 MINUTE ELSE ts_ist END AS ts
  FROM dedup_orders WHERE NOT is_test AND status = 'DELIVERED')
SELECT * FROM (VALUES
 ('UTC read as IST', 'Night orders since launch',
   (SELECT count(*) FROM fct_orders WHERE since_launch AND daypart='night')::DOUBLE,
   (SELECT count(*) FROM naive_time WHERE hour(ts) < 4 AND ts >= TIMESTAMP '2026-09-28')::DOUBLE),
 ('Refund counted at its own timestamp', 'Night refund rate, %',
   (SELECT round(100.0*sum(refund_gmv)/sum(gmv),2) FROM fct_orders WHERE since_launch AND daypart='night')::DOUBLE,
   (SELECT round(100.0*(SELECT sum(refund_gmv) FROM refunds WHERE hour(refund_ts_ist)<4 AND refund_ts_ist >= TIMESTAMP '2026-09-28')
      / (SELECT sum(gmv) FROM fct_orders WHERE since_launch AND daypart='night'),2))::DOUBLE),
 ('Refunds joined on the raw order_id', 'Refunds matched to an order',
   (SELECT count(*) FROM refunds JOIN clean_orders USING (order_id))::DOUBLE,
   (SELECT count(*) FROM dedup_orders r JOIN clean_orders o ON r.order_id = o.order_id WHERE r.status='REFUNDED')::DOUBLE),
 ('Duplicates removed with SELECT DISTINCT', 'Duplicate rows removed',
   (SELECT count(*) FROM typed_orders)::DOUBLE - (SELECT count(*) FROM dedup_orders)::DOUBLE,
   (SELECT count(*) FROM raw_orders)::DOUBLE - (SELECT count(*) FROM (SELECT DISTINCT * EXCLUDE (raw_row) FROM raw_orders))::DOUBLE),
 ('City mapped without trimming spaces', 'Bengaluru net GMV since launch, rupees',
   (SELECT sum(gmv-refund_gmv) FROM fct_orders WHERE since_launch AND city='Bengaluru')::DOUBLE,
   (SELECT sum(f.gmv-f.refund_gmv) FROM fct_orders f JOIN dedup_orders d USING (order_id)
      WHERE f.since_launch AND f.city='Bengaluru' AND d.raw_city = trim(d.raw_city))::DOUBLE)
) t(if_left_unfixed, metric, correct, wrong);
