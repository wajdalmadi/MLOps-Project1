"""Check service readiness, routing, API parity and persisted MLflow spans."""
import argparse
import json
import os
import time

import httpx
from sklearn.datasets import load_breast_cancer

from .agent import chat_config, run


def preflight(client, base, api_only):
    health = client.get(f"{base}/health", timeout=10)
    health.raise_for_status()
    data = health.json()
    if data.get("status") != "ok" or data.get("model_loaded") is not True:
        raise SystemExit("Part 1 model is not ready")
    if api_only:
        return
    url, model = chat_config()
    if not url or not model:
        raise SystemExit("Set LLM_BASE_URL or LLM_CHAT_URL and check LLM_MODEL")
    if url.endswith("/chat/completions"):
        response = client.get(url.removesuffix("/chat/completions") + "/models", timeout=10)
        response.raise_for_status()
        if model not in {item["id"] for item in response.json()["data"]}:
            raise SystemExit(f"Model {model} not listed. Check the serving endpoint.")


def verify_trace(result, route):
    import mlflow

    for _ in range(20):
        trace = mlflow.get_trace(result["trace_id"], flush=True)
        if trace:
            break
        time.sleep(0.5)
    if not trace:
        raise SystemExit("Trace unavailable. Check the tracking URI.")
    spans = {span.name: span for span in trace.data.spans}
    expected = {"agent", "retrieve", "llm"}
    if route == "predict":
        expected.add("predict")
    if not expected <= spans.keys() or ("predict" in spans) != (route == "predict"):
        raise SystemExit("Unexpected tool routing in trace")
    root = spans["agent"].attributes
    if root.get("route") != route or root.get("status_code") != "ok":
        raise SystemExit("Unexpected route or status")
    if route == "predict" and spans["predict"].outputs != result["prediction"]:
        raise SystemExit("Stored tool output differs from API result")
    attrs = spans["llm"].attributes
    if attrs.get("llm_status") != "ok":
        raise SystemExit("Missing successful LLM span")
    print("Verified trace", result["trace_id"], sorted(spans))
    print("Usage:", attrs.get("mlflow.chat.tokenUsage", "not reported"))


def evaluate(client, api_only=False):
    base = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    preflight(client, base, api_only)
    features = load_breast_cancer(as_frame=True).data.iloc[0].to_dict()
    cases = [("reference", "ما هي المدخلات؟", None), ("predict", "Classify", features)]
    for route, question, values in cases:
        result = run(question, values, tracing=not api_only, client=client)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if result["status"] != "ok":
            raise SystemExit(f"{route} failed: {result['status']}")
        if not api_only and result["llm_status"] != "ok":
            raise SystemExit("Live LLM selection required. Check model and endpoint.")
        if route == "reference":
            if "prediction" in result or result["source"] != "features":
                raise SystemExit("Unexpected reference answer")
        else:
            direct = client.post(f"{base}/predict", json={"features": features}, timeout=8)
            direct.raise_for_status()
            if result.get("prediction") != direct.json():
                raise SystemExit("Agent output differs from direct prediction")
        if not api_only:
            verify_trace(result, route)
    print("Passed 2/2 cases:", "API only" if api_only else "live with traces")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-only", action="store_true")
    args = parser.parse_args()
    if args.api_only:
        for key in ("LLM_BASE_URL", "LLM_CHAT_URL"):
            os.environ.pop(key, None)
    try:
        with httpx.Client(trust_env=False) as client:
            evaluate(client, args.api_only)
    except httpx.HTTPError as error:
        raise SystemExit(f"Check service at {error.request.url}: {error}") from None


if __name__ == "__main__":
    main()
