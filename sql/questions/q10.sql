SELECT (SELECT count(*) FROM typed_orders) - (SELECT count(*) FROM dedup_orders) AS duplicate_rows_removed;
