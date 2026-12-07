import json

import pytest
from fastapi.testclient import TestClient
from sklearn.datasets import load_breast_cancer

from app.main import app


client = TestClient(app)
dataset = load_breast_cancer(as_frame=True)


def payload_for(index: int) -> dict[str, dict[str, float]]:
    row = dataset.data.iloc[index]
    return {"features": {name: float(value) for name, value in row.items()}}


def test_health_reports_loaded_model():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "model_loaded": True}


def test_predict_malignant_sample():
    malignant_index = int(dataset.target[dataset.target == 0].index[0])

    response = client.post("/predict", json=payload_for(malignant_index))

    assert response.status_code == 200
    assert response.json()["class_id"] == 0
    assert response.json()["label"] == "Malignant"


def test_predict_benign_sample():
    benign_index = int(dataset.target[dataset.target == 1].index[0])

    response = client.post("/predict", json=payload_for(benign_index))

    assert response.status_code == 200
    assert response.json()["class_id"] == 1
    assert response.json()["label"] == "Benign"


def test_prediction_response_has_expected_fields():
    response = client.post("/predict", json=payload_for(0))

    assert response.status_code == 200
    assert set(response.json()) == {
        "class_id",
        "label",
        "probability_malignant",
    }


def test_malignant_probability_is_between_zero_and_one():
    response = client.post("/predict", json=payload_for(0))

    assert response.status_code == 200
    probability = response.json()["probability_malignant"]
    assert 0.0 <= probability <= 1.0


def test_feature_order_does_not_change_prediction():
    payload = payload_for(0)
    payload["features"] = dict(reversed(list(payload["features"].items())))

    response = client.post("/predict", json=payload)

    assert response.status_code == 200
    assert response.json()["label"] == "Malignant"


def test_missing_feature_is_rejected():
    payload = payload_for(0)
    payload["features"].pop("mean radius")

    response = client.post("/predict", json=payload)

    assert response.status_code == 422
    assert "mean radius" in response.json()["detail"]["missing_features"]


def test_extra_feature_is_rejected():
    payload = payload_for(0)
    payload["features"]["unexpected_feature"] = 1.0

    response = client.post("/predict", json=payload)

    assert response.status_code == 422
    assert "unexpected_feature" in response.json()["detail"]["extra_features"]


@pytest.mark.parametrize("number", ["1e309", "-1e309"])
def test_non_finite_feature_value_is_rejected(number):
    payload = payload_for(0)
    radius = payload["features"]["mean radius"]
    body = json.dumps(payload).replace(
        f'"mean radius": {radius}',
        f'"mean radius": {number}',
    )

    response = client.post(
        "/predict",
        content=body,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422


def test_non_numeric_feature_value_is_rejected():
    payload = payload_for(0)
    payload["features"]["mean radius"] = "not-a-number"

    response = client.post("/predict", json=payload)

    assert response.status_code == 422


def test_unknown_top_level_field_is_rejected():
    payload = payload_for(0)
    payload["unexpected"] = True

    response = client.post("/predict", json=payload)

    assert response.status_code == 422


def test_features_must_be_an_object():
    response = client.post("/predict", json={"features": [1, 2, 3]})

    assert response.status_code == 422
