# COST.md

# Project Cost Analysis

## 1. Project Overview

This project implements a Breast Cancer Classification API using FastAPI, Docker, MLflow, Kubernetes, and GitOps.

The application was developed and tested primarily in a local development environment using Minikube.

## 2. Infrastructure and Service Costs

| Component | Usage | Estimated Direct Cost |
|---|---|---:|
| Python and Scikit-learn | Model training and inference | $0 |
| MLflow | Local experiment tracking | $0 |
| FastAPI | Local API hosting | $0 |
| Docker | Local containerization | $0 |
| Minikube and Kubernetes | Local deployment | $0 |
| Argo CD | Local GitOps deployment | $0 |
| GitHub Actions | CI/CD within the available free usage allowance | $0 within allowance |
| GitHub Container Registry | Container image storage within the applicable free allowance | $0 within allowance |

## 3. Estimated Operating Cost

The project does not use a paid cloud server or a paid inference API for its Part 1 deployment.

Therefore, the estimated direct cloud infrastructure cost for the local deployment is:

- **Per month:** $0
- **Per 1,000 prediction requests:** $0 in direct cloud infrastructure charges.

These estimates exclude electricity, internet access, and the cost of the computer used for local development.

GitHub Actions and GHCR usage may incur charges if the applicable account or service limits are exceeded.

## 4. Cost Assumptions and Limitations

- The API runs locally using Minikube or Docker.
- MLflow uses local experiment tracking.
- No paid LLM or external inference API is used.
- No cloud-hosted Kubernetes cluster is provisioned.
- No measured cloud billing data is available for this project.
- Actual hardware and electricity costs depend on the user's environment.

## 5. Conclusion

The project was designed to minimize infrastructure costs by using local development and deployment tools.

The estimated direct cloud infrastructure cost is zero under the assumptions described above. Any future cloud deployment or paid external service integration would require a new cost estimate.


---

# Part 2 — LLM, agent and observability

## 1. Reserved resources (from the manifests)

| Component | CPU request / limit | Memory request / limit | Storage |
|---|---|---|---|
| Part 1 API | 100m / 500m | 256Mi / 512Mi | none |
| Agent | 100m / 1 | 256Mi / 768Mi | none |
| MLflow (sidecar) | 100m / 1 | 512Mi / 1536Mi | 1Gi |
| Ollama (qwen2.5:1.5b) | 500m / 2 | 1Gi / 3Gi | 8Gi |
| Prometheus | 100m / 500m | 256Mi / 512Mi | 2Gi |
| Grafana | 50m / 500m | 128Mi / 512Mi | none |
| **Total** | **950m / 5.5** | **2.375Gi / 6.75Gi** | **11Gi** |

Argo CD and Kubernetes system pods are not included. The classifier artifact
is 3,073 bytes, so the Part 1 memory is the Python runtime and libraries.

## 2. Cost estimate

Minikube produces no cloud bill. This does not mean the system is free: it uses
the laptop's hardware and electricity, which were not measured.

Cloud equivalent: one AWS t3.large (2 vCPU, 8 GiB), us-east-1, Linux, on demand,
USD 0.0832 per hour (https://www.doit.com/compute/spot/us-east-1/t3.large,
looked up 2 January 2027). At 730 hours that is **USD 60.74 per month**.

Assumptions and exclusions:

- Requests fit on the node; limits exceed its CPU, so pods compete under load.
- t3 instances are burstable. Sustained CPU above baseline can add surplus
  credit charges (https://aws.amazon.com/ec2/instance-types/t3/).
- Disks, network, load balancer and a managed control plane are excluded.
- Tokens cost USD 0 per token: the model is self-hosted, so the cost is compute.

The request volumes below are assumptions, not observed traffic.

| Requests per month | Compute cost per 1,000 requests |
|---:|---:|
| 10,000 | USD 6.07 |
| 100,000 | USD 0.61 |
| 1,000,000 | USD 0.061 |

The last row assumes one node can serve that load, which was not tested with the
LLM in the path.

## 3. Optimisation: skip the LLM when there is only one candidate

The agent asks the LLM to choose one document from the retrieved candidates.
With one candidate the choice is already fixed, and the code returns that
document whatever the model says. `LLM_SKIP_SINGLE_CANDIDATE=1` skips the call,
so the answer text cannot change.

Measured with the six questions in `scripts/measure_optimization.py`
(retrieval is deterministic):

| Per pass of 6 questions | Before | After |
|---|---:|---:|
| LLM calls | 6 | 1 |

The saving depends on the question mix: questions matching several documents,
including every prediction request, still call the LLM.

### Live before/after

Measured on 1 January 2027 on Minikube (GitHub Codespaces, 2 CPUs, no GPU)
against the real Ollama pod with qwen2.5:1.5b. Each phase sent the same six
questions five times (30 requests), one at a time. Raw output:
`reports/optimization.json`.

| | Before | After | Change |
|---|---:|---:|---:|
| LLM calls | 30 | 5 | -83.3% |
| Input tokens | 2,295 | 475 | -79.3% |
| Output tokens | 240 | 40 | -83.3% |
| Ollama CPU time (s) | 30.29 | 4.98 | -83.6% |
| Mean latency (s) | 1.071 | 0.173 | -83.8% |
| Median latency (s) | 1.073 | below 0.001 | see note |
| Total time (s) | 32.144 | 5.181 | -83.9% |
| Identical answers | — | yes | |

- CPU time is the change in the Ollama container's own counter
  (`/sys/fs/cgroup/cpu.stat`), so other pods are not included.
- The median falls to almost zero because 25 of the 30 requests skip the LLM.
  The five requests that still call it are not faster; use the mean instead.
- An earlier run, made while the machine was still busy after loading images,
  gave 36.72 s and 5.13 s of CPU and the same calls, tokens and answers. The
  table uses the later, quieter run.
- Five of these six questions have one candidate, so this mix favours the
  change. The saving on real traffic depends on its own question mix.
- "Before" always ran first, after one uncounted warm-up request.

To repeat it:

```bash
kubectl port-forward -n llm-serving svc/ollama 11434:11434
LLM_BASE_URL=http://127.0.0.1:11434/v1 python -m scripts.measure_optimization --repeats 5 --ollama-cpu
```

PowerShell: `$env:LLM_BASE_URL="http://127.0.0.1:11434/v1"` first, then the
`python` command.

For reference, the 28 December live run recorded 84–90 input and 8 output tokens
per call (`docs/student2-live-verification.md`).

Fewer calls free CPU time on the node; the monthly bill only falls if that
allows a smaller node or more traffic on the same one.
