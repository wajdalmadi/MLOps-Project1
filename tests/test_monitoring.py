import json

import httpx
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY
from sklearn.datasets import load_breast_cancer

from app.main import app
from app.monitoring import BASELINE_PATH, DriftMonitor, drift
from llm import metrics
from llm.agent import run
from llm.service import app as agent_app

client = TestClient(app)
data = load_breast_cancer(as_frame=True).data
row = data.iloc[0].to_dict()


def value(name, **labels):
    return REGISTRY.get_sample_value(name, labels) or 0


def test_request_counter_and_histogram():
    labels = {"method": "GET", "endpoint": "/health", "status": "200"}
    before = value("api_requests_total", **labels)
    count = value("api_request_duration_seconds_count", endpoint="/health")
    client.get("/health")
    assert value("api_requests_total", **labels) == before + 1
    assert value("api_request_duration_seconds_count", endpoint="/health") == count + 1


def test_unknown_paths_share_one_label():
    before = value(
        "api_requests_total", method="GET", endpoint="unmatched", status="404"
    )
    client.get("/random-1")
    client.get("/random-2")
    after = value(
        "api_requests_total", method="GET", endpoint="unmatched", status="404"
    )
    assert after == before + 2


def test_metrics_endpoint_is_not_counted():
    text = client.get("/metrics").text
    assert "api_requests_total" in text
    assert 'endpoint="/metrics"' not in text


def test_drift_is_absent_until_enough_rows():
    drift.reset()
    client.post("/predict", json={"features": row})
    assert value("model_drift_window_samples") == 1
    assert REGISTRY.get_sample_value("model_drift_psi_max") is None


def test_drift_is_low_for_dataset_and_high_for_shifted_rows():
    monitor = DriftMonitor(json.loads(BASELINE_PATH.read_text()))
    for item in data.sample(500, random_state=1).to_dict("records"):
        monitor.add(item)
    assert max(monitor.scores().values()) < 0.1
    monitor.reset()
    for item in (data.sample(500, random_state=1) * 1.5).to_dict("records"):
        monitor.add(item)
    assert max(monitor.scores().values()) > 0.25


def llm_client(usage):
    def respond(request):
        body = {"choices": [{"message": {"content": "labels"}}]}
        if usage:
            body["usage"] = usage
        return httpx.Response(200, json=body)

    return httpx.Client(transport=httpx.MockTransport(respond))


def test_tokens_come_only_from_the_provider(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm/v1")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    before = value("llm_input_tokens_total", model="test-model")
    missing = value("llm_usage_unavailable_total")
    question = "What do malignant and benign probability mean?"
    run(
        question,
        tracing=False,
        client=llm_client({"prompt_tokens": 7, "completion_tokens": 2}),
    )
    run(question, tracing=False, client=llm_client(None))
    assert value("llm_input_tokens_total", model="test-model") == before + 7
    assert value("llm_usage_unavailable_total") == missing + 1


def test_single_candidate_skips_llm_with_same_answer(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm/v1")
    calls = []

    def respond(request):
        calls.append(1)
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "features"}}]}
        )

    http = httpx.Client(transport=httpx.MockTransport(respond))
    question = "What features are needed?"
    baseline = run(question, tracing=False, client=http)
    monkeypatch.setenv("LLM_SKIP_SINGLE_CANDIDATE", "1")
    optimised = run(question, tracing=False, client=http)
    assert len(calls) == 1
    assert optimised["llm_status"] == "skipped"
    assert optimised["answer"] == baseline["answer"]


def test_guardrail_refusal_is_counted():
    before = value("agent_guardrail_blocks_total", reason="pii_detected")
    run("mail me at a@example.com", tracing=False)
    assert value("agent_guardrail_blocks_total", reason="pii_detected") == before + 1


def test_agent_service(monkeypatch):
    monkeypatch.setenv("AGENT_TRACING", "0")
    http = TestClient(agent_app)
    assert (
        http.post("/ask", json={"question": "diagnose me"}).json()["status"]
        == "refused"
    )
    assert "agent_requests_total" in http.get("/metrics").text
    assert metrics.REQUESTS.labels("refused", "refused")._value.get() >= 1
