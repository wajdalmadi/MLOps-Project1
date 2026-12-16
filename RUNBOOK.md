# RUNBOOK: Breast Cancer Classification MLOps

## 1. Purpose

This runbook describes how to install, run, verify, and troubleshoot the Breast Cancer Classification API.

The project uses FastAPI for model serving, Docker for containerization, Minikube for local Kubernetes deployment, and Argo CD for GitOps management.

## 2. Prerequisites

Install the following tools depending on the deployment method:

- Python 3.12 or compatible version.
- Git.
- Docker.
- Minikube.
- kubectl.
- Argo CD (for GitOps deployment).

## 3. Run the API Locally

### Step 1: Clone the Repository

```bash
git clone https://github.com/wajdalmadi/MLOps-Project1.git
cd MLOps-Project1
```

### Step 2: Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it:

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

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The API should now be available at:

- API documentation: http://127.0.0.1:8000/docs
- Health endpoint: http://127.0.0.1:8000/health

## 4. Verify the API

Check whether the service is running by opening:

```text
http://127.0.0.1:8000/health
```

To test the prediction endpoint:

1. Open the Swagger documentation at `/docs`.
2. Select `POST /predict`.
3. Provide a valid JSON request containing all 30 required numerical features.
4. Execute the request.
5. Verify that the response contains the predicted class and malignant probability.

The API supports two prediction labels:

- `Malignant`
- `Benign`

## 5. Run Automated Tests

From the repository root, execute:

```bash
python -m pytest -q
```

The project includes 13 API tests covering service behavior and input validation.

## 6. Run with Docker

### Step 1: Build the Image

From the repository root:

```bash
docker build -t breast-cancer-api .
```

### Step 2: Start the Container

```bash
docker run --rm -p 8000:8000 breast-cancer-api
```

### Step 3: Verify

Open:

- http://localhost:8000/docs
- http://localhost:8000/health

To stop the container, press `Ctrl+C`.

## 7. Kubernetes Deployment with Minikube

### Step 1: Start Minikube

```bash
minikube start --driver=docker
```

### Step 2: Verify the Cluster

```bash
kubectl get nodes
```

### Step 3: Check Deployment Resources

```bash
kubectl get deployments
kubectl get pods
kubectl get services
```

The project Kubernetes manifests are located in:

- `k8s/deployment.yaml`
- `k8s/service.yaml`

### Step 4: Access the API

Identify the Service name:

```bash
kubectl get services
```

Then forward the service port, replacing `<service-name>` with the actual Service name:

```bash
kubectl port-forward service/<service-name> 8000:8000
```

Open:

```text
http://localhost:8000/docs
```

## 8. GitOps Operations with Argo CD

Argo CD manages the Kubernetes deployment using the application configuration in:

```text
argocd/application.yaml
```

The application monitors the Git repository and the `deployment-gitops` branch, using the `k8s` directory as its deployment path.

Check the application status:

```bash
kubectl get applications -n argocd
```

The expected application status is:

- **Sync:** Synced
- **Health:** Healthy

Argo CD automated synchronization, pruning, and self-healing are enabled.

When Kubernetes resources are changed manually, Argo CD can detect differences from the desired Git state and restore the configured state.

## 9. Troubleshooting

| Issue | Recommended Action |
|---|---|
| API does not start | Check Python version and installed dependencies. |
| Port 8000 is already in use | Stop the process using the port or select another available port. |
| Docker build fails | Check Docker status and verify the Dockerfile and project files. |
| Container is not running | Run `docker ps -a` and inspect logs using `docker logs <container-id>`. |
| Minikube is not running | Run `minikube status` and start the cluster if necessary. |
| Pod is not ready | Run `kubectl describe pod <pod-name>` and `kubectl logs <pod-name>`. |
| Argo CD reports OutOfSync | Check the Git branch, manifest path, and application synchronization status. |

## 10. Shutdown Procedures

Stop the local API or Docker container using `Ctrl+C`.

To stop Minikube:

```bash
minikube stop
```

To inspect running containers:

```bash
docker ps
```

To inspect Kubernetes resources:

```bash
kubectl get pods
kubectl get services
```

## 11. Important Notes

- The production model artifact is stored at `models/production_model.joblib`.
- The API uses the packaged production model for inference.
- The Kubernetes deployment uses Minikube for local demonstration.
- Argo CD manages deployment changes through GitOps.
- This project is intended for educational purposes and is not a clinically validated medical diagnostic system.

For additional project details, API usage, and architecture, refer to `README.md` and `API.md`.
