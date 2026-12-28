import json
import os
import unittest
from unittest.mock import Mock, patch

from llm.agent import choose


class StructuredSelectionTests(unittest.TestCase):
    def ask(self, content):
        client = Mock()
        client.post.return_value.json.return_value = {
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 7, "total_tokens": 19},
        }
        span = Mock()
        with patch.dict(
            os.environ,
            {
                "LLM_BASE_URL": "http://local/v1",
                "LLM_CHAT_URL": "",
                "LLM_MODEL": "test",
            },
        ):
            result = choose(
                client, "What inputs?", {"features": "text", "labels": "other"}, span
            )
        return result, client, span

    def test_valid_structured_selection_and_usage(self):
        result, client, span = self.ask(json.dumps({"document_id": "features"}))
        self.assertEqual(result, ("features", "ok"))
        schema = client.post.call_args.kwargs["json"]["response_format"]["json_schema"][
            "schema"
        ]
        self.assertEqual(
            schema["properties"]["document_id"]["enum"], ["features", "labels"]
        )
        self.assertFalse(schema["additionalProperties"])
        span.set_attribute.assert_any_call(
            "mlflow.chat.tokenUsage",
            {"input_tokens": 12, "output_tokens": 7, "total_tokens": 19},
        )

    def test_unknown_document_is_rejected(self):
        self.assertEqual(
            self.ask('{"document_id":"invented"}')[0][1], "invalid_selection"
        )

    def test_extra_fields_are_rejected(self):
        self.assertEqual(
            self.ask('{"document_id":"features","extra":true}')[0][1],
            "invalid_selection",
        )

    def test_malformed_json_is_rejected(self):
        self.assertEqual(
            self.ask("Here is the answer: features")[0][1], "invalid_selection"
        )


if __name__ == "__main__":
    unittest.main()
