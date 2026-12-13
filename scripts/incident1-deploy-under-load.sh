#!/usr/bin/env bash
# Roll orders-api while slow requests are in flight.
# To reproduce the failure first, set terminationGracePeriodSeconds to 1.
set -euo pipefail
cd "$(dirname "$0")/.."

k6 run load/slow.js &
K6_PID=$!
sleep 15
kubectl -n gg rollout restart deploy/orders-api
kubectl -n gg rollout status deploy/orders-api --timeout=180s
wait "$K6_PID"
