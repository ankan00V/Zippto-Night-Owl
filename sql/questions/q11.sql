# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

SELECT count(*) AS utc_rows FROM raw_orders WHERE right(created_at, 1) = 'Z';
