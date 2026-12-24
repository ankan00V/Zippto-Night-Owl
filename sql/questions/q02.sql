# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

SELECT rank() OVER (ORDER BY sum(gmv - refund_gmv) DESC) AS rank, city,
       round(sum(gmv), 2) AS gmv, round(sum(refund_gmv), 2) AS refunds,
       round(sum(gmv - refund_gmv), 2) AS net_gmv
FROM fct_orders WHERE since_launch GROUP BY city ORDER BY rank;
