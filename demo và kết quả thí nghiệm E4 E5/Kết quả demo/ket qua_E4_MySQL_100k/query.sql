SELECT status, created_at, total_amount FROM orders
WHERE status = 'completed' AND created_at >= '2026-06-01 00:00:00'
AND created_at < '2026-06-08 00:00:00'