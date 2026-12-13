# Gateway Ghost

A production-style DevOps lab about one problem every on-call engineer meets: **users get 502, 503 or 504 errors while the pods look healthy.**

I built a small three-tier service, broke it in five realistic ways, found each root cause from evidence, fixed it, and re-ran the same test. This is a self-built lab that reproduces production failure patterns. It is not a record of a real production system.

## Why this project

An error code alone does not say which layer failed. The cause can be the deployment, a network timeout, a health probe, a database query or a connection limit. The goal was to practise the full loop:

**reproduce → measure → investigate → fix → verify → write it down**

## Architecture

```mermaid
flowchart LR
    U["k6 / client"] --> G["Envoy Gateway<br/>Gateway API"]
    G --> A["orders-api<br/>FastAPI, 3 replicas"]
    A --> B["PgBouncer<br/>2 replicas, transaction mode"]
    B --> D[("PostgreSQL<br/>max_connections 50")]

    G -. metrics .-> P["Prometheus"]
    P --> AM["Alertmanager"]
    P --> GR["Grafana"]
    A -. "traces (OTLP)" .-> T["Tempo"]
    T --> GR
```

Everything runs on one Ubuntu machine in a 3-node kind cluster.

## How a request flows

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Envoy Gateway
    participant A as orders-api
    participant B as PgBouncer
    participant D as PostgreSQL
    C->>G: GET /orders
    Note over G: route timeout 1s
    G->>A: forward
    Note over A: pool timeout 0.5s
    A->>B: query
    Note over B: query_wait_timeout 0.5s
    B->>D: query on a shared connection
    D-->>B: rows
    B-->>A: rows
    A-->>G: 200
    G-->>C: 200
```

**Timeout budget:** the inner layers give up before the gateway does, so a database outage returns a clear 503 instead of a 504.

## Stack

| Area | Tool |
| --- | --- |
| Cluster | kind (Kubernetes 1.34) |
| Traffic | Gateway API, Envoy Gateway v1.10.0 |
| Application | Python, FastAPI, psycopg pool |
| Database | PostgreSQL 17, PgBouncer |
| Packaging | Helm |
| Metrics and alerts | kube-prometheus-stack 92.7.0 |
| Tracing | OpenTelemetry, Grafana Tempo 2.10 |
| Load testing | k6 |
| CI | GitHub Actions: ruff, helm lint, Docker build, Trivy scan |

## The five incidents

| # | Problem | Before | After |
| --- | --- | --- | --- |
| 1 | [Errors during deployment](incidents/01-deploy-errors/) | 5 of 451 failed | 0 of 450 |
| 2 | [Random 503 with healthy pods](incidents/02-keepalive-503/) | 47 of 350 failed | 0 of 360 |
| 3 | [Database outage made every pod unready](incidents/03-readiness-outage/) | 504 on `/orders` | 503 in about 0.5s |
| 4 | [504 after the table grew](incidents/04-slow-query-504/) | 98.16% failed | 0% failed, p95 10ms |
| 5 | [Scaling up broke the service](incidents/05-connection-exhaustion/) | 3 new pods crashing | 8 of 8 ready |

### 1. Errors during deployment
The termination grace period (1s) was shorter than a 3s request. Fixed with a 30s grace period, a `preStop` sleep, `maxUnavailable: 0` and a PodDisruptionBudget.

### 2. Random 503
Uvicorn closed idle connections after 5s while the gateway still reused them. The Envoy log showed the `UC` flag. The app keep-alive is now 75s and the gateway idle timeout 60s. Network delay was injected with `tc netem` to reproduce it.

### 3. Every pod unready
The readiness probe checked the database, so all pods became unready together. Envoy kept sending traffic because of panic routing. The database check was removed from readiness.

```mermaid
flowchart TD
    X["Database down"] --> Y["readiness checks the DB"]
    Y --> Z["all pods unready at once"]
    Z --> W["Envoy panic routing"]
    W --> V["requests wait, then 504"]
