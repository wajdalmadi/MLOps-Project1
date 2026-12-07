from typing import Literal

from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    features: dict[str, float]

    class Config:
        extra = "forbid"


class PredictResponse(BaseModel):
    class_id: int
    label: Literal["Malignant", "Benign"]
    probability_malignant: float = Field(ge=0.0, le=1.0)


class HealthResponse(BaseModel):
    status: Literal["ok"]
    model_loaded: bool