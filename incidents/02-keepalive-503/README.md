# Incident 2: random 503 with healthy pods

## Symptom
Some requests failed with 503 while all pods were Running and Ready.

## Evidence
Envoy access log: response_flags "UC",
response_code_details "upstream_reset_before_response_started{connection_termination}".

## Root cause
uvicorn closed idle connections after 5 seconds, before the gateway stopped reusing them.
With network delay, the gateway sent requests on connections the app had already closed.

## How it was reproduced
200 ms egress delay in the app pods (scripts/incident2-add-latency.sh) and requests
paced close to 5 seconds (load/idle.js).

## Fix
- uvicorn --timeout-keep-alive 75
- BackendTrafficPolicy connectionIdleTimeout: 60s
Rule: the server's keep-alive must be longer than the client's (gateway's) idle timeout.

## Result
Before: 47 of 350 failed (13.42%). After: 0 of 360, with the same delay and load.

## Runbook
1. Filter gateway logs for 503 and read response_flags.
2. UC means the upstream closed the connection.
3. Compare the app keep-alive timeout with the gateway idle timeout.

## Lesson
A test only proves a fix if the fault condition is present. The first re-run had no delay
(the tc install had failed), so its 0% result was discarded.
