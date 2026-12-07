# Breast Cancer Classification API

This FastAPI service loads `models/production_model.joblib` and exposes a health check and a prediction endpoint.

## Run locally

From the repository root, activate the project environment and start the server:

```bash
source .venv/Scripts/activate
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` for the interactive API page.

## `GET /health`

Returns `200 OK` when the production model loads successfully:

```json
{"status":"ok","model_loaded":true}
```

Returns `503 Service Unavailable` if the model artifact is missing or cannot be loaded.

## `POST /predict`

Accepts a JSON object with a `features` property containing all 30 numeric feature names expected by the model. The feature names must match the Breast Cancer Wisconsin dataset columns. Values may be sent in any order; the service arranges them in the model's expected order. Missing features, unknown features, non-numeric values, and non-finite values are rejected with `422 Unprocessable Entity`.

Example response:

```json
{
  "class_id": 0,
  "label": "Malignant",
  "probability_malignant": 0.9999999938818932
}
```

Class mapping: `0` is `Malignant`; `1` is `Benign`. `probability_malignant` is the model's probability for the Malignant class, regardless of the predicted class.

## Automated tests

Run the API tests from the repository root:

```bash
python -m pytest -q
```

## Docker

For image build, run, smoke-test, and GHCR pull commands, see [DOCKER.md](DOCKER.md).
