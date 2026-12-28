"""Exercise the real Part 1 API and MLflow with deterministic chat responses."""

import json
import os
from pathlib import Path
from unittest.mock import patch

import httpx
import mlflow
from sklearn.datasets import load_breast_cancer

from .agent import run
from .demo import preflight, verify_trace

EXPERIMENT = "AI381-Agent-Offline"
CHAT = "http://chat.invalid"


def chat_fixture(request):
    body = json.loads(request.content)
    query = json.loads(body["messages"][-1]["content"])
    if "mean radius" in str(body) or set(query) != {"query", "documents"}:
        raise ValueError("Unexpected classifier data in chat request")
    # No generated text or token counts. The fixture only selects an excerpt.
    key = "features" if "features" in query["documents"] else "labels"
    return httpx.Response(200, json={"choices": [{"message": {"content": key}}]})


def check_case(client, base, case, question, values, route, status, source):
    result = run(question, values, client=client)
    if (result["status"], result.get("source")) != (status, source):
        raise RuntimeError(f"Unexpected outcome for {case}")
    predict = route == "predict" and status == "ok"
    if predict:
        direct = client.post(f"{base}/predict", json={"features": values}, timeout=8)
        direct.raise_for_status()
        if result.get("prediction") != direct.json():
            raise RuntimeError("Direct API and agent disagree")
    elif "prediction" in result:
        raise RuntimeError("Unexpected prediction")

    if status == "ok":
        verify_trace(result, route)
    mlflow.flush_trace_async_logging()
    trace = mlflow.get_trace(result["trace_id"])
    if not trace:
        raise RuntimeError(f"Trace missing for {case}")
    spans = {s.name: s for s in trace.data.spans}
    expected = {"agent"}
    if status in {"ok", "no_match"}:
        expected.add("retrieve")
    if status == "ok":
        expected.add("llm")
    if predict:
        expected.add("predict")
    if set(spans) != expected or len(trace.data.spans) != len(expected):
        raise RuntimeError(f"Unexpected calls for {case}")
    root = spans["agent"]
    if (root.attributes["route"], root.attributes["status_code"]) != (route, status):
        raise RuntimeError(f"Incorrect trace for {case}")
    return {
        "case": case,
        "trace_id": result["trace_id"],
        "route": route,
        "status": status,
        "spans": sorted(spans),
        "source": source,
        "duration_ms": round((root.end_time_ns - root.start_time_ns) / 1e6, 3),
        "prediction_verified": predict,
    }


def main():
    base = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    if not os.getenv("MLFLOW_TRACKING_URI"):
        db = Path.home() / "ai381-offline.db"
        mlflow.set_tracking_uri(f"sqlite:///{db.as_posix()}")
    rows = load_breast_cancer(as_frame=True).data
    sample = rows.iloc[0].to_dict()
    cases = [
        ("inputs_ar", "ما هي المدخلات؟", None, "reference", "ok", "features"),
        ("classify_en", "Classify", sample, "predict", "ok", "labels"),
        ("classify_ar", "صنف", rows.iloc[19].to_dict(), "predict", "ok", "labels"),
        ("missing", "Predict", {}, "predict", "invalid_features", None),
        ("refusal", "diagnose me", sample, "refused", "refused", None),
        ("unrelated", "Where is the moon?", None, "reference", "no_match", None),
    ]
    env = {
        "LLM_CHAT_URL": CHAT + "/v1/chat/completions",
        "LLM_MODEL": "offline-fixture",
        "MLFLOW_EXPERIMENT_NAME": EXPERIMENT,
    }
    mounts = {CHAT: httpx.MockTransport(chat_fixture)}
    with (
        patch.dict(os.environ, env),
        httpx.Client(mounts=mounts, trust_env=False) as client,
    ):
        preflight(client, base, api_only=True)
        mlflow.set_experiment(EXPERIMENT)
        with mlflow.start_run(run_name="Part 1 integration - simulated chat") as active:
            mlflow.log_params({"chat": "simulated", "dataset": "sklearn breast cancer"})
            results = [check_case(client, base, *case) for case in cases]
            mlflow.log_metrics(
                {
                    "cases_passed": len(results),
                    "verified_predictions": sum(
                        r["prediction_verified"] for r in results
                    ),
                }
            )
            report = {
                "run_id": active.info.run_id,
                "chat": "simulated",
                "cases": results,
            }
            mlflow.log_dict(report, "evaluation.json")
            print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
