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

## Regression found later
After adding the 1s route timeout (incident 4) and PgBouncer (incident 5), the same outage
returned 504 again, because the app waited longer for the database than the gateway did.

Fix (timeout budget: inner layers give up before the gateway):
- app pool timeout 0.5s
- PgBouncer query_wait_timeout 0.5s and server_login_retry 1s

Result: 503 in about 0.5s during the outage. After the database returned, requests
were stable again in about 17s (about 50s and flapping before server_login_retry).
The remaining delay was not investigated.

Also found: the PgBouncer ConfigMap had been changed with kubectl patch, which made
helm upgrade fail. The live and Git versions were compared before forcing the upgrade.

Lesson: re-run old incident tests after every new change.