```

### 4. 504 after data growth
With 5 million rows and no index, each lookup scanned the whole table. A trace showed requests waiting for a connection and then a slow `SELECT`. `EXPLAIN` showed a sequential scan. An index created with `CONCURRENTLY` took the query from about 121ms to under 1ms.

![Trace before the fix](docs/screenshots/incident4-trace-before.png)

### 5. Connection exhaustion
8 pods with 10 connections each need 80, but PostgreSQL allowed 50. PgBouncer now shares a small number of database connections between all pods.

### A regression I found
The fixes for incidents 4 and 5 brought back the 504 from incident 3. Re-running the old test caught it. After aligning the timeouts, the outage returns 503 again and requests are stable about 17s after the database comes back.

## Run it yourself

These steps come from the order the lab was built in. They have **not** been re-tested on a fresh clone. Needs Docker, kind, kubectl, Helm, k6, and about 8 GB of free RAM.

```bash
# 1. Cluster
kind create cluster --config deploy/kind/cluster.yaml

# 2. Envoy Gateway
helm install eg oci://docker.io/envoyproxy/gateway-helm \
  --version v1.10.0 -n envoy-gateway-system --create-namespace --wait

# 3. Monitoring and tracing
helm install monitoring oci://ghcr.io/prometheus-community/charts/kube-prometheus-stack \
  --version 92.7.0 -n monitoring --create-namespace \
  -f deploy/observability/kube-prometheus-values.yaml --wait --timeout 10m
kubectl apply -f deploy/observability/tempo.yaml

# 4. Images
docker build -t orders-api:0.1.10 app/
docker build -t gg-pgbouncer:1 deploy/pgbouncer/
docker build -t gg-netem:1 scripts/netem/
for i in orders-api:0.1.10 gg-pgbouncer:1 gg-netem:1; do
  kind load docker-image $i --name gateway-ghost
done

# 5. Secret (the password is generated and never stored in Git)
kubectl create namespace gg
PGPASS=$(openssl rand -hex 16)
kubectl -n gg create secret generic db-credentials \
  --from-literal=POSTGRES_PASSWORD="$PGPASS" \
  --from-literal=DATABASE_URL="postgresql://postgres:$PGPASS@postgres:5432/postgres"
unset PGPASS

# 6. Application, routes and alerts
helm install gg deploy/helm/gateway-ghost -n gg
kubectl apply -f deploy/gateway/
kubectl apply -f deploy/observability/envoy-monitoring.yaml
kubectl -n gg rollout status deploy/orders-api
kubectl -n gg exec -i postgres-0 -- psql -U postgres < deploy/db/001_orders_customer_index.sql

# 7. Test
curl "localhost:8080/orders?customer_id=1"
k6 run load/baseline.js
```

Grafana:

```bash
kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80
kubectl -n monitoring get secret monitoring-grafana -o jsonpath="{.data.admin-password}" | base64 -d
```

Clean up with `kind delete cluster --name gateway-ghost`.

## Reproducing the incidents

Each incident folder has the symptom, evidence, root cause and result.

| # | How to bring the fault back | Test |
| --- | --- | --- |
| 1 | Patch `terminationGracePeriodSeconds` to 1 | `scripts/incident1-deploy-under-load.sh` |
| 2 | Remove `--timeout-keep-alive` from the Dockerfile, rebuild, then run `scripts/incident2-add-latency.sh` | `load/idle.js` |
| 3 | `--set api.readyCheckDb=true` | `scripts/incident3-db-outage.sh` |
| 4 | Drop `orders_customer_id_idx` and insert 5 million rows | `load/slow-query.js` |
| 5 | `--set api.dbHost=postgres:5432 --set api.replicas=8` | watch pods and logs |

After using `--set`, restore with `helm upgrade gg deploy/helm/gateway-ghost -n gg --reset-values`. Incident results were measured at the time of each step, so later changes can alter them.

## Repository layout

```
app/          FastAPI service and Dockerfile
deploy/       kind, Helm chart, gateway, database, PgBouncer, observability
load/         k6 scripts and the healthy baseline
scripts/      fault injection
incidents/    one postmortem and runbook per incident
docs/         screenshots
```

## What I learned

- Short requests hide shutdown problems. Test deployments with slow ones.
- A passing test proves nothing if the fault was not present.
- Do not put a shared dependency in a readiness probe.
- Look at the query before raising a timeout or a pool size.
- More pods can make an outage worse.
- Re-run old incident tests after every change.
- Manual `kubectl patch` changes create drift and can block `helm upgrade`.

## Not done yet

- Log aggregation with Loki and Alloy (planned, skipped to save memory)
- Alert on database connection saturation
- Some failures (10 of 3001) in the first load test after adding PgBouncer were not investigated

## License

MIT. See [LICENSE](LICENSE).
