# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

SELECT count(*) FILTER (daypart = 'night') AS night_orders, count(*) AS all_orders,
       round(100.0 * count(*) FILTER (daypart = 'night') / count(*), 2) AS night_share_pct
FROM fct_orders WHERE since_launch;
