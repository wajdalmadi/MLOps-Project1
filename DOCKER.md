# Docker image

The container serves the existing FastAPI application on port `8000`. It includes `models/production_model.joblib`, runs as the unprivileged `app` user, and checks `/health` with a Docker health check.

## Build and run locally

Run these commands from the repository root:

```bash
docker build -t mlops-project1:local .
docker run --rm --name mlops-project1 -p 8000:8000 mlops-project1:local
```

## Smoke test

In another terminal, check the health endpoint:

```bash
curl http://127.0.0.1:8000/health
```

To send a real prediction using a sample from the same scikit-learn dataset bundled in the image:

```bash
docker exec mlops-project1 python -c "import json,urllib.request; from sklearn.datasets import load_breast_cancer; d=load_breast_cancer(as_frame=True); p={'features':d.data.iloc[0].to_dict()}; r=urllib.request.Request('http://127.0.0.1:8000/predict',data=json.dumps(p).encode(),headers={'Content-Type':'application/json'}); print(urllib.request.urlopen(r).read().decode())"
```

## GHCR image

After CI passes on `main`, GitHub Actions publishes:

```text
ghcr.io/wajdalmadi/mlops-project1:latest
ghcr.io/wajdalmadi/mlops-project1:<commit-sha>
```

Pull and run it with:

```bash
docker pull ghcr.io/wajdalmadi/mlops-project1:latest
docker run --rm -p 8000:8000 ghcr.io/wajdalmadi/mlops-project1:latest
```

The GitHub Actions workflow scans repository files and the built image with Trivy on pull requests and pushes to `main`. High and critical findings fail the image scan, except for `CVE-2025-47273`: Trivy reports setuptools from an earlier `python:3.12-slim` layer even though it is removed from the final runtime filesystem; the build venv uses setuptools 84.2.1. The narrow exception is recorded in `.trivyignore`. Only the publish job on `main` receives `packages: write`; it authenticates to GHCR using the automatically provided `GITHUB_TOKEN`. No credential is stored in the repository.
