# Incident 4: 504 after the table grew

## Symptom
GET /orders returned 504 under load after the orders table reached 5 million rows.

## Evidence
- k6: 2357 of 2401 requests failed (98.16%) with a 1s gateway timeout
- Trace of a 2.5s request: about 1.7s waiting before the first database span, then a 767ms SELECT
- EXPLAIN: Parallel Seq Scan, about 5 million rows removed by the filter to return 19

## Root cause
No index on customer_id. Slow queries held the pooled connections, so later requests queued.
The application kept working on requests the gateway had already answered with 504.

## Fix
deploy/db/001_orders_customer_index.sql (CREATE INDEX CONCURRENTLY, writes stay unblocked).

## Result
0 of 2401 failed, p95 10ms, query 0.8ms, with the same load and the same 1s timeout.

## Runbook
1. 504 means the gateway gave up waiting: find the slow span in Tempo.
2. A gap before the first database span points to waiting for a pool connection.
3. Run EXPLAIN (ANALYZE, BUFFERS) on the slow query.
4. Do not raise the timeout or the pool size before checking the query.

![Trace before the fix](../../docs/screenshots/incident4-trace-before.png)
