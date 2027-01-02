# Breast Cancer Classification: Production-Grade MLOps Project

**Course:** AI381 Machine Learning Operations (MLOps)  
**Project:** Part 1, a production-grade ML service; Part 2, an LLM agent with observability and FinOps

---

## 1. Project Overview

This project implements an end-to-end Machine Learning Operations (MLOps) pipeline for a Breast Cancer Classification service.

The system covers the complete machine learning lifecycle, from dataset preparation and model training to experiment tracking, model evaluation, API serving, containerization, automated CI/CD, and Kubernetes deployment using GitOps.

The application provides a REST API that predicts whether a breast cancer tumor is **Malignant** or **Benign** based on 30 numerical input features.

> **Disclaimer:** This project is developed for educational purposes and is not intended for clinical diagnosis or medical decision-making.

### Part 2 at a glance

Part 2 adds an agent that answers questions about the service and can call the
prediction API. It uses a self-hosted LLM and is monitored end to end.

| Component | Namespace | Manifests | Argo CD application |
|---|---|---|---|
| Prediction API | `default` | `k8s/` | `mlops-project1` |
| Agent and MLflow traces | `agent` | `deploy/agent/base` | `breast-cancer-agent` |
| Ollama (`qwen2.5:1.5b`) | `llm-serving` | `deploy/llm/base` | `breast-cancer-llm` |
| Prometheus and Grafana | `monitoring` | `monitoring/` | `monitoring` |

