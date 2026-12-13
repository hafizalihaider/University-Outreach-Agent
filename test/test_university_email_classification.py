
import json
import unittest

from services.university_email_filter import (
    CLASSIFICATION_CATEGORIES,
    classify_incoming_message,
)


class FakeOllamaClient:
    def __init__(self, response):
        self.model = "test-model"
        self.response = response
        self.last_payload = None

    def _request(self, endpoint, payload):
        self.last_payload = payload
        return self.response


class UniversityEmailClassificationTests(unittest.TestCase):

    def test_waiting_list_classification_is_accepted(self):
        client = FakeOllamaClient({
            "message": {
                "content": json.dumps({
                    "category": "Waiting List",
                    "confidence": 0.95,
                    "rationale": "The university explicitly placed the applicant on its waiting list.",
                })
            }
        })

        result = classify_incoming_message(
            ollama_client=client,
            subject="Exchange application decision",
            body="You have been placed on our waiting list.",
        )

        self.assertEqual(result["category"], "Waiting List")
        self.assertEqual(result["confidence"], 0.95)
        self.assertIn("Waiting List", CLASSIFICATION_CATEGORIES)

    def test_acknowledgement_is_not_acceptance(self):
        client = FakeOllamaClient({
            "message": {
                "content": json.dumps({
                    "category": "Acknowledgement",
                    "confidence": 0.98,
                    "rationale": "The university confirms receipt of the inquiry.",
                })
            }
        })

        result = classify_incoming_message(
            ollama_client=client,
            subject="Inquiry received",
            body="We have received your email.",
        )

        self.assertEqual(result["category"], "Acknowledgement")
        self.assertNotEqual(result["category"], "Acceptance")

    def test_invalid_category_becomes_unclear(self):
        client = FakeOllamaClient({
            "message": {
                "content": json.dumps({
                    "category": "Maybe Accepted",
                    "confidence": 0.9,
                    "rationale": "Invalid category.",
                })
            }
        })

        result = classify_incoming_message(
            ollama_client=client,
            subject="Application update",
            body="Your application is being reviewed.",
        )

        self.assertEqual(result["category"], "Unclear")

    def test_malformed_json_becomes_unclear(self):
        client = FakeOllamaClient({
            "message": {
                "content": "This is not valid JSON"
            }
        })

        result = classify_incoming_message(
            ollama_client=client,
            subject="Application update",
            body="Your application is being reviewed.",
        )

        self.assertEqual(result["category"], "Unclear")
        self.assertEqual(result["confidence"], 0.0)

    def test_prompt_contains_waiting_list_rules(self):
        client = FakeOllamaClient({
            "message": {
                "content": json.dumps({
                    "category": "Waiting List",
                    "confidence": 0.9,
                    "rationale": "Explicit waiting list.",
                })
            }
        })

        classify_incoming_message(
            ollama_client=client,
            subject="Application decision",
            body="You are on our waiting list.",
        )

        prompt = client.last_payload["messages"][1]["content"]

        self.assertIn("Waiting List", prompt)
        self.assertIn("pending", prompt.lower())
        self.assertIn("Acknowledgement", prompt)


if __name__ == "__main__":
    unittest.main()
