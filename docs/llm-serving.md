# LLM serving and GitOps runbook

## Architecture

```mermaid
flowchart LR
  Git[GitHub main] --> Argo[Argo CD]
  Argo --> Deploy[Minikube Ollama Deployment]
  Deploy --> PVC[Model PVC]
  Agent[Agent] --> Service[Ollama ClusterIP :11434]
  Service --> Deploy
  Agent --> API[Part 1 FastAPI /predict]
  Agent --> Trace[MLflow traces]
```

The agent can use `http://ollama.llm-serving.svc.cluster.local:11434/v1` when running inside the cluster. For a laptop process, use the port-forward below and set `LLM_BASE_URL=http://127.0.0.1:11435/v1`. The Part 1 API address is configured separately by the agent owner. The model ID is `qwen2.5:1.5b`.

## Prerequisites

Minikube, kubectl, Argo CD in the `argocd` namespace, a default dynamic storage class and internet access for the first image/model download. Check available RAM and disk first. The PVC requests 8 GiB for the comparison models. One replica uses a Recreate strategy with a ReadWriteOnce volume.

The deployment uses the community-maintained [Alpine Ollama CPU image](https://hub.docker.com/r/alpine/ollama/tags) at version 0.40.21. The official GPU-inclusive image timed out while pulling on the laptop. The smaller image is pinned to its multi-platform index digest and runs on CPU. Its publisher and build recipe can be reviewed in the [image source repository](https://github.com/alpine-docker/ollama). Verify an actual model response after deployment.

## Deploy through GitOps

The Application follows `main`, so changes deploy after they are merged. From the group repository root:

```bash
minikube status
kubectl get storageclass
kubectl kustomize deploy/llm/base
kubectl apply -f deploy/argocd/llm-application.yaml
kubectl -n argocd get application breast-cancer-llm
kubectl -n llm-serving rollout status deployment/ollama --timeout=1200s
kubectl -n llm-serving get pods,svc,pvc
```

The init container downloads the model to the PVC on the first start. Inspect progress with `kubectl -n llm-serving logs deployment/ollama -c download-model`. If the pod is pending, inspect `kubectl -n llm-serving describe pod -l app=ollama` and check storage and memory. The existing cluster may have other workloads running, so check `docker stats --no-stream minikube` and `free -h` before starting inference. Argo CD applies the manifests from Git. Change the model in `kustomization.yaml` in a PR. Kustomize changes the ConfigMap name, which updates the pod template and reruns the init container.

## Test and hand off

Keep this port-forward running in a separate terminal:

```bash
kubectl -n llm-serving port-forward svc/ollama 11435:11434
```

In another terminal:

```bash
curl -fsS http://127.0.0.1:11435/api/tags
curl -fsS http://127.0.0.1:11435/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen2.5:1.5b","messages":[{"role":"user","content":"Say hello."}],"max_tokens":32}'
```

Share the URL and model ID with the agent owner. Do not expose the unauthenticated Ollama service to the public internet. The service is for a local educational environment.

## Compare models

Pull the second candidate into the same PVC:

```bash
kubectl -n llm-serving exec deployment/ollama -- ollama pull qwen2.5:3b
python3 scripts/benchmark_llm.py
```

Run the benchmark when teammates are not using the service. It unloads each model after its turn. Review the JSON outputs, update `MODEL_SELECTION_MEMO.md` with the measurements and final choice, and commit the report. First-request latency includes loading only if the model was not already resident. The small keyword check is not a clinical quality evaluation.

## Demo and rollback

Show the Application as Synced/Healthy, the running pod and a successful request. For a reversible fault, change a deployment setting in a PR, observe the resulting condition and restore the healthy configuration in Git. Keep the PVC and model data. Record the actual sync and recovery results in the group repository.
