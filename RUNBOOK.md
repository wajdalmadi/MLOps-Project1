# RUNBOOK
## Breast Cancer Classification: Production-Grade MLOps

## 1. Purpose

This runbook provides operational instructions for installing, running, testing, and troubleshooting the Breast Cancer Classification API.

The project uses:

- FastAPI for model serving.
- Scikit-learn for machine learning.
- MLflow for experiment tracking and model management.
- Docker for containerization.
- GitHub Actions for CI/CD automation.
- Trivy for security scanning.
- Kubernetes (Minikube) for deployment.
- Argo CD for GitOps management.

The API predicts whether a breast cancer tumor is **Malignant** or **Benign** based on 30 numerical input features.

> **Disclaimer:** This project is developed for educational purposes and is not intended for clinical diagnosis or medical decision-making.

---

## 2. Prerequisites

Install the following tools according to the operation you want to perform.

| Tool | Purpose |
|---|---|
| Python 3.12 | Running the application locally |
| Git | Cloning and managing the repository |
| Docker | Building and running containers |
| kubectl | Managing Kubernetes resources |
| Minikube | Running a local Kubernetes cluster |
| Argo CD | Managing deployments through GitOps |

For local development, Python and Git are sufficient.

For container operations, Docker must be installed and running.

For Kubernetes deployment, Minikube and kubectl must be configured and available.

---

## 3. Repository Setup

Clone the project repository:

```bash
git clone https://github.com/wajdalmadi/MLOps-Project1.git
```

Navigate to the project directory:

```bash
cd MLOps-Project1
```

---

## 4. Running the API Locally

### Step 1: Create a Virtual Environment

```bash
python -m venv .venv
```

### Step 2: Activate the Environment

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
source .venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Start the FastAPI Application

Run the following command from the repository root:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The API will be available at:

- Swagger documentation: http://127.0.0.1:8000/docs
- Health endpoint: http://127.0.0.1:8000/health

---

## 5. API Verification

After starting the application, verify that the API is accessible.

### Health Check

Open:

```text
http://127.0.0.1:8000/health
```

The health endpoint checks the availability of the API and its model.

### Prediction Test

1. Open the Swagger documentation at `/docs`.
2. Select the `POST /predict` endpoint.
3. Click **Try it out**.
4. Provide a valid JSON request containing all 30 required numerical features.
5. Click **Execute**.
6. Verify the prediction response.

The API returns a classification result:

- `Malignant`
- `Benign`

The response also includes the predicted class ID and malignant probability.

For detailed request and response examples, see `API.md`.

---

## 6. Running Automated Tests

The project uses Pytest for automated API testing.

From the repository root, execute:

```bash
python -m pytest -q
```

The project includes 58 tests (13 for the API). Install both requirement files
first, and run the agent's golden evaluation as well:

```bash
pip install -r requirements.txt -r llm/requirements.txt
python -m llm.golden_eval
```

A successful test execution should report that all tests passed.

---

## 7. Docker Operations

Docker is used to package the FastAPI application and its production model artifact into a container image.

### Step 1: Build the Docker Image

From the repository root:

```bash
docker build -t breast-cancer-api .
```

### Step 2: Run the Container

```bash
docker run --rm -p 8000:8000 breast-cancer-api
```

### Step 3: Verify the Containerized API

Open:

- http://localhost:8000/docs
- http://localhost:8000/health

### Step 4: Stop the Container

Press:

```text
Ctrl + C
```

### Useful Docker Commands

List running containers:

```bash
docker ps
```

List all containers:

```bash
docker ps -a
```

View container logs:

```bash
docker logs <container-id>
```

List available images:

```bash
docker images
```

---

## 8. Kubernetes Deployment with Minikube

The project uses Minikube to run the application in a local Kubernetes cluster.

**Note:** Run these commands in the environment where Minikube and the Kubernetes cluster are configured.

### Step 1: Start Minikube

```bash
minikube start --driver=docker
```

### Step 2: Verify the Cluster

```bash
minikube status
```

Check the cluster nodes:

```bash
kubectl get nodes
```

The node should be in the `Ready` state.

### Step 3: Check Deployment Resources

```bash
kubectl get deployments
kubectl get pods
kubectl get services
```

### Step 4: Inspect Deployment Details

```bash
kubectl describe deployment
```

To inspect a specific Pod:

