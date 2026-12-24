# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

-- Denominator is every assigned user, including those who never ordered at night.
WITH u AS (SELECT experiment_group, count(*) AS users FROM assignment GROUP BY 1),
n AS (SELECT experiment_group, count(*) AS night_orders FROM fct_orders
      WHERE since_launch AND daypart = 'night' GROUP BY 1),
r AS (SELECT experiment_group, users, night_orders, night_orders / users AS opu FROM u JOIN n USING (experiment_group))
SELECT experiment_group, users, night_orders, round(opu, 4) AS night_orders_per_user,
       round(100 * (opu / (SELECT opu FROM r WHERE experiment_group = 'control') - 1), 2) AS lift_vs_control_pct
FROM r ORDER BY experiment_group DESC;
