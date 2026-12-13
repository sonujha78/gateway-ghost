# Baseline (healthy system)

Command: `k6 run load/baseline.js` (50 requests/s for 1 minute, about 20% writes)

| Metric | Value |
| --- | --- |
| Requests | 3001 |
| Failed requests | 0.00% |
| p95 latency | 7.76 ms |
| Max latency | 22.03 ms |

Setup: kind (3 nodes), 3 orders-api replicas, 1 PostgreSQL, Envoy Gateway.