```bash
kubectl describe pod <pod-name>
```

To view application logs:

```bash
kubectl logs <pod-name>
```

### Step 5: Access the API

First, identify the Kubernetes Service name:

```bash
kubectl get services
```

Then forward the service port:

```bash
kubectl port-forward service/<service-name> 8000:8000
```

Replace `<service-name>` with the actual Service name shown in the previous command.

Open:

- http://localhost:8000/docs
- http://localhost:8000/health

### Kubernetes Manifest Locations

The deployment manifests are stored in:

```text
k8s/
├── deployment.yaml
└── service.yaml
```

The Deployment configures the application container, replicas, health probes, and security settings.

The Service exposes the API internally within the Kubernetes cluster.

---

## 9. GitOps Operations with Argo CD

Argo CD manages the Kubernetes deployment using the GitOps approach.
To install it and register all four applications, see section 14.1.

The API application configuration is stored at:

```text
argocd/application.yaml
```

The Argo CD application monitors:

- Repository: `https://github.com/wajdalmadi/MLOps-Project1.git`
- Branch: `deployment-gitops`
- Manifest path: `k8s`
- Namespace: `default`

Automated synchronization, pruning, and self-healing are enabled.

### Verify Argo CD Application Status

```bash
kubectl get applications -n argocd
```

The expected application status is:

- **Sync Status:** Synced
- **Health Status:** Healthy

### Check Kubernetes Resources

```bash
kubectl get pods
kubectl get deployments
kubectl get services
```

### Self-Healing Behavior

When a Kubernetes resource is manually modified, Argo CD detects differences between the live cluster state and the desired Git configuration.

With self-healing enabled, Argo CD restores the resource to the desired state defined in Git.

---

## 10. Troubleshooting

| Problem | Possible Cause | Recommended Action |
|---|---|---|
| API fails to start | Missing dependencies | Run `pip install -r requirements.txt` |
| Port 8000 is unavailable | Another process uses the port | Stop the conflicting process or use another port |
| Docker build fails | Docker is not running or build configuration has an issue | Check Docker status and inspect build output |
| Container exits unexpectedly | Application startup error | Inspect logs using `docker logs <container-id>` |
| Kubernetes connection refused | Cluster is not running or kubectl context is incorrect | Check `minikube status` and `kubectl config current-context` |
| Pod is not ready | Image, configuration, or application startup issue | Use `kubectl describe pod <pod-name>` and `kubectl logs <pod-name>` |
| Service is unavailable | Service or Pod configuration issue | Check `kubectl get services` and `kubectl get endpoints` |
| Argo CD reports OutOfSync | Live resources differ from Git manifests | Check the configured repository, branch, and manifest path |

---

## 11. Shutdown Procedures

### Stop the Local API

Press `Ctrl + C` in the terminal running Uvicorn.

### Stop Docker Container

Press `Ctrl + C` if running interactively.

For a detached container:

```bash
docker stop <container-id>
```

### Stop Minikube

```bash
minikube stop
```

---

## 12. Important Project Information

- The production model artifact is stored at `models/production_model.joblib`.
- The API uses the packaged production model for inference.
- The API exposes `/health`, `/predict`, and `/docs`.
- The Kubernetes manifests are stored in the `k8s/` directory.
- Argo CD manages deployment synchronization through GitOps.
- The project uses a local Minikube environment rather than a production cloud Kubernetes cluster.

---

## 13. Related Documentation

For additional information, refer to:

- `README.md` — Project overview, architecture, and setup instructions.
- `API.md` — API endpoints and request/response details.
- `DOCKER.md` — Docker build and container instructions.
- `COST.md` — Project infrastructure cost analysis.
- `architecture.png` — System architecture diagram.

---

**Project:** Breast Cancer Classification — Production-Grade MLOps  
**Course:** AI381 — Machine Learning Operations  
**Repository:** https://github.com/wajdalmadi/MLOps-Project1


---

## 14. Part 2: monitoring and agent operations

SLOs, alert conditions and drift method: `docs/observability.md`.

### 14.1 First deployment

Run from the repository root in bash. Use at least 2 CPUs and 4 GiB for Minikube.

1. Start the cluster and create the Grafana secret (never commit it):

