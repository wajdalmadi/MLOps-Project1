import json
import os
import unittest
from unittest.mock import Mock, patch

import httpx
from sklearn.datasets import load_breast_cancer

from llm.agent import choose, run
from llm.tools import FEATURES


class TestAgent(unittest.TestCase):
    def setUp(self):
        self.row = load_breast_cancer(as_frame=True).data.iloc[0].to_dict()
        self.client = Mock()
        patcher = patch.dict(os.environ, {"LLM_CHAT_URL": "", "LLM_MODEL": ""})
        patcher.start()
        self.addCleanup(patcher.stop)

    def ask(self, question, values=None, **kwargs):
        return run(
            question, values, tracing=False, client=self.client, **kwargs
        )

    def test_schema(self):
        self.assertEqual(FEATURES, self.row.keys())

    def test_bilingual(self):
        self.assertEqual(self.ask("What are the labels?")["source"], "labels")
        ar = self.ask("ما هي المدخلات؟")
        self.assertIn("رقمية", ar["answer"])
        self.assertEqual(self.ask("Where is the moon?")["status"], "no_match")
        self.ask("What features do I need to predict?", self.row)
        self.client.post.assert_not_called()

    def test_invalid_features(self):
        missing = self.row.copy()
        missing.pop("mean radius")
        cases = [None, missing, dict(self.row, extra=0)]
        for value in (True, "1", None, float("inf"), float("nan")):
            cases.append({**self.row, "mean radius": value})
        for case in cases:
            result = self.ask("صنف", case)
            self.assertEqual(result["status"], "invalid_features")
        self.client.post.assert_not_called()

    def test_blocked(self):
        result = self.ask("diagnose me", self.row)
        self.assertEqual(result["status"], "refused")
        refused = self.ask("classify", self.row, blocked=True)
        self.assertEqual(refused["status"], "refused")
        self.client.post.assert_not_called()

    def test_outage(self):
        self.client.post.side_effect = httpx.TimeoutException("timeout")
        result = self.ask("Classify", self.row)
        self.assertEqual(result["status"], "api_unavailable")
        self.assertNotIn("prediction", result)

    def test_bad_response(self):
        self.client.post.return_value.json.return_value = {"label": "Benign"}
        self.assertNotIn("prediction", self.ask("Predict", self.row))

    def test_service_error(self):
        self.client.post.return_value = httpx.Response(
            503, request=httpx.Request("POST", "http://local/predict")
        )
        self.assertNotIn("prediction", self.ask("Predict", self.row))

    @patch.dict(os.environ, LLM_CHAT_URL="http://local/chat", LLM_MODEL="test")
    def test_usage(self):
        span = Mock()
        response = self.client.post.return_value
        data = {"choices": [{"message": {"content": "labels"}}]}
        response.json.return_value = data
        choose(self.client, "labels", {"labels": "text"}, span)
        span.set_attribute.assert_called_once_with("model", "test")
        data["usage"] = {"prompt_tokens": 7, "completion_tokens": 2}
        choose(self.client, "labels", {"labels": "text"}, span)
        span.set_attribute.assert_called_with(
            "mlflow.chat.tokenUsage", {"input_tokens": 7, "output_tokens": 2}
        )

    @patch.dict(os.environ, LLM_CHAT_URL="http://local/chat", LLM_MODEL="test")
    def test_tool_and_llm_isolation(self):
        from app.main import app
        from fastapi.testclient import TestClient
        with TestClient(app) as api:
            def post(url, **kwargs):
                if url.endswith("/predict"):
                    return api.post("/predict", json=kwargs["json"])
                self.assertNotIn("mean radius", json.dumps(kwargs["json"]))
                response = Mock()
                response.json.return_value = {
                    "choices": [{"message": {"content": "invented"}}]
                }
                return response

            self.client.post.side_effect = post
            result = self.ask("Predict", self.row)
            expected = api.post("/predict", json={"features": self.row}).json()
            self.assertEqual(result["prediction"], expected)
            self.assertEqual(result["llm_status"], "invalid_selection")
            self.assertNotIn("invented", result["answer"])
