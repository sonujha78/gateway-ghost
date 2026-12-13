#!/usr/bin/env bash
# Add 200ms egress delay inside every orders-api pod (cleared when the pods are replaced)
set -euo pipefail
for pod in $(kubectl -n gg get pods -l app=orders-api -o name); do
  kubectl -n gg debug "$pod" --profile=netadmin --image=gg-netem:1 -- \
    tc qdisc add dev eth0 root netem delay 200ms
done
