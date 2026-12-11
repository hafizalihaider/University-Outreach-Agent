
"""
Application-wide activity logging.

Uses a separate application_events table in the existing SQLite database.
Existing university activity_history records remain untouched.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


class ActivityLogger:
    def __init__(self, database):
        self.database = database
        self.database_path = Path(database.database_path)
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(
            self.database_path,
            timeout=30,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    def _initialize(self):
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS application_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    action TEXT NOT NULL,
                    description TEXT,
                    metadata TEXT,
                    event_timestamp TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_application_events_timestamp
                ON application_events(event_timestamp)
            """)

    @staticmethod
    def _timestamp():
        return datetime.now().astimezone().isoformat(timespec="seconds")

    def record(
        self,
        action: str,
        description: str = "",
        metadata: dict[str, Any] | None = None,
        university_id: int | None = None,
    ) -> bool:
        """
        Record an application-level event.

        university_id is accepted for compatibility with callers.
        University-specific activity remains in the existing
        activity_history table.
        """

        if not isinstance(action, str) or not action.strip():
            raise ValueError("Activity action cannot be empty.")

        if metadata is not None and not isinstance(metadata, dict):
            raise TypeError("Activity metadata must be a dictionary.")

        event_metadata = dict(metadata or {})

        if university_id is not None:
            event_metadata["university_id"] = int(university_id)

        with self._connect() as connection:
            connection.execute("""
                INSERT INTO application_events (
                    action,
                    description,
                    metadata,
                    event_timestamp
                )
                VALUES (?, ?, ?, ?)
            """, (
                action.strip(),
                str(description or "").strip(),
                json.dumps(event_metadata, ensure_ascii=False),
                self._timestamp(),
            ))

        return True

    def get_application_events(self, limit: int = 1000):
        limit = max(1, min(int(limit), 10000))

        with self._connect() as connection:
            rows = connection.execute("""
                SELECT *
                FROM application_events
                ORDER BY event_timestamp DESC, id DESC
                LIMIT ?
            """, (limit,)).fetchall()

        events = []

        for row in rows:
            event = dict(row)

            try:
                event["metadata"] = json.loads(
                    event.get("metadata") or "{}"
                )
            except (TypeError, json.JSONDecodeError):
                event["metadata"] = {}

            event["event_type"] = event["action"]
            event["event_timestamp"] = event["event_timestamp"]
            event["university_name"] = "Application"

            events.append(event)

        return events

    def get_all_history(self, limit: int = 2000):
        """
        Combine existing university activity with application events.
        Neither source is modified or deleted.
        """

        university_events = self.database.get_activity_history()
        application_events = self.get_application_events(limit)

        combined = []

        for event in university_events:
            combined.append({
                **event,
                "action": event.get("event_type", "Activity"),
                "description": event.get("description", ""),
                "event_timestamp": event.get("event_timestamp", ""),
                "university_name": (
                    event.get("university_name") or "University"
                ),
            })

        combined.extend(application_events)

        combined.sort(
            key=lambda item: (
                item.get("event_timestamp") or "",
                item.get("id") or 0,
            ),
            reverse=True,
        )

        return combined[:limit]

    # Convenience methods

    def gmail_connected(self, email: str):
        return self.record(
            "Gmail Connected",
            f"Gmail account connected: {email}",
        )

    def gmail_disconnected(self):
        return self.record(
            "Gmail Disconnected",
            "Gmail account disconnected.",
        )

    def draft_created(self, subject: str, gmail_draft_id=None):
        return self.record(
            "Gmail Draft Created",
            f"Gmail draft created: {subject}",
            {"gmail_draft_id": gmail_draft_id},
        )

    def draft_opened(self, subject: str, gmail_draft_id=None):
        return self.record(
            "Gmail Draft Opened",
            f"Gmail draft opened: {subject}",
            {"gmail_draft_id": gmail_draft_id},
        )

    def draft_deleted(self, subject: str, gmail_draft_id=None):
        return self.record(
            "Gmail Draft Deleted",
            f"Gmail draft deleted: {subject}",
            {"gmail_draft_id": gmail_draft_id},
        )

    def ai_generation_succeeded(self, count: int):
        return self.record(
            "AI Generation Completed",
            f"Successfully generated {count} email draft(s).",
            {"draft_count": count},
        )

    def ai_generation_failed(self, error: str):
        return self.record(
            "AI Generation Failed",
            f"Email generation failed: {error}",
        )

    def application_error(self, description: str):
        return self.record(
            "Application Error",
            description,
        )
