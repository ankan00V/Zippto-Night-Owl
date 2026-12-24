# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

SELECT daypart, round(100.0 * avg(on_time::INT), 2) AS on_time_pct
FROM fct_orders WHERE since_launch GROUP BY daypart ORDER BY daypart DESC;
