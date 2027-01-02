# Observability: SLO, alerts and drift

## SLOs (POST /predict, rolling 7 days)

| SLO | SLI | Target |
|---|---|---|
| Availability | share of requests without a 5xx | 99% |
| Latency | share of requests answered within 250 ms | 95% |

PromQL over the SLO window:

```promql
1 - sum(increase(api_requests_total{endpoint="/predict",status=~"5.."}[7d]))
  / sum(increase(api_requests_total{endpoint="/predict"}[7d]))

sum(increase(api_request_duration_seconds_bucket{endpoint="/predict",le="0.25"}[7d]))
  / sum(increase(api_request_duration_seconds_count{endpoint="/predict"}[7d]))
```

4xx responses are caller errors and do not count against availability.
Prometheus keeps 8 days of data.

### Why these thresholds

- In a local run (not Minikube) of 5,866 requests, sent one at a time,
  client-side p95 was 4.7 ms and p99 5.2 ms. 250 ms leaves room for the
  500m CPU limit in the cluster. Re-check it after measuring on Minikube.
- 99% allows a single-replica student deployment to restart during a sync.

## Alerts (`monitoring/prometheus/alerts.yml`)

| Alert | Condition | Rationale |
|---|---|---|
| ApiErrorBudgetFastBurn | 5xx ratio above 14.4% over 5m and 1h, for 2m | 14.4 × the 1% budget |
| ApiLatencySLOBreach | under 95% within 250 ms over 5m, for 5m | the SLO itself |
| ScrapeTargetDown | API or agent not scraped for 2m | eight missed scrapes |
| LlmSelectionFailing | over 20% of LLM calls fail, for 2m | the agent falls back silently |
| FeatureDriftHigh | max PSI above 0.25, for 5m | common PSI rule of thumb for a large shift |

Alerts appear in Prometheus and on the dashboard. No Alertmanager is installed,
so nothing is sent by email or chat.

## Drift

- **Baseline:** the 455-row training split from `src/train.py`
  (`test_size=0.2`, `random_state=42`, stratified), stored as decile bins in
  `app/drift_baseline.json`.
- **Current data:** the last 500 valid `/predict` rows held in API memory.
- **Features:** all 30.
- **Method:** Population Stability Index per feature; the alert uses the largest.
- **Minimum:** no PSI is exported below 200 rows.

Limitations: this detects changes in input distributions, not loss of model
accuracy (there are no live labels). Features are checked one at a time. The
window is lost on restart and is per replica. The 0.25 threshold is a
convention, not a significance test. Repeating a few rows will look like drift.

## What was verified, 2 January 2027

Run as local processes (API, agent, MLflow server, Prometheus 3.1.0), without
Kubernetes and without Ollama:

- 58 tests, golden evaluation 25/25, CI lint command.
- `promtool check rules` and `promtool test rules`.
- Live alerts fired: FeatureDriftHigh (features multiplied by 1.3; max PSI 6.4,
  against 0.016 unshifted), LlmSelectionFailing (LLM unreachable),
  ScrapeTargetDown (agent stopped).
- ApiErrorBudgetFastBurn is covered by the rule test only.
- `kustomize build` for monitoring and the agent.
- Trivy misconfiguration and secret scan (vulnerability database unreachable).

### On Minikube, 1 January 2027

Codespaces, 2 CPUs, images built locally from this branch:

- Both images build; the API, agent, MLflow, Ollama, Prometheus and Grafana
  containers are Ready with no restarts of the API, agent or Ollama.
- All three Prometheus targets are UP and all five alerts are inactive.
- 263 predictions sent over 75 s, none failed: client-side p95 16.5 ms and p99
  64.8 ms through a port-forward, well inside the 250 ms threshold.
- Every dashboard panel query returns data, including cAdvisor CPU and memory
  and token counts from real Ollama. Max PSI on unshifted data was 0.04.
- MLflow runs with a read-only filesystem and stores agent traces. With job
  execution disabled it used about 400 MiB (peak 909 MiB, limit 1536 MiB).

### Argo CD and alerts on Minikube, 1-2 January 2027 (UTC)

Published images from merge commit `8edbefc`, Argo CD v3.6.7:

- All four applications are Synced and Healthy: `monitoring`,
  `breast-cancer-llm` and `breast-cancer-agent` from `main`, and
  `mlops-project1` (the API) from `deployment-gitops`.
- The API was synced once by hand at commit `3594519`, after PR #10 replaced an
  old image that had no `/metrics`. The pod did not restart, `/health` and
  `/predict` returned 200, and the API target stayed UP.
- Auto-sync is off for `mlops-project1` on this cluster, so new commits to
  `deployment-gitops` need a manual sync. `argocd/application.yaml` turns
  auto-sync, pruning and self-healing on when it is applied.
- Two faults were injected together at 23:47:46 (RUNBOOK 14.4 and 14.5):

| Alert | Pending seen | Firing seen | Cleared after restore |
|---|---|---|---|
| ApiLatencySLOBreach | 23:48:25 | 23:53:32 | 23:56:37 |
| LlmSelectionFailing | 23:49:03 | 23:51:17 | 23:56:18 |

- Times come from checks about 19 seconds apart. Restore was at 23:53:33.
- The share of requests within 250 ms fell to 61-71% (target 95%).
- During the Ollama outage the agent still answered, with
  `llm_status=unavailable`. The API and agent did not restart.

**Still to verify:** how the Grafana dashboard looks in a browser, and the
RUNBOOK 14.1 setup on an empty cluster. ApiErrorBudgetFastBurn, ScrapeTargetDown
and FeatureDriftHigh have not been fired on Minikube; the last two fired in the
earlier local run, and the first is covered by the rule test only.
