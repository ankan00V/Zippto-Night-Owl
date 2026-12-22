SELECT count(*) AS utc_rows FROM raw_orders WHERE right(created_at, 1) = 'Z';
