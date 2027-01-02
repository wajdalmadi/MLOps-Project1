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

Part 2 adds an agent that answers questions about the service and can call the prediction API. It uses a self-hosted LLM and is monitored end to end.

| Component | Namespace | Manifests | Argo CD application |
|---|---|---|---|
| Prediction API | `default` | `k8s/` | `mlops-project1` |
| Agent and MLflow traces | `agent` | `deploy/agent/base` | `breast-cancer-agent` |
| Ollama (`qwen2.5:1.5b`) | `llm-serving` | `deploy/llm/base` | `breast-cancer-llm` |
| Prometheus and Grafana | `monitoring` | `monitoring/` | `monitoring` |

Deploy the whole stack with [RUNBOOK.md, section 14](RUNBOOK.md#14-part-2-monitoring-and-agent-operations).

SLOs, alerts and drift: [docs/observability.md](docs/observability.md).

Cost and the measured optimisation: [COST.md](COST.md).

---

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

```mermaid
flowchart LR
    User([User]) -->|POST /ask| Guard

    subgraph agentns[Namespace agent]
        Guard[Guardrails] -->|allowed| Retrieve[Retrieval]
        Retrieve --> Route{Prediction request?}
        Agent[Agent response]
        Traces[(MLflow traces)]
    end

    subgraph defaultns[Namespace default]
        API[Prediction API and Part 1 model]
    end

    subgraph llmns[Namespace llm-serving]
        Ollama[Ollama qwen2.5 1.5b]
    end

    Guard -->|refused| Agent
    Route -->|yes: POST /predict| API
    API -->|class and probability| Agent
    Route -->|no| Ollama
    Retrieve -->|candidate documents| Ollama
    Ollama -->|selected document| Agent
    Guard -.->|spans| Traces
    Retrieve -.->|spans| Traces
    API -.->|tool call| Traces
    Ollama -.->|LLM call| Traces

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
