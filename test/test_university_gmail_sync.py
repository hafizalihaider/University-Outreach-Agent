import base64
import unittest
from unittest.mock import MagicMock

from services.university_gmail_sync import (
    UniversityGmailSyncError,
    retrieve_university_messages,
)


def encoded(value):
    return base64.urlsafe_b64encode(value.encode()).decode().rstrip("=")


def gmail_message(message_id, headers, body="Example message", labels=None):
    return {
        "id": message_id,
        "threadId": "thread-" + message_id,
        "internalDate": "1790000000000",
        "snippet": body[:80],
        "labelIds": labels or [],
        "payload": {
            "mimeType": "text/plain",
            "headers": [
                {"name": key, "value": value}
                for key, value in headers.items()
            ],
            "body": {"data": encoded(body)},
        },
    }


class UniversityGmailSyncTests(unittest.TestCase):

    def setUp(self):
        self.rows = [
            {
                "id": 1,
                "university_name": "MIT",
                "email": "admissions@mit.edu",
                "archived_at": None,
            },
            {
                "id": 2,
                "university_name": "Stanford",
                "email": "international@stanford.edu",
                "archived_at": None,
            },
        ]

    def build_service(self, message_results=None, draft_results=None):
        service = MagicMock()
        users = service.users.return_value
        messages = users.messages.return_value
        drafts = users.drafts.return_value

        message_results = message_results or {}
        draft_results = draft_results or {}

        def messages_list(**kwargs):
            query = kwargs["q"]
            response = message_results.get(query, {"messages": []})
            return MagicMock(execute=MagicMock(return_value=response))

        def messages_get(**kwargs):
            message_id = kwargs["id"]
            return MagicMock(
                execute=MagicMock(return_value=message_results["full:" + message_id])
            )

        def drafts_list(**kwargs):
            query = kwargs["q"]
            response = draft_results.get(query, {"drafts": []})
            return MagicMock(execute=MagicMock(return_value=response))

        def drafts_get(**kwargs):
            draft_id = kwargs["id"]
            return MagicMock(
                execute=MagicMock(return_value=draft_results["full:" + draft_id])
            )

        messages.list.side_effect = messages_list
        messages.get.side_effect = messages_get
        drafts.list.side_effect = drafts_list
        drafts.get.side_effect = drafts_get
        return service

    def test_empty_directory_does_not_call_gmail(self):
        service = self.build_service()
        result = retrieve_university_messages(service, [])
        self.assertEqual(result, [])
        service.users.assert_not_called()

    def test_archived_university_is_excluded(self):
        service = self.build_service()
        result = retrieve_university_messages(
            service,
            [dict(self.rows[0], archived_at="2026-01-01T00:00:00")],
        )
        self.assertEqual(result, [])
        service.users.assert_not_called()

    def test_incoming_candidate_is_verified_by_exact_from_header(self):
        query = "from:admissions@mit.edu -in:sent -in:drafts"
        message = gmail_message(
            "in-1",
            {"From": "Admissions <admissions@mit.edu>", "Subject": "Update"},
        )
        service = self.build_service({
            query: {"messages": [{"id": "in-1"}]},
            "full:in-1": message,
        })
        result = retrieve_university_messages(service, self.rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["direction"], "incoming")
        self.assertEqual(result[0]["matched_universities"][0]["id"], 1)

    def test_same_domain_different_sender_is_rejected_after_search(self):
        query = "from:admissions@mit.edu -in:sent -in:drafts"
        message = gmail_message(
            "in-2",
            {"From": "help@mit.edu", "Subject": "General support"},
        )
        service = self.build_service({
            query: {"messages": [{"id": "in-2"}]},
            "full:in-2": message,
        })
        result = retrieve_university_messages(service, self.rows)
        self.assertEqual(result, [])

    def test_unrelated_message_is_not_returned(self):
        query = "from:admissions@mit.edu -in:sent -in:drafts"
        message = gmail_message(
            "in-3",
            {"From": "newsletter@example.com", "To": "user@gmail.com"},
        )
        service = self.build_service({
            query: {"messages": [{"id": "in-3"}]},
            "full:in-3": message,
        })
        result = retrieve_university_messages(service, self.rows)
        self.assertEqual(result, [])

    def test_sent_message_requires_exact_saved_recipient(self):
        query = "in:sent {to:admissions@mit.edu cc:admissions@mit.edu bcc:admissions@mit.edu}"
        message = gmail_message(
            "sent-1",
            {"From": "user@gmail.com", "To": "admissions@mit.edu"},
            labels=["SENT"],
        )
        service = self.build_service({
            query: {"messages": [{"id": "sent-1"}]},
            "full:sent-1": message,
        })
        result = retrieve_university_messages(service, self.rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["direction"], "sent")

    def test_sent_message_with_other_domain_address_is_rejected(self):
        query = "in:sent {to:admissions@mit.edu cc:admissions@mit.edu bcc:admissions@mit.edu}"
        message = gmail_message(
            "sent-2",
            {"From": "user@gmail.com", "To": "help@mit.edu"},
            labels=["SENT"],
        )
        service = self.build_service({
            query: {"messages": [{"id": "sent-2"}]},
            "full:sent-2": message,
        })
        result = retrieve_university_messages(service, self.rows)
        self.assertEqual(result, [])

    def test_draft_requires_exact_saved_recipient(self):
        query = "in:drafts {to:admissions@mit.edu cc:admissions@mit.edu bcc:admissions@mit.edu}"
        draft = {
            "id": "draft-1",
            "message": gmail_message(
                "draft-msg-1",
                {"To": "admissions@mit.edu", "Subject": "Application inquiry"},
            ),
        }
        service = self.build_service(
            message_results={},
            draft_results={
                query: {"drafts": [{"id": "draft-1"}]},
                "full:draft-1": draft,
            },
        )
        result = retrieve_university_messages(service, self.rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["direction"], "draft")
        self.assertEqual(result[0]["gmail_draft_id"], "draft-1")

    def test_draft_for_other_address_on_same_domain_is_rejected(self):
        query = "in:drafts {to:admissions@mit.edu cc:admissions@mit.edu bcc:admissions@mit.edu}"
        draft = {
            "id": "draft-2",
            "message": gmail_message(
                "draft-msg-2",
                {"To": "help@mit.edu", "Subject": "Unrelated"},
            ),
        }
        service = self.build_service(
            message_results={},
            draft_results={
                query: {"drafts": [{"id": "draft-2"}]},
                "full:draft-2": draft,
            },
        )
        result = retrieve_university_messages(service, self.rows)
        self.assertEqual(result, [])

    def test_duplicate_candidate_ids_are_deduplicated(self):
        query = "from:admissions@mit.edu -in:sent -in:drafts"
        message = gmail_message(
            "same-id",
            {"From": "admissions@mit.edu"},
        )
        service = self.build_service({
            query: {"messages": [{"id": "same-id"}, {"id": "same-id"}]},
            "full:same-id": message,
        })
        result = retrieve_university_messages(service, self.rows)
        self.assertEqual(len(result), 1)

    def test_invalid_max_results_is_rejected(self):
        service = self.build_service()
        with self.assertRaises(ValueError):
            retrieve_university_messages(
                service,
                self.rows,
                max_results_per_query=0,
            )

    def test_gmail_api_error_is_reported(self):
        service = self.build_service()
        service.users.return_value.messages.return_value.list.side_effect = (
            RuntimeError("API unavailable")
        )
        with self.assertRaises(UniversityGmailSyncError):
            retrieve_university_messages(service, self.rows)


if __name__ == "__main__":
    unittest.main()
