# Answer table

Built by `src/export_app.py` from `sql/questions/`. Do not edit by hand.

| # | Question | Answer | Query |
|---|---|---|---|
| 1 | How many delivered orders are there after cleaning (all 16 weeks)? | 316,981 orders | [q01.sql](../sql/questions/q01.sql) |
| 2 | What is the net GMV by city since launch, ranked? | 1. Bengaluru ₹32,123,771.74; 2. Mumbai ₹29,164,027.49; 3. Gurugram ₹17,017,372.66; 4. Hyderabad ₹16,815,852.52 | [q02.sql](../sql/questions/q02.sql) |
| 3 | What share of orders since launch are night orders? | 16.89% (29,343 of 173,726) | [q03.sql](../sql/questions/q03.sql) |
| 4 | What is the average order value of night and day orders since launch? | Night ₹475.08, day ₹575.30 | [q04.sql](../sql/questions/q04.sql) |
| 5 | What is the on-time % for night and day orders since launch? | Night 80.31%, day 66.58% | [q05.sql](../sql/questions/q05.sql) |
| 6 | What is the contribution margin per order for night and day since launch? | Night −₹21.52, day ₹97.17 | [q06.sql](../sql/questions/q06.sql) |
| 7 | Which city has the most negative contribution margin per night order? | Hyderabad, −₹52.14 per night order | [q07.sql](../sql/questions/q07.sql) |
| 8 | What is the night repeat rate? | 85.72% (7,687 of 8,968) | [q08.sql](../sql/questions/q08.sql) |
| 9 | What is the refund rate for night and day orders since launch? | Night 2.72%, day 1.81% | [q09.sql](../sql/questions/q09.sql) |
| 10 | How many duplicate order rows were removed? | 3,702 rows | [q10.sql](../sql/questions/q10.sql) |
| 11 | How many raw rows have timestamps in UTC? | 102,224 rows | [q11.sql](../sql/questions/q11.sql) |
| 12 | How many night orders per assigned user did each experiment group place, and what is the lift? | Free delivery 0.7467, control 0.6501, lift +14.85% | [q12.sql](../sql/questions/q12.sql) |

## Q1. How many delivered orders are there after cleaning (all 16 weeks)?

**316,981 orders**

```sql
SELECT count(*) AS delivered_orders FROM fct_orders;
```

| delivered_orders |
|---|
| 316981 |

## Q2. What is the net GMV by city since launch, ranked?

**1. Bengaluru ₹32,123,771.74; 2. Mumbai ₹29,164,027.49; 3. Gurugram ₹17,017,372.66; 4. Hyderabad ₹16,815,852.52**

```sql
SELECT rank() OVER (ORDER BY sum(gmv - refund_gmv) DESC) AS rank, city,
       round(sum(gmv), 2) AS gmv, round(sum(refund_gmv), 2) AS refunds,
       round(sum(gmv - refund_gmv), 2) AS net_gmv
FROM fct_orders WHERE since_launch GROUP BY city ORDER BY rank;
```

| rank | city | gmv | refunds | net_gmv |
|---|---|---|---|---|
| 1 | Bengaluru | 32768928.7 | 645156.96 | 32123771.74 |
| 2 | Mumbai | 29750190.0 | 586162.51 | 29164027.49 |
| 3 | Gurugram | 17351666.92 | 334294.26 | 17017372.66 |
| 4 | Hyderabad | 17133019.82 | 317167.3 | 16815852.52 |

## Q3. What share of orders since launch are night orders?

**16.89% (29,343 of 173,726)**

```sql
SELECT count(*) FILTER (daypart = 'night') AS night_orders, count(*) AS all_orders,
       round(100.0 * count(*) FILTER (daypart = 'night') / count(*), 2) AS night_share_pct
FROM fct_orders WHERE since_launch;
```

| night_orders | all_orders | night_share_pct |
|---|---|---|
| 29343 | 173726 | 16.89 |

## Q4. What is the average order value of night and day orders since launch?

**Night ₹475.08, day ₹575.30**

```sql
SELECT daypart, count(*) AS orders, round(avg(gmv), 2) AS aov
FROM fct_orders WHERE since_launch GROUP BY daypart ORDER BY daypart DESC;
```

| daypart | orders | aov |
|---|---|---|
| night | 29343 | 475.08 |
| day | 144383 | 575.3 |

## Q5. What is the on-time % for night and day orders since launch?

**Night 80.31%, day 66.58%**

```sql
SELECT daypart, round(100.0 * avg(on_time::INT), 2) AS on_time_pct
FROM fct_orders WHERE since_launch GROUP BY daypart ORDER BY daypart DESC;
```

