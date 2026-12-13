# Incident 3: database outage made every pod unready

## Symptom
With PostgreSQL down, all orders-api pods showed 0/1 and /orders returned 504.

## Evidence
- Status codes: /orders 504 (7 of 7), /reports 200 (7 of 7)
- envoy_cluster_lb_healthy_panic = 14, matching the 14 requests
- Alerts GatewayHigh5xxRatio and GatewayHighLatencyP95 fired

## Root cause
1. The readiness probe checked a shared dependency, so every pod became unready together.
   /reports kept working only because Envoy entered panic routing.
2. Requests waited up to 30 seconds for a database connection, longer than the gateway waited.

## Fix
- Readiness no longer checks the database (READY_CHECK_DB=false)
- Pool timeout of 2 seconds and connection health check
- Database errors return 503

## Result
Same test with the database down: pods 1/1, /reports 200 (24 of 24), /orders 503 (24 of 24).
The 5xx alert still fires, which is correct because the database is really down.

## Runbook
1. All pods unready at once: look for a shared dependency in the readiness probe.
2. Check the database: `kubectl -n gg get statefulset postgres`
3. Check panic routing: envoy_cluster_lb_healthy_panic
