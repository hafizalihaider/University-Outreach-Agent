
import unittest

from services.university_email_filter import (
    active_university_index,
    extract_addresses,
    gmail_queries_for_address,
    match_message_to_universities,
)


class UniversityEmailFilterTests(unittest.TestCase):

    def setUp(self):
        self.index = active_university_index([
            {
                "id": 1,
                "university_name": "MIT",
                "email": "admissions@mit.edu",
            },
            {
                "id": 2,
                "university_name": "Stanford",
                "email": "international@stanford.edu",
            },
        ])

    def test_incoming_requires_exact_saved_sender(self):
        matched = match_message_to_universities(
            {"from": "MIT Admissions <admissions@mit.edu>"},
            self.index,
            "incoming",
        )
        self.assertEqual([row["id"] for row in matched], [1])

    def test_other_address_on_same_domain_is_ignored(self):
        matched = match_message_to_universities(
            {"from": "help@mit.edu"},
            self.index,
            "incoming",
        )
        self.assertEqual(matched, [])

    def test_unrelated_incoming_sender_is_ignored(self):
        matched = match_message_to_universities(
            {
                "from": "newsletter@example.com",
                "to": "admissions@mit.edu",
            },
            self.index,
            "incoming",
        )
        self.assertEqual(matched, [])

    def test_outgoing_matches_to_cc_or_bcc_exactly(self):
        matched = match_message_to_universities(
            {
                "to": "someone@gmail.com",
                "cc": "international@stanford.edu",
                "bcc": "other@mit.edu",
            },
            self.index,
            "sent",
        )
        self.assertEqual([row["id"] for row in matched], [2])

    def test_outgoing_sender_does_not_create_a_match(self):
        matched = match_message_to_universities(
            {
                "from": "admissions@mit.edu",
                "to": "someone@gmail.com",
            },
            self.index,
            "sent",
        )
        self.assertEqual(matched, [])

    def test_outgoing_requires_a_saved_recipient(self):
        matched = match_message_to_universities(
            {
                "to": "person@example.com",
                "cc": "other@mit.edu",
                "bcc": "",
            },
            self.index,
            "sent",
        )
        self.assertEqual(matched, [])

    def test_draft_recipient_matches_exact_saved_address(self):
        matched = match_message_to_universities(
            {"to": "admissions@mit.edu"},
            self.index,
            "draft",
        )
        self.assertEqual([row["id"] for row in matched], [1])

    def test_draft_with_other_address_on_same_domain_is_ignored(self):
        matched = match_message_to_universities(
            {"to": "help@mit.edu"},
            self.index,
            "draft",
        )
        self.assertEqual(matched, [])

    def test_unrelated_gmail_message_is_ignored(self):
        matched = match_message_to_universities(
            {
                "from": "newsletter@example.com",
                "to": "user@gmail.com",
            },
            self.index,
            "incoming",
        )
        self.assertEqual(matched, [])

    def test_matching_is_case_insensitive(self):
        matched = match_message_to_universities(
            {"from": "ADMISSIONS@MIT.EDU"},
            self.index,
            "incoming",
        )
        self.assertEqual([row["id"] for row in matched], [1])

    def test_header_parser_handles_multiple_recipients(self):
        self.assertEqual(
            extract_addresses(
                "One <one@example.com>, Two <two@example.com>"
            ),
            {"one@example.com", "two@example.com"},
        )

    def test_header_parser_handles_separate_header_values(self):
        self.assertEqual(
            extract_addresses(
                "One <one@example.com>",
                "Two <two@example.com>",
            ),
            {"one@example.com", "two@example.com"},
        )

    def test_invalid_direction_is_rejected(self):
        with self.assertRaises(ValueError):
            match_message_to_universities(
                {"from": "admissions@mit.edu"},
                self.index,
                "all",
            )

    def test_query_is_address_specific(self):
        queries = gmail_queries_for_address("admissions@mit.edu")

        self.assertEqual(
            queries["incoming"],
            "from:admissions@mit.edu",
        )
        self.assertIn("to:admissions@mit.edu", queries["sent"])
        self.assertIn("cc:admissions@mit.edu", queries["sent"])
        self.assertIn("bcc:admissions@mit.edu", queries["sent"])
        self.assertIn("to:admissions@mit.edu", queries["draft"])

    def test_invalid_query_address_is_rejected(self):
        with self.assertRaises(ValueError):
            gmail_queries_for_address("not-an-email")


if __name__ == "__main__":
    unittest.main()
