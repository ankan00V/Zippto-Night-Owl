# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

SELECT daypart, count(*) AS orders, round(avg(gmv), 2) AS aov
FROM fct_orders WHERE since_launch GROUP BY daypart ORDER BY daypart DESC;
