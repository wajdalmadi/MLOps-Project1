"""Offline checks for the serving contract. No models or servers required."""
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import MagicMock, patch

import httpx
from sklearn.datasets import load_breast_cancer

from llm.agent import chat_config, run
from llm.demo import evaluate, verify_trace


class ServingTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {
            "LLM_BASE_URL": "http://ollama:11434/v1/",
            "API_BASE_URL": "http://classifier:8000/",
        }, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.row = load_breast_cancer(as_frame=True).data.iloc[0].to_dict()
        self.expected = {
            "label": "Benign", "class_id": 1, "probability_malignant": 0.09
        }
        self.calls = []
        self.client = httpx.Client(transport=httpx.MockTransport(self.respond))
        self.addCleanup(self.client.close)

    def respond(self, request):
        self.calls.append(request.url.path)
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok", "model_loaded": True})
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "qwen2.5:1.5b"}]})
        body = json.loads(request.content)
        if request.url.path == "/predict":
            self.assertEqual(str(request.url), "http://classifier:8000/predict")
            self.assertEqual(body, {"features": self.row})
            return httpx.Response(200, json=self.expected)
        self.assertEqual(str(request.url), "http://ollama:11434/v1/chat/completions")
        self.assertEqual(body["model"], "qwen2.5:1.5b")
        self.assertFalse(body["stream"])
        query = json.loads(body["messages"][-1]["content"])
        self.assertEqual(set(query), {"query", "documents"})
        self.assertNotIn("mean radius", str(body))
        key = next(iter(query["documents"]))
        return httpx.Response(200, json={"choices": [{"message": {"content": key}}]})

    def test_predict_forwards_exact_values_and_returns_backend_result(self):
        result = run("صنف", self.row, tracing=False, client=self.client)
        self.assertEqual(self.calls, ["/predict", "/v1/chat/completions"])
        self.assertEqual(result["prediction"], self.expected)
        self.assertEqual(result["llm_status"], "ok")

    def test_reference_only(self):
        result = run("What features do I need to predict?", self.row,
                     tracing=False, client=self.client)
        self.assertEqual(self.calls, ["/v1/chat/completions"])
        self.assertNotIn("prediction", result)

    def test_legacy_url(self):
        os.environ.update(LLM_CHAT_URL="http://custom/chat", LLM_MODEL="test")
        self.assertEqual(chat_config(), ("http://custom/chat", "test"))

    def test_wrong_model_stops_before_inference(self):
        os.environ["LLM_MODEL"] = "missing"
        with self.assertRaisesRegex(SystemExit, "not listed"):
            evaluate(self.client)
        self.assertEqual(self.calls, ["/health", "/v1/models"])

    def test_demo_with_simulated_trace_store(self):
        tracker = MagicMock()
        spans = []

        def start_span(name, span_type):
            if name == "agent":
                spans.clear()
            span = MagicMock(name=name)
            span.name = name
            span.attributes = {}
            span.set_attribute.side_effect = span.attributes.__setitem__
            span.set_outputs.side_effect = lambda data: setattr(span, "outputs", data)
            span.trace_id = "example"
            span.__enter__.return_value = span
            spans.append(span)
            return span

        tracker.start_span.side_effect = start_span
        tracker.get_trace.return_value.data.spans = spans
        with patch.dict(sys.modules, mlflow=tracker), redirect_stdout(io.StringIO()):
            evaluate(self.client)
            self.assertEqual(tracker.get_trace.call_count, 2)
            self.assertTrue(all(call.kwargs == {"flush": True}
                                for call in tracker.get_trace.call_args_list))
            self.assertEqual(self.calls, [
                "/health", "/v1/models", "/v1/chat/completions",
                "/predict", "/v1/chat/completions", "/predict",
            ])
            with self.assertRaisesRegex(SystemExit, "Stored tool output"):
                verify_trace({"trace_id": "example", "prediction": {}}, "predict")