```bash
minikube start --driver=docker --cpus=2 --memory=4096
kubectl create namespace monitoring
read -rsp 'Grafana password: ' GP && echo
kubectl create secret generic grafana-admin -n monitoring \
  --from-literal=user=admin --from-literal=password="$GP"; unset GP
```

2. Install Argo CD. `--server-side` is needed because one CRD is too large for a
   normal apply. The last command stops parts this project does not use, to save
   memory:

```bash
kubectl create namespace argocd
kubectl apply -n argocd --server-side \
  -f https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.7/manifests/install.yaml
kubectl scale -n argocd --replicas=0 deploy/argocd-dex-server \
  deploy/argocd-notifications-controller deploy/argocd-applicationset-controller
kubectl rollout status -n argocd deploy/argocd-repo-server --timeout=240s
kubectl rollout status -n argocd statefulset/argocd-application-controller --timeout=240s
```

3. Register the applications. Ollama downloads its model on first start:

```bash
kubectl apply -f argocd/monitoring-application.yaml
kubectl apply -f deploy/argocd/llm-application.yaml
kubectl apply -f deploy/argocd/agent-application.yaml
kubectl apply -f argocd/application.yaml
```

   The last file turns on auto-sync, pruning and self-healing for the API. To
   keep syncing by hand, turn them off straight after applying it:

```bash
kubectl patch application mlops-project1 -n argocd --type merge \
  -p '{"spec":{"syncPolicy":{"automated":null}}}'
```

4. Check the result. Every application should be Synced and Healthy:

```bash
kubectl get applications -n argocd
kubectl get pods -A
kubectl get --raw '/api/v1/namespaces/monitoring/services/prometheus:9090/proxy/api/v1/targets?state=active' \
  | python3 -c "import json,sys; [print(t['labels']['job'], t['health']) for t in json.load(sys.stdin)['data']['activeTargets']]"
```

**Releasing a new version.** CI tags both images with the merge commit SHA.

- Agent: put the SHA in both `image:` lines of `deploy/agent/base/deployment.yaml`
  through a pull request to `main`.
- API: put the SHA in `k8s/deployment.yaml` on `deployment-gitops`. Argo CD
  deploys the API from that branch, **not** from `main`. Images older than
  `8edbefc` have no `/metrics`, so the API target would be DOWN.

To deploy without Argo CD:

```bash
kubectl apply -k deploy/llm/base
kubectl apply -f k8s/
kubectl apply -k deploy/agent/base
kubectl apply -k monitoring
```

### 14.2 Access (one terminal each)

```bash
kubectl port-forward svc/breast-cancer-api 8000:8000
kubectl port-forward -n agent svc/breast-cancer-agent 8001:8001 5000:5000
kubectl port-forward -n monitoring svc/prometheus 9090:9090
kubectl port-forward -n monitoring svc/grafana 3000:3000
```

Argo CD UI: `kubectl port-forward -n argocd svc/argocd-server 8080:443`, then
https://localhost:8080, user `admin`. Get the first password with
`kubectl get secret argocd-initial-admin-secret -n argocd -o jsonpath='{.data.password}' | base64 -d`.

Grafana: http://localhost:3000. Prometheus: http://localhost:9090/targets and
`/alerts`. MLflow traces: http://localhost:5000, experiment `AI381-Agent`.

Send traffic: `python scripts/generate_traffic.py --seconds 300`

### 14.3 Diagnosis

| Symptom | Check | Action |
|---|---|---|
| Target DOWN | `/targets` error text; `kubectl get endpoints -A` | 404 on `/metrics` means an old API image: fix the tag on `deployment-gitops` |
| Dashboard empty | Targets UP? Time range? Any traffic? | Send traffic; panels using `rate` need two scrapes |
| CPU/memory panels empty | `cadvisor` target | `kubectl auth can-i get nodes/metrics --as=system:serviceaccount:monitoring:prometheus` |
| High latency | API, LLM and retrieval latency panels | Open a slow trace and compare span times; check container CPU |
| 5xx errors | `kubectl logs deploy/breast-cancer-api` | `/health` returns 503 if the model cannot load; roll back the image tag |
| LLM failing | `kubectl get pods -n llm-serving`; `llm_status` on the llm span | `kubectl logs -n llm-serving deploy/ollama` |
| FeatureDriftHigh | Top 5 drift features panel | Check the caller's units and data source before considering retraining |
| MLflow OOMKilled | `kubectl describe pod -n agent` | Raise the sidecar memory limit |

