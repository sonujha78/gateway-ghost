# Incident 1: failed requests during deployment

## Symptom
A few requests failed while orders-api was being rolled out.

## Impact (lab)
5 of 451 requests failed (1.10%) on a 3 second endpoint.

## Root cause
terminationGracePeriodSeconds was 1. Requests needing 3 seconds were killed before they finished.
Short requests (about 7 ms) did not show the problem.

## Fix
- terminationGracePeriodSeconds: 30
- preStop sleep of 5 seconds, so the gateway stops routing to the pod before it exits
- maxUnavailable: 0, maxSurge: 1
- PodDisruptionBudget (minAvailable: 2) for node drains

## Result
0 of 450 requests failed with the same test. The changes were applied together, so the test
does not measure the effect of each one separately.

## Runbook
1. Check whether the errors line up with a rollout: `kubectl -n gg rollout history deploy/orders-api`
2. Check the grace period: `kubectl -n gg get deploy orders-api -o yaml | grep terminationGrace`
3. Compare it with the slowest request duration.
4. Fix it in the Helm chart, not with kubectl patch.

## Lessons
- Test deployments with slow requests, not only fast ones.
- Manual patches create drift; Helm reported it as a conflict.
