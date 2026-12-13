# Incident 5: scaling up broke the service

## Symptom
Scaling orders-api from 3 to 8 replicas left 3 new pods unready and restarting.

## Evidence
"FATAL: sorry, too many clients already" in app logs. psql could not connect either.

## Root cause
Each pod kept a fixed pool of 10 connections. 8 x 10 = 80, above max_connections = 50.

## Mitigation
Scaled back to 3 replicas.

## Fix
PgBouncer (2 replicas, transaction mode, default_pool_size 12) between the app and PostgreSQL.

## Result
8 of 8 pods ready with no restarts, 3 database connections when checked after scaling.
First load test: 10 of 3001 requests failed (0.33%), cause not investigated.
Second load test: 0 of 3000 failed.

## Follow-up (not done)
Alert on database connection saturation (needs postgres_exporter).

## Runbook
1. Search app logs for "too many clients".
2. Compare replicas x pool size with max_connections.
3. Scale back first, then fix pooling. Do not only raise max_connections.