Deploy the whole stack with [RUNBOOK.md, section 14](RUNBOOK.md#14-part-2-monitoring-and-agent-operations).
SLOs, alerts and drift: [docs/observability.md](docs/observability.md).
Cost and the measured optimisation: [COST.md](COST.md).

## 2. System Architecture

### Part 1

The following diagram illustrates the main stages of Part 1:

![Breast Cancer Classification MLOps Architecture](architecture.png)

### Part 1 Overview

1. **Model Development:** Dataset preparation, model training, MLflow experiment tracking, evaluation, and promotion gate.
2. **CI/CD and Image Publishing:** GitHub Actions, automated tests, Trivy security scanning, Docker image building, and publishing to GHCR.
3. **GitOps Deployment:** Kubernetes deployment on Minikube, with Argo CD synchronizing manifests from Git.
4. **Live Prediction:** FastAPI receives prediction requests, validates input features, uses the cached production model, and returns JSON predictions.

### Part 2
![Breast Cancer Classification MLOps Architecture](Screenshot.png)
```mermaid
flowchart LR
  User([User]) -->|POST /ask| Guard

  subgraph agentns[Namespace agent]
    Guard[Guardrails] -->|allowed| Retrieve[Retrieval]
    Retrieve --> Route{Prediction request?}
    Traces[(MLflow traces)]
  end

  subgraph defaultns[Namespace default]
    API[Prediction API and Part 1 model]
  end

  subgraph llmns[Namespace llm-serving]
    Ollama[Ollama qwen2.5 1.5b]
  end

  Guard -->|refused| Answer([Answer])
  Route -->|yes: POST /predict| API
  API -->|class and probability| Ollama
  Route -->|no| Ollama
  Ollama -->|selected document| Answer
  Guard -.->|spans| Traces

  subgraph monns[Namespace monitoring]
    Prom[Prometheus and alert rules] --> Graf[Grafana]
  end
  API -.->|/metrics| Prom
  agentns -.->|/metrics| Prom
  llmns -.->|container CPU and memory| Prom

  subgraph gitops[GitOps]
    Actions[GitHub Actions] --> GHCR[GHCR images]
    Git[Git manifests] --> Argo[Argo CD: 4 applications]
  end
  Argo -.->|sync| agentns
  Argo -.->|sync| defaultns
  Argo -.->|sync| llmns
  Argo -.->|sync| monns
```

How one question is handled:

1. **Guardrails** refuse long inputs, known prompt-injection phrases and personal data
   such as email addresses and phone numbers.
2. **Retrieval** finds matching reference documents, in English or Arabic.
3. For a prediction request, the agent's code checks the 30 features and calls
   the Part 1 API. The code makes this decision, not the LLM.
4. **The LLM** chooses one of the retrieved documents. The call is skipped when
   only one document matches. If the LLM fails, the best match is used.
5. The answer is the prewritten document text, plus the API's prediction if
   there is one. The LLM cannot change the prediction or write free text.
6. MLflow stores a trace with a span for each step, and Prometheus collects metrics.

## 3. Machine Learning Pipeline

### Dataset

The project uses the Breast Cancer Wisconsin dataset provided by Scikit-learn.

- **Samples:** 569
- **Input features:** 30 numerical features
- **Target classes:** Malignant and Benign
- **Target mapping:** 0 = Malignant, 1 = Benign

The dataset is divided into training and testing subsets using an 80/20 split, with stratification to preserve class distribution.

### Models

Two classification models were trained and evaluated:

- Logistic Regression with StandardScaler preprocessing.
- Random Forest Classifier.

### Model Evaluation

The following results were obtained on the test set:

| Metric | Logistic Regression | Random Forest |
|---|---:|---:|
| Accuracy | 98.25% | 95.61% |
| Malignant Precision | 97.62% | 95.12% |
| Malignant Recall | 97.62% | 92.86% |
| Malignant F1-score | 97.62% | 93.98% |

Malignant-class recall was considered an important evaluation metric because missing a malignant case is a significant classification concern.

Logistic Regression achieved the stronger overall results in this experiment.

### Model Promotion Gate

A promotion gate was implemented to evaluate model performance against predefined criteria before approving a model for production.

The promotion criteria require:

- Minimum malignant recall: 0.95.
- Minimum malignant F1-score: 0.95.

Logistic Regression passed the promotion criteria, while Random Forest did not meet the required thresholds.

The approved model is saved as:

`models/production_model.joblib`

The saved artifact includes the preprocessing pipeline and classifier, allowing the API to use the same preprocessing applied during training.

## 4. Experiment Tracking with MLflow

MLflow is used to track and manage machine learning experiments.

The experiment records:

- Model parameters.
- Evaluation metrics.
- Training runs.
- Model artifacts.

**Experiment name:** `Breast_Cancer_Classification`

**Model Registry name:** `BreastCancerClassifier`

The approved model is registered and identified using the `approved` alias.

The API uses the exported production artifact, `models/production_model.joblib`, rather than querying the MLflow Registry for every prediction request.

## 5. FastAPI Prediction Service

The project provides a REST API built using FastAPI.

**Main application:** `app/main.py`

**Input schemas:** `app/schemas.py`

### Available Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Checks API and model availability |
| POST | `/predict` | Returns a breast cancer classification prediction |
| GET | `/docs` | Opens interactive Swagger API documentation |

### Prediction Input

The `/predict` endpoint accepts a JSON object containing a `features` property with all 30 required numerical feature values.

Feature names must match the Breast Cancer Wisconsin dataset columns. The API validates the input and arranges values in the model's expected order.

Missing features, unknown features, non-numeric values, and non-finite values are rejected with an appropriate validation error.

### Model Loading and Caching

The API loads `models/production_model.joblib` when the model is first accessed through `/health` or `/predict`.

The `lru_cache` mechanism keeps the loaded model available for subsequent requests, avoiding repeated disk loading.

### Example Prediction Response

```json
{
  "class_id": 0,
  "label": "Malignant",
  "probability_malignant": 0.9999999938818932
}
```

Class mapping:

- `0`: Malignant
- `1`: Benign

For additional request and response details, see [API.md](API.md).

## 6. Automated Testing

Automated API tests are implemented using Pytest.

**Test directory:** `tests/`

The project includes 58 tests. 13 cover the API; the others cover the agent,
guardrails, LLM benchmark helpers and monitoring.

Run the tests using:

```bash
pip install -r requirements.txt -r llm/requirements.txt
python -m pytest -q
python -m llm.golden_eval
```

The golden evaluation runs 25 agent cases and fails below a score of 0.9.

## 7. Docker Containerization

The application is containerized using Docker.

The Dockerfile uses a multi-stage build based on Python 3.12 slim.

The container includes:

- FastAPI application.
- Required Python dependencies.
- Production model artifact.
- Health-check configuration.
- Non-root execution.

The production model is packaged inside the image so the API can load it without depending on a separate local MLflow installation.

For detailed Docker build and container instructions, see [DOCKER.md](DOCKER.md).

## 8. Quick Start

This section provides two ways to run the project:

- **Part 1:** Run the Breast Cancer Classification API using Docker.
- **Part 2:** Deploy the complete MLOps system on Minikube using Argo CD.

### 8.1 Run Part 1 — API with Docker

**Prerequisites**

- Docker installed and running.
- Internet connection.

**Start the API**

```bash
docker run --rm -p 8000:8000 ghcr.io/wajdalmadi/mlops-project1:latest
```

Docker automatically pulls the published image from GitHub Container Registry if it is not available locally.

**Access the API**

- Swagger documentation: http://localhost:8000/docs
- Health check: http://localhost:8000/health

Press `Ctrl+C` to stop the container.

> **Note:** If port 8000 is already in use, map another host port, for example `8001:8000`, and access the API at http://localhost:8001/docs.

### 8.2 Run Part 2 — Full MLOps Stack

Part 2 deploys the prediction API, AI agent, Ollama LLM, MLflow tracking, Prometheus, and Grafana on Minikube. Argo CD manages the Kubernetes resources through GitOps.

**Prerequisites**

- Docker installed and running.
- Minikube and kubectl installed.
- At least 2 CPUs and 4 GiB of memory allocated to Minikube.
- Approximately 15 GB of free disk space.
- Internet access to pull container images and download the LLM model.
- Python 3.12 for the project scripts and tests.

**Deploy the system**

Follow [RUNBOOK.md — Section 14.1](RUNBOOK.md#141-first-deployment) for the initial cluster and Argo CD deployment. The Quick Start assumes that the deployment procedure has completed; it does not install Argo CD by itself.

**Verify the deployment**

```bash
kubectl get applications -n argocd
kubectl get pods -A
```

Check that the Argo CD applications are Synced and Healthy and that the required pods are running.

**Access the services**

Run each command in a separate terminal and keep each port-forward process running:

```bash
kubectl port-forward svc/breast-cancer-api 8000:8000
```

```bash
kubectl port-forward -n agent svc/breast-cancer-agent 8001:8001 5000:5000
```

```bash
kubectl port-forward -n monitoring svc/prometheus 9090:9090
```

```bash
kubectl port-forward -n monitoring svc/grafana 3000:3000
```

The services are available at:

| Component | URL |
|---|---|
| Prediction API Swagger | http://localhost:8000/docs |
| Agent API | http://localhost:8001 |
| MLflow | http://localhost:5000 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 |

**Send a test request to the agent**

```bash
curl -s -X POST http://127.0.0.1:8001/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"What do malignant and benign probability mean?"}'
```

The agent uses the LLM to select relevant retrieved information. When classification features are provided, the agent can call the Part 1 prediction API.

**Inspect traces and monitoring**

- Open MLflow at http://localhost:5000 and select the `AI381-Agent` experiment to inspect agent traces.
- Open Grafana at http://localhost:3000 to inspect application metrics, LLM token usage, and drift monitoring.
- Open Prometheus at http://localhost:9090 to inspect metrics and alert rules. The targets page is available at http://localhost:9090/targets.

**Generate test traffic**

To generate traffic for five minutes while observing the Grafana dashboard:

```bash
python scripts/generate_traffic.py --seconds 300
```

For alert testing, recovery procedures, and additional troubleshooting, see [RUNBOOK.md](RUNBOOK.md).

### 8.3 Troubleshooting

| Problem | Action |
|---|---|
| Application is OutOfSync | Run `kubectl describe application <name> -n argocd`. Review the diff before syncing; see RUNBOOK Section 14.7. |
| API target is DOWN with a 404 | The deployed API image may be too old to expose `/metrics`. Check the image tag on the `deployment-gitops` branch. |
| First LLM answer is slow | This can happen while Ollama loads the model after being idle. Send a warm-up question before a demo. |
| `llm_status` is `unavailable` | Check the pods with `kubectl get pods -n llm-serving` and inspect the Ollama logs with `kubectl logs -n llm-serving deploy/ollama`. |
| Grafana panels are empty | Generate traffic and check that Prometheus targets are UP at http://localhost:9090/targets. |
| `port-forward` stops working | The pod may have been replaced. Stop the old process and run the port-forward command again. |
| Cluster is unavailable after a break | The Codespace or machine may have stopped. Follow the recovery instructions in RUNBOOK Section 14.8. |

For more diagnosis steps, see [RUNBOOK.md — Section 14.3](RUNBOOK.md#143-diagnosis).

## 9. CI/CD and Security Scanning

GitHub Actions automates the project's quality and delivery workflow.

The `verify` job performs the following steps:

1. Code linting with Ruff.
2. Automated tests with Pytest.
3. Golden evaluation of the agent.
4. Prometheus alert rule tests and Kubernetes manifest rendering.
5. Trivy repository filesystem scanning.
6. API image building and Trivy image scanning.
7. Agent image building.

After the `verify` job succeeds, the `publish` and `publish-agent` jobs publish both images to GitHub Container Registry (GHCR) on pushes to the `main` branch, tagged `latest` and with the commit SHA.

The workflow uses the GitHub-provided `GITHUB_TOKEN` with the required package permissions.

The images are published to:

- `ghcr.io/wajdalmadi/mlops-project1`
- `ghcr.io/wajdalmadi/mlops-project1-agent`

The automated workflow validates the application and container image before publishing.

## 10. Kubernetes Deployment

The application is deployed locally using Minikube.

### Deployment Manifests

The Kubernetes manifests are located in:

- `k8s/deployment.yaml`
- `k8s/service.yaml`

The Kubernetes Deployment configures:

- One API replica.
- Container port 8000.
- Startup, readiness, and liveness probes.
- Health checks through `/health`.

A ClusterIP Service exposes the API internally within the cluster.

### Container Security

The Kubernetes deployment applies additional security settings:

- Runs as a non-root user.
- Disables privilege escalation.
- Uses a read-only root filesystem.
- Drops unnecessary Linux capabilities.
- Uses the RuntimeDefault seccomp profile.
- Mounts a writable temporary volume at `/tmp`.

## 11. GitOps with Argo CD

Argo CD manages the Kubernetes deployment using the GitOps approach.

Four applications are defined: `argocd/application.yaml` (API),
`argocd/monitoring-application.yaml`, `deploy/argocd/agent-application.yaml` and
`deploy/argocd/llm-application.yaml`. The last three follow `main`.

The API application monitors:

- **Repository:** `https://github.com/wajdalmadi/MLOps-Project1.git`
- **Branch:** `deployment-gitops`
- **Path:** `k8s`
- **Destination namespace:** `default`

Automated synchronization, pruning, and self-healing are enabled.

### Self-Healing Verification

The self-healing mechanism was tested by manually changing the Deployment replica count to two.

Argo CD detected the difference between the live cluster state and the desired configuration in Git, then restored the replica count to one.

The application returned to:

- **Health:** Healthy
- **Sync:** Synced

This verified that Argo CD was enforcing the desired deployment state.

## 12. Running the Project Locally

This section explains how to run the application directly using Python instead of Docker.

### Prerequisites

- Python 3.12 or compatible Python environment.
- Git.

### Step 1: Clone the Repository

```bash
git clone https://github.com/wajdalmadi/MLOps-Project1.git
cd MLOps-Project1
```

### Step 2: Create a Virtual Environment

```bash
python -m venv .venv
```

Activate the environment.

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

### Step 4: Start the API

From the repository root:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open the interactive API documentation:

http://127.0.0.1:8000/docs

Check the health endpoint:

http://127.0.0.1:8000/health

For complete API usage instructions, refer to [API.md](API.md).

## 13. Project Documentation

The project includes the following documentation files:

| File | Description |
|---|---|
| [README.md](README.md) | Project overview, architecture, and setup instructions |
| [RUNBOOK.md](RUNBOOK.md) | Operational procedures, deployment, verification, and troubleshooting |
| [COST.md](COST.md) | Infrastructure cost analysis and cost assumptions |
| [API.md](API.md) | API endpoints, input format, and response details |
| [docs/observability.md](docs/observability.md) | SLOs, alerts, drift method, and what was verified |
| [docs/llm-serving.md](docs/llm-serving.md) | Ollama deployment |
| [llm/README.md](llm/README.md) | Agent |
| [DOCKER.md](DOCKER.md) | Docker build and container execution instructions |
| [architecture.png](architecture.png) | End-to-end MLOps architecture diagram |

## 14. Project Structure

The following structure reflects the repository layout:

```text
MLOps-Project1/
│
├── .github/
│   └── workflows/
│
├── app/
│   ├── main.py
│   ├── monitoring.py
│   └── schemas.py
│
├── argocd/
│   ├── application.yaml
│   └── monitoring-application.yaml
│
├── deploy/
│   ├── agent/base/
│   ├── argocd/
│   └── llm/base/
│
├── docs/
│
├── k8s/
│   ├── deployment.yaml
│   └── service.yaml
│
├── llm/
│
├── models/
│   └── production_model.joblib
│
├── monitoring/
│   ├── grafana/
│   └── prometheus/
│
├── reports/
│
├── scripts/
│
├── screenshots/
│
├── src/
│   ├── predict.py
│   ├── promotion_gate.py
│   ├── register_model.py
│   └── train.py
│
├── tests/
│
├── .dockerignore
├── .gitignore
├── .trivyignore
├── API.md
├── COST.md
├── DOCKER.md
├── Dockerfile
├── Dockerfile.agent
├── README.md
├── RUNBOOK.md
├── architecture.png
└── requirements.txt
```

## 15. Team Contributions

The project was developed collaboratively by four team members:

| Area (Part 1) | Main Responsibilities |
|---|---|
| ML & Data | Dataset preparation, model training, evaluation, MLflow tracking, promotion gate, and model registration |
| Backend & Testing | FastAPI service, endpoints, input validation, and automated API tests |
| Docker & CI/CD | Dockerfile, GitHub Actions, Trivy scanning, and GHCR publishing |
| Deployment & GitOps | Kubernetes manifests, Minikube deployment, Argo CD, and self-healing verification |

| Member | Part 1 | Part 2 |
|---|---|---|
| Shatha Arar | Backend and testing | LLM serving with Ollama, model benchmark and selection memo, structured LLM selection |
| Rahaf Hamad | Docker and CI/CD | Agent, prediction tool, retrieval and MLflow tracing |
| Lana | Deployment and GitOps | Guardrails and golden evaluation in CI |
| Wajd Almadi | ML and data | Observability, SLOs, drift, FinOps and Argo CD rollout |

## 16. Limitations

- The project uses a built-in educational dataset.
- Model performance is based on a specific train/test split.
- The deployment environment uses local Minikube rather than a production cloud cluster.
- Guardrails match known patterns. Reworded attacks, names and record numbers can get through.
- The golden evaluation in CI runs without the LLM and uses a mocked prediction API.
- The service is intended for educational demonstration and is not a clinically validated medical diagnostic system.

## 17. Conclusion

This project demonstrates an end-to-end MLOps workflow for deploying a machine learning classification service.

It integrates model development, experiment tracking, model promotion, API development, automated testing, Docker containerization, security scanning, Kubernetes deployment, and GitOps automation.

The resulting system provides a reproducible and structured workflow for managing and serving a machine learning model as an API.

---

**Repository:** [MLOps-Project1](https://github.com/wajdalmadi/MLOps-Project1)  
**Course:** AI381: Machine Learning Operations

## Deployment and GitOps Evidence

The following screenshots provide evidence of the Kubernetes deployment, Argo CD synchronization, security scanning, and self-healing test.

### Argo CD Application — Synced and Healthy

![Argo CD Healthy](screenshots/argocd-healthy.png)

### Kubernetes Deployment, Pod, and Service Status

![Kubernetes Status](screenshots/kubernetes-status1.png)

### Trivy Security Scan Results

![Trivy Security Scan](screenshots/trivy-scan.png)

### Argo CD Self-Healing Test

![Self-Healing](screenshots/self-healing.png)
