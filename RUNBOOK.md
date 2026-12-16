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

The project includes 13 API tests covering service behavior and input validation.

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

The application configuration is stored at:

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
