# MLOps Project 1 – Deployment & GitOps

## Part 4: Kubernetes Deployment and GitOps

### 1. Overview

This part focuses on deploying the Breast Cancer Classification API using Kubernetes and managing the deployment through GitOps with Argo CD.

The application is deployed on a local Minikube cluster using a Docker image hosted on GitHub Container Registry (GHCR).

### 2. Technologies Used

- Docker
- Kubernetes
- Minikube
- kubectl
- GitHub Container Registry (GHCR)
- Argo CD
- Trivy

### 3. Docker Image

The application image was pulled from GitHub Container Registry.

**Image:**

```text
ghcr.io/wajdalmadi/mlops-project1:081b61df3a4b62910419d0607d79d1b04d679f59
```

The image was successfully pulled into Minikube.

The Kubernetes Deployment uses `imagePullPolicy: IfNotPresent` to use the locally available image.

### 4. Minikube Setup

Minikube was started using Docker as its driver.

```powershell
minikube start --driver=docker
```

The cluster status was checked using:

```powershell
minikube status
kubectl get nodes
```

The Minikube node reached the `Ready` state.

### 5. Kubernetes Configuration

Two Kubernetes manifests were created inside the `k8s/` directory.

**Deployment (`k8s/deployment.yaml`)**

The Deployment configuration includes:

- One replica of the API.
- Container port 8000.
- Startup probe.
- Readiness probe.
- Liveness probe.
- Health checks using the `/health` endpoint.

**Service (`k8s/service.yaml`)**

A ClusterIP Service was created to expose the API internally within the Kubernetes cluster on port 8000.

### 5.1 Container Security Hardening

Additional security settings were applied to the Kubernetes Deployment to reduce container security risks.

The following security controls were configured:

- `runAsNonRoot: true`: Runs the application as a non-root user (UID 999).
- `allowPrivilegeEscalation: false`: Prevents processes from gaining additional privileges.
- `readOnlyRootFilesystem: true`: Makes the container root filesystem read-only.
- `capabilities.drop: ALL`: Removes unnecessary Linux capabilities.
- `seccompProfile: RuntimeDefault`: Uses the default seccomp security profile.

Since the application may require temporary writable storage, an `emptyDir` volume was mounted at `/tmp`.

This allows temporary file operations while keeping the main container filesystem read-only.

### 5.2 Trivy Security Scanning

Trivy was integrated into the GitHub Actions workflow to scan repository files and the built Docker image.

Both repository scanning and image scanning completed successfully.

The Docker image scan reported the following results:

| Scan Target | Detected Vulnerabilities |
|---|---:|
| Debian Operating System | 0 |
| Python Packages | 0 |

These results represent the findings of the Trivy scan performed during the workflow run.

### 6. Deploying the Application

The Kubernetes resources were applied using:

```powershell
kubectl apply -f .\k8s\deployment.yaml
kubectl apply -f .\k8s\service.yaml
```

Deployment status was verified using:

```powershell
kubectl get pods
kubectl get deployment breast-cancer-api
kubectl get service breast-cancer-api
```

The API Pod reached the `Running` state, and the Deployment became available with one ready replica.

### 7. Testing the API

Port forwarding was used to access the API locally:

```powershell
kubectl port-forward service/breast-cancer-api 8001:8000
```

**Health Endpoint**

```powershell
Invoke-RestMethod http://localhost:8001/health
```

The endpoint returned:

```json
{
  "status": "ok",
  "model_loaded": true
}
```

**Prediction Endpoint**

The `/predict` endpoint was tested using a sample containing the 30 required input features.

The API successfully returned:

- Class ID: 0
- Prediction: Malignant
- Malignant Probability: approximately 0.99999999

This confirmed that the deployed API could load the production model and generate predictions.

### 8. GitOps with Argo CD

Argo CD was installed in the Minikube cluster in the `argocd` namespace.

The installation was verified by checking the Argo CD Pods.

The Argo CD Application configuration was created in:

```text
argocd/application.yaml
```

The application connects to the project GitHub repository:

```text
https://github.com/wajdalmadi/MLOps-Project1.git
```

It monitors the following branch and directory:

- Target Revision: `deployment-gitops`
- Path: `k8s`
- Destination Namespace: `default`

Automated synchronization and self-healing were enabled:

```yaml
syncPolicy:
  automated:
    prune: true
    selfHeal: true
```

The Application was successfully created and synchronized.

### 9. Self-Healing Test

To verify Argo CD self-healing, the Deployment replica count was manually changed:

```powershell
kubectl scale deployment breast-cancer-api --replicas=2
```

This introduced a difference between the live Kubernetes state and the desired state stored in Git.

Argo CD detected the difference and automatically restored the replica count to one.

The final Deployment status was checked using:

```powershell
kubectl get deployment breast-cancer-api
```

Observed result:

```text
NAME                READY   UP-TO-DATE   AVAILABLE
breast-cancer-api   1/1     1            1
```

The Argo CD dashboard also confirmed:

- Application Health: Healthy
- Sync Status: Synced

This verified that the self-healing mechanism was working correctly.

### 10. Git Branch and Version Control

The Kubernetes and Argo CD configuration files were committed to a separate branch:

```text
deployment-gitops
```

The changes were pushed to GitHub and submitted through a Pull Request targeting the `main` branch.

### 11. Conclusion

The Breast Cancer Classification API was successfully deployed on Minikube using Kubernetes.

The API endpoints were tested successfully, and Argo CD was configured to synchronize Kubernetes resources from GitHub.

Additional container security controls were applied, including a read-only root filesystem and non-root execution.

Trivy scans completed successfully, reporting zero detected vulnerabilities in the Debian operating system and Python packages in the scanned image.

The self-healing test demonstrated that Argo CD could detect manual configuration changes and automatically restore the desired state defined in Git.

Therefore, the deployment and GitOps workflow was successfully implemented and verified.