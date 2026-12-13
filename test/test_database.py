
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database import Database, STATUSES, DRAFT_REVIEW_STATUSES


class TestDatabase(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_outreach.db"
        self.db = Database(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def add_sample_university(self):
        return self.db.add_university(
            "Massachusetts Institute of Technology",
            "United States",
            "exchange@mit.edu"
        )

    def test_add_university(self):
        university_id = self.add_sample_university()
        university = self.db.get_university(university_id)

        self.assertIsNotNone(university)
        self.assertEqual(
            university["university_name"],
            "Massachusetts Institute of Technology"
        )
        self.assertEqual(university["current_status"], "Not Contacted")
        self.assertTrue(university["added_at"])

    def test_duplicate_email_rejected(self):
        self.add_sample_university()

        with self.assertRaises(Exception):
            self.db.add_university(
                "Another University",
                "United Kingdom",
                "exchange@mit.edu"
            )

    def test_status_change_preserves_history(self):
        university_id = self.add_sample_university()

        transitions_to_test = [
            "Draft Created",
            "Sent",
            "Awaiting Reply",
            "Replied",
            "Accepted"
        ]

        for status in transitions_to_test:
            self.db.update_status(university_id, status)

        university = self.db.get_university(university_id)
        history = self.db.get_activity_history(university_id)

        self.assertEqual(university["current_status"], "Accepted")

        status_events = [
            event for event in history
            if event["event_type"] == "Status Changed"
        ]

        self.assertEqual(len(status_events), 5)

        transitions = {
            (event["previous_status"], event["new_status"])
            for event in status_events
        }

        self.assertEqual(
            transitions,
            {
                ("Not Contacted", "Draft Created"),
                ("Draft Created", "Sent"),
                ("Sent", "Awaiting Reply"),
                ("Awaiting Reply", "Replied"),
                ("Replied", "Accepted")
            }
        )

    def test_invalid_status_rejected(self):
        university_id = self.add_sample_university()

        with self.assertRaises(ValueError):
            self.db.update_status(university_id, "Maybe Accepted")

    def test_approved_is_not_a_university_status(self):
        self.assertNotIn("Approved", STATUSES)

    def test_approved_remains_a_draft_review_status(self):
        self.assertIn("Approved", DRAFT_REVIEW_STATUSES)

    def test_unchanged_status_does_not_create_event(self):
        university_id = self.add_sample_university()

        result = self.db.update_status(
            university_id,
            "Not Contacted"
        )

        self.assertFalse(result)

        history = self.db.get_activity_history(university_id)
        self.assertEqual(len(history), 1)

    def test_dashboard_counts(self):
        first = self.add_sample_university()

        second = self.db.add_university(
            "Stanford University",
            "United States",
            "exchange@stanford.edu"
        )

        self.db.update_status(first, "Accepted")
        self.db.update_status(second, "Declined")

        stats = self.db.get_dashboard_statistics()

        self.assertEqual(stats["total_universities"], 2)
        self.assertEqual(stats["accepted"], 1)
        self.assertEqual(stats["declined"], 1)

    def test_all_statuses_are_defined(self):
        stats = self.db.get_dashboard_statistics()

        self.assertEqual(
            set(stats["status_counts"].keys()),
            set(STATUSES)
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
