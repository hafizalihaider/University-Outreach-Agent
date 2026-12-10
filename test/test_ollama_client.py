import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import unittest
from unittest.mock import patch

from services.ollama_client import OllamaClient, OllamaError


class OllamaClientTests(unittest.TestCase):
    def test_load_model_performs_real_chat_and_verifies_loaded_state(self):
        client = OllamaClient(model="qwen3.5:0.8b")
        with patch.object(client, "_request") as request:
            request.side_effect = [
                {"models": [{"name": "qwen3.5:0.8b"}]},  # availability/tags
                {"models": [{"name": "qwen3.5:0.8b"}]},  # discovery/tags
                {"capabilities": ["completion", "chat"]},  # show
                {"models": []},  # initially not loaded
                {"message": {"role": "assistant", "content": "READY"}},  # readiness chat
                {"models": [{"name": "qwen3.5:0.8b"}]},  # verify loaded
            ]
            result = client.load_model()

        self.assertEqual(result["model"], "qwen3.5:0.8b")
        self.assertTrue(result["loaded"])
        self.assertFalse(result["already_loaded"])
        chat_call = request.call_args_list[4]
        self.assertEqual(chat_call.args[0], "/api/chat")
        self.assertEqual(chat_call.args[1]["options"]["num_predict"], 1)
        self.assertEqual(chat_call.args[1]["keep_alive"], "10m")

    def test_already_loaded_model_skips_readiness_chat(self):
        client = OllamaClient(model="qwen3.5:0.8b")
        with patch.object(client, "_request") as request:
            request.side_effect = [
                {"models": [{"name": "qwen3.5:0.8b"}]},
                {"models": [{"name": "qwen3.5:0.8b"}]},
                {"capabilities": ["completion", "chat"]},
                {"models": [{"name": "qwen3.5:0.8b"}]},
            ]
            result = client.load_model()
        self.assertTrue(result["already_loaded"])
        self.assertEqual(request.call_count, 4)

    def test_load_model_rejects_embedding_only_model(self):
        client = OllamaClient(model="nomic-embed-text:latest")
        with patch.object(client, "_request") as request:
            request.side_effect = [
                {"models": [{"name": "nomic-embed-text:latest"}]},
                {"models": [{"name": "nomic-embed-text:latest"}]},
            ]
            with self.assertRaises(OllamaError):
                client.load_model()

    def test_load_model_rejects_invalid_readiness_response(self):
        client = OllamaClient(model="qwen3.5:0.8b")
        with patch.object(client, "_request") as request:
            request.side_effect = [
                {"models": [{"name": "qwen3.5:0.8b"}]},
                {"models": [{"name": "qwen3.5:0.8b"}]},
                {"capabilities": ["completion", "chat"]},
                {"models": []},
                {"unexpected": True},
            ]
            with self.assertRaises(OllamaError):
                client.load_model()

    def test_parse_email_rejects_empty_body(self):
        with self.assertRaises(OllamaError):
            OllamaClient._parse_email('{"subject":"Hello","body":"  "}')

    def test_parse_email_rejects_malformed_json(self):
        with self.assertRaises(OllamaError):
            OllamaClient._parse_email("not json")

    def test_email_chat_disables_thinking_and_does_not_force_json_mode(self):
        client = OllamaClient(model="qwen3.5:0.8b")
        response = {
            "message": {
                "role": "assistant",
                "content": '{"subject":"Exchange inquiry","body":"Dear Exchange Office, I am writing to ask about exchange opportunities. Regards, [Your Name]"}',
                "thinking": "",
            }
        }
        with patch.object(client, "_request", return_value=response) as request:
            result = client.write_email("Ask about semester exchange opportunities.")

        payload = request.call_args.args[1]
        self.assertIs(payload["think"], False)
        self.assertNotIn("format", payload)
        self.assertEqual(result["subject"], "Exchange inquiry")

    def test_parse_email_accepts_labeled_plain_text(self):
        content = """**Subject:** Semester Exchange Inquiry

**Body:**
Dear Exchange Coordinator,

I am writing to ask about semester exchange opportunities.

Best regards,
[Your Name]
"""
        result = OllamaClient._parse_email(content)
        self.assertEqual(result["subject"], "Semester Exchange Inquiry")
        self.assertIn("Dear Exchange Coordinator", result["body"])

    def test_email_chat_reports_thinking_only_response_without_using_it(self):
        client = OllamaClient(model="qwen3.5:0.8b")
        response = {"message": {"role": "assistant", "content": "", "thinking": "internal trace"}}
        with patch.object(client, "_request", return_value=response):
            with self.assertRaisesRegex(OllamaError, "no final answer text"):
                client.write_email("Write an email.")


if __name__ == "__main__":
    unittest.main()
