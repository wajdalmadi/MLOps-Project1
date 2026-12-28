"""The classifier is the only source of predictions."""
import os
from typing import Annotated

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.schemas import PredictResponse

MEASURES = (
    "radius", "texture", "perimeter", "area", "smoothness", "compactness",
    "concavity", "concave points", "symmetry", "fractal dimension",
)
FEATURES = frozenset(
    name for m in MEASURES for name in (f"mean {m}", f"{m} error", f"worst {m}")
)
Number = Annotated[float, Field(strict=True, allow_inf_nan=False)]


class PredictionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    features: dict[str, Number]

    @field_validator("features")
    @classmethod
    def check_names(cls, values):
        if values.keys() != FEATURES:
            raise ValueError("Expected the exact 30 Part 1 names")
        return values


class BackendError(Exception):
    pass


def predict(client: httpx.Client, request: PredictionInput) -> PredictResponse:
    base = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    try:
        response = client.post(f"{base}/predict", json=request.model_dump(), timeout=8)
        response.raise_for_status()
        result = PredictResponse.model_validate(response.json(), strict=True)
        if {0: "Malignant", 1: "Benign"}.get(result.class_id) != result.label:
            raise ValueError("Inconsistent classification")
        return result
    except (httpx.HTTPError, ValueError, ValidationError, httpx.InvalidURL):
        raise BackendError("No verified API result") from None
