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
