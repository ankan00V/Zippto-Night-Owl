# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

-- A refund counts against the order it reverses, not the time the refund was stamped.
SELECT daypart, round(sum(refund_gmv), 2) AS refunded_gmv, round(sum(gmv), 2) AS gmv,
       round(100.0 * sum(refund_gmv) / sum(gmv), 2) AS refund_rate_pct
FROM fct_orders WHERE since_launch GROUP BY daypart ORDER BY daypart DESC;