When an alert fires: note its start time, find the matching panel, open a trace
from that time, fix through Git, and confirm the alert resolves.

### 14.4 Demo fault: LLM outage

Argo CD self-heal would undo the fault, so pause it first.

```bash
kubectl patch application breast-cancer-llm -n argocd --type merge \
  -p '{"spec":{"syncPolicy":{"automated":{"selfHeal":false}}}}'
kubectl scale deploy/ollama -n llm-serving --replicas=0
python scripts/generate_traffic.py --seconds 300
```

Expect `LlmSelectionFailing` after about 2–3 minutes. Requests still succeed
(fallback), and traces show `llm_status=unavailable`. Restore:

```bash
kubectl scale deploy/ollama -n llm-serving --replicas=1
kubectl patch application breast-cancer-llm -n argocd --type merge \
  -p '{"spec":{"syncPolicy":{"automated":{"selfHeal":true}}}}'
```

For a drift fault: `python scripts/generate_traffic.py --seconds 420 --shift 1.3`,
and restart the API deployment afterwards to clear the window.

### 14.5 Demo fault: latency SLO

This slows the running API container by cutting its CPU limit in place. It does
not restart the pod or change Git, and the fault ends if the pod is replaced.
Keep the API and agent port-forwards from 14.2 open.

```bash
POD=$(kubectl get pod -l app=breast-cancer-api -o jsonpath='{.items[0].metadata.name}')
kubectl patch pod "$POD" --subresource resize --patch \
  '{"spec":{"containers":[{"name":"api","resources":{"requests":{"cpu":"20m"},"limits":{"cpu":"20m"}}}]}}'
python scripts/generate_traffic.py --seconds 420
```

`ApiLatencySLOBreach` is pending within a minute and fires about 5 minutes
later. Restore, then send faster traffic so the alert clears sooner:

```bash
kubectl patch pod "$POD" --subresource resize --patch \
  '{"spec":{"containers":[{"name":"api","resources":{"requests":{"cpu":"100m"},"limits":{"cpu":"500m"}}}]}}'
python scripts/generate_traffic.py --seconds 200 --rate 20
```

### 14.6 Optimisation measurement

See section 3 of Part 2 in `COST.md`.

### 14.7 Sync and rollback

See what Argo CD wants to change before syncing. Refreshing changes nothing:

```bash
kubectl annotate application mlops-project1 -n argocd \
  argocd.argoproj.io/refresh=normal --overwrite
git fetch origin
git show origin/deployment-gitops:k8s/deployment.yaml | kubectl diff -f -
```

A removed `argocd.argoproj.io/tracking-id` line and a changed `generation` are
expected here: Argo CD adds the first itself. Any other line is a real change.

If auto-sync is off for the API, sync it once without deleting anything:

```bash
REV=$(git rev-parse origin/deployment-gitops)
kubectl patch application mlops-project1 -n argocd --type merge -p \
  "{\"operation\":{\"sync\":{\"revision\":\"$REV\",\"prune\":false,\"syncStrategy\":{\"apply\":{\"force\":false}}}}}"
kubectl get application mlops-project1 -n argocd
```

To roll back a bad release, undo it in Git, not in the cluster:

1. Find the last good image SHA with `git log -p -- k8s/deployment.yaml` (API, on
   `deployment-gitops`) or `git log -p -- deploy/agent/base/deployment.yaml`
   (agent, on `main`).
2. Put that SHA back through a pull request to the same branch and merge it.
3. The agent syncs by itself. For the API, use the sync command above if
   auto-sync is off.
4. Check `kubectl get applications -n argocd`, `/health` and the Prometheus targets.

Do not roll the API back to an image older than `8edbefc`: it has no `/metrics`.
The sync command was tested on Minikube; a full rollback has not been rehearsed.

### 14.8 Restart after the Codespace or machine stops

The cluster stops with its host. Do not run `minikube delete`, which erases the
model, traces and metrics.

```bash
minikube start
kubectl wait --for=condition=Ready pods --all -n llm-serving --timeout=600s
kubectl get pods -A
kubectl get applications -n argocd
```

Then start the port-forwards from 14.2 again. Grafana has no volume, so changes
made in its web page are lost; the dashboard is loaded from Git. The API loses
its drift window and needs 200 predictions before drift appears. This restart
has not been rehearsed.
