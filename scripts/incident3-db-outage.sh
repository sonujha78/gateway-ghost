#!/usr/bin/env bash
# Take the database down for about 2 minutes and record what users see
set -uo pipefail
kubectl -n gg scale statefulset postgres --replicas=0
sleep 30
kubectl -n gg get pods -l app=orders-api
for i in $(seq 1 30); do
  echo "reports $(curl -s -o /dev/null -w '%{http_code}' -m 10 localhost:8080/reports)"
  echo "orders  $(curl -s -o /dev/null -w '%{http_code}' -m 40 'localhost:8080/orders?customer_id=1')"
  [ "$i" -ge 3 ] && [ $SECONDS -gt 150 ] && break
done | sort | uniq -c
kubectl get --raw "/api/v1/namespaces/monitoring/services/monitoring-kube-prometheus-prometheus:9090/proxy/api/v1/query?query=ALERTS%7Balertname%3D~%22Gateway.*%22%7D"; echo
kubectl -n gg scale statefulset postgres --replicas=1
kubectl -n gg rollout status statefulset/postgres
