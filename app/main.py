import math
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException

from app.monitoring import PREDICTIONS, drift, instrument
from app.schemas import HealthResponse, PredictRequest, PredictResponse


MODEL_PATH = (
    Path(__file__).resolve().parents[1]
    / "models"
    / "production_model.joblib"
)

app = FastAPI(title="Breast Cancer Classification API")
instrument(app)


@lru_cache(maxsize=1)
def load_model():
    if not MODEL_PATH.is_file():
        raise FileNotFoundError("Production model artifact was not found.")

    model = joblib.load(MODEL_PATH)

    if not hasattr(model, "feature_names_in_"):
        raise ValueError("The model does not contain feature names.")

    return model


def get_model_or_503():
    try:
        return load_model()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="The model is unavailable.",
        ) from exc


@app.get("/health", response_model=HealthResponse)
def health():
    get_model_or_503()
    return {"status": "ok", "model_loaded": True}


@app.post("/predict", response_model=PredictResponse)
def predict(request: PredictRequest):
    model = get_model_or_503()
    feature_names = list(model.feature_names_in_)

    received_names = set(request.features)
    expected_names = set(feature_names)
    missing = sorted(expected_names - received_names)
    extra = sorted(received_names - expected_names)

    if missing or extra:
        raise HTTPException(
            status_code=422,
            detail={
                "missing_features": missing,
                "extra_features": extra,
            },
        )

    values = [request.features[name] for name in feature_names]

    if not all(math.isfinite(value) for value in values):
        raise HTTPException(
            status_code=422,
            detail="Feature values must be finite numbers.",
        )

    input_data = pd.DataFrame([values], columns=feature_names)

    class_id = int(model.predict(input_data)[0])
    labels = {0: "Malignant", 1: "Benign"}

    if class_id not in labels:
        raise HTTPException(
            status_code=500,
            detail="The model returned an unknown class.",
        )

    classes = list(model.classes_)
    try:
        malignant_index = classes.index(0)
    except ValueError as exc:
        raise HTTPException(
            status_code=500,
            detail="The model has no Malignant class.",
        ) from exc

    malignant_probability = float(
        model.predict_proba(input_data)[0][malignant_index]
    )

    drift.add(request.features)
    PREDICTIONS.labels(labels[class_id]).inc()

    return {
        "class_id": class_id,
        "label": labels[class_id],
        "probability_malignant": malignant_probability,
    }