| daypart | on_time_pct |
|---|---|
| night | 80.31 |
| day | 66.58 |

## Q6. What is the contribution margin per order for night and day since launch?

**Night −₹21.52, day ₹97.17**

```sql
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
```

| daypart | orders | margin_before_store_per_order | store_cost_per_order | margin_per_order |
|---|---|---|---|---|
| night | 29343 | 48.71 | 70.23 | -21.52 |
| day | 144383 | 97.17 | 0.0 | 97.17 |

## Q7. Which city has the most negative contribution margin per night order?

**Hyderabad, −₹52.14 per night order**

```sql
WITH t AS (
  SELECT city, count(*) AS orders, sum(margin_before_store) AS m
  FROM fct_orders WHERE since_launch AND daypart = 'night' GROUP BY city),
s AS (SELECT city, sum(store_cost) AS store_cost, count(*) AS store_nights FROM store_nights GROUP BY city)
SELECT rank() OVER (ORDER BY (m - store_cost) / orders) AS rank, city, orders,
       round(orders / store_nights, 1) AS orders_per_store_night,
       round((m - store_cost) / orders, 2) AS margin_per_order
FROM t JOIN s USING (city) ORDER BY rank;
```

| rank | city | orders | orders_per_store_night | margin_per_order |
|---|---|---|---|---|
| 1 | Hyderabad | 5061 | 22.6 | -52.14 |
| 2 | Gurugram | 5239 | 23.4 | -50.65 |
| 3 | Mumbai | 8973 | 40.1 | -9.41 |
| 4 | Bengaluru | 10070 | 45.0 | -1.77 |

## Q8. What is the night repeat rate?

**85.72% (7,687 of 8,968)**

```sql
WITH n AS (SELECT customer_id, count(*) AS k FROM fct_orders
           WHERE since_launch AND daypart = 'night' GROUP BY customer_id)
SELECT count(*) AS night_customers, count(*) FILTER (k >= 2) AS repeat_customers,
       round(100.0 * count(*) FILTER (k >= 2) / count(*), 2) AS night_repeat_rate_pct FROM n;
```

| night_customers | repeat_customers | night_repeat_rate_pct |
|---|---|---|
| 8968 | 7687 | 85.72 |

## Q9. What is the refund rate for night and day orders since launch?

**Night 2.72%, day 1.81%**

```sql
-- A refund counts against the order it reverses, not the time the refund was stamped.
SELECT daypart, round(sum(refund_gmv), 2) AS refunded_gmv, round(sum(gmv), 2) AS gmv,
       round(100.0 * sum(refund_gmv) / sum(gmv), 2) AS refund_rate_pct
FROM fct_orders WHERE since_launch GROUP BY daypart ORDER BY daypart DESC;
```

| daypart | refunded_gmv | gmv | refund_rate_pct |
|---|---|---|---|
| night | 378998.28 | 13940154.26 | 2.72 |
| day | 1503782.75 | 83063651.18 | 1.81 |

## Q10. How many duplicate order rows were removed?

**3,702 rows**

```sql
SELECT (SELECT count(*) FROM typed_orders) - (SELECT count(*) FROM dedup_orders) AS duplicate_rows_removed;
```

| duplicate_rows_removed |
|---|
| 3702 |

## Q11. How many raw rows have timestamps in UTC?

**102,224 rows**

```sql
SELECT count(*) AS utc_rows FROM raw_orders WHERE right(created_at, 1) = 'Z';
```

| utc_rows |
|---|
| 102224 |

## Q12. How many night orders per assigned user did each experiment group place, and what is the lift?

**Free delivery 0.7467, control 0.6501, lift +14.85%**

```sql
-- Denominator is every assigned user, including those who never ordered at night.
WITH u AS (SELECT experiment_group, count(*) AS users FROM assignment GROUP BY 1),
n AS (SELECT experiment_group, count(*) AS night_orders FROM fct_orders
      WHERE since_launch AND daypart = 'night' GROUP BY 1),
r AS (SELECT experiment_group, users, night_orders, night_orders / users AS opu FROM u JOIN n USING (experiment_group))
SELECT experiment_group, users, night_orders, round(opu, 4) AS night_orders_per_user,
       round(100 * (opu / (SELECT opu FROM r WHERE experiment_group = 'control') - 1), 2) AS lift_vs_control_pct
FROM r ORDER BY experiment_group DESC;
```

| experiment_group | users | night_orders | night_orders_per_user | lift_vs_control_pct |
|---|---|---|---|---|
| free_delivery | 21098 | 15754 | 0.7467 | 14.85 |
| control | 20902 | 13589 | 0.6501 | 0.0 |
