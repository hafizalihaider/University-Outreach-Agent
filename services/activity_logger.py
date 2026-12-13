
"""
Application-wide persistent activity logging.

The application_events table is an independent audit log. Its records do not
depend on university, template, campaign, or draft rows remaining in the
database. Historical events therefore survive permanent deletion.

Legacy university activity_history records are still read for compatibility.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any


CATEGORY_MAP = {
    "university": "Universities",
    "universities": "Universities",
    "email template": "Email Templates",
    "email templates": "Email Templates",
    "template": "Email Templates",
    "bulk email": "Bulk Email",
    "campaign": "Bulk Email",
    "gmail draft": "Drafts Emails",
    "Drafts Emails": "Drafts Emails",
    "draft": "Drafts Emails",
    "email": "Email",
    "gmail": "Gmail Connection",
    "gmail connection": "Gmail Connection",
    "application": "Application",
}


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
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def _timestamp():
        return datetime.now().astimezone().isoformat(timespec="seconds")

    @staticmethod
    def _category(action: str, category: str | None = None) -> str:
        if category:
            return category

        normalized = (action or "").strip().lower()

        if "university" in normalized:
            return "Universities"
        if "template" in normalized:
            return "Email Templates"
        if "campaign" in normalized or "bulk email" in normalized:
            return "Bulk Email"
        if "gmail draft" in normalized or "draft" in normalized:
            return "Drafts Emails"
        if "email sent" in normalized or "reply" in normalized:
            return "Email"
        if "gmail" in normalized:
            return "Gmail Connection"
        if any(word in normalized for word in ("import", "export")):
            return "Application"

        return "Application"

    def _initialize(self):
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS application_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    action TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    metadata TEXT NOT NULL DEFAULT '{}',
                    event_timestamp TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'Application',
                    entity_name TEXT NOT NULL DEFAULT '',
                    university_id INTEGER,
                    related_entity TEXT NOT NULL DEFAULT '',
                    related_record_id TEXT
                )
            """)

            # Upgrade databases created by earlier versions of this logger.
            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(application_events)"
                ).fetchall()
            }

            migrations = {
                "category": (
                    "ALTER TABLE application_events "
                    "ADD COLUMN category TEXT NOT NULL DEFAULT 'Application'"
                ),
                "entity_name": (
                    "ALTER TABLE application_events "
                    "ADD COLUMN entity_name TEXT NOT NULL DEFAULT ''"
                ),
                "university_id": (
                    "ALTER TABLE application_events "
                    "ADD COLUMN university_id INTEGER"
                ),
                "related_entity": (
                    "ALTER TABLE application_events "
                    "ADD COLUMN related_entity TEXT NOT NULL DEFAULT ''"
                ),
                "related_record_id": (
                    "ALTER TABLE application_events "
                    "ADD COLUMN related_record_id TEXT"
                ),
            }

            for column, statement in migrations.items():
                if column not in columns:
                    connection.execute(statement)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_application_events_timestamp
                ON application_events(event_timestamp, id)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_application_events_category
                ON application_events(category)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_application_events_university
                ON application_events(university_id)
            """)

    def record(
        self,
        action: str,
        description: str = "",
        metadata: dict[str, Any] | None = None,
        university_id: int | None = None,
        *,
        category: str | None = None,
        entity_name: str | None = None,
        related_entity: str | None = None,
        related_record_id: str | int | None = None,
        event_timestamp: str | None = None,
    ) -> bool:
        """
        Persist one individual activity event.

        All identifying information is stored in the event itself. The event
        remains readable even if the related database record is deleted.
        """

        if not isinstance(action, str) or not action.strip():
            raise ValueError("Activity action cannot be empty.")

        if metadata is not None and not isinstance(metadata, dict):
            raise TypeError("Activity metadata must be a dictionary.")

        event_metadata = dict(metadata or {})

        if university_id is None:
            university_id = event_metadata.get("university_id")

        if university_id is not None:
            university_id = int(university_id)
            event_metadata["university_id"] = university_id

        resolved_category = self._category(action, category)

        resolved_entity_name = (
            entity_name
            or event_metadata.get("university_name")
            or event_metadata.get("entity_name")
            or ""
        )

        resolved_related_entity = (
            related_entity
            or event_metadata.get("related_entity")
            or ""
        )

        resolved_related_id = (
            related_record_id
            if related_record_id is not None
            else event_metadata.get("related_record_id")
        )

        if resolved_related_id is not None:
            resolved_related_id = str(resolved_related_id)

        # Store searchable/displayable fields in metadata as well.
        event_metadata["category"] = resolved_category

        if resolved_entity_name:
            event_metadata["entity_name"] = str(resolved_entity_name)

        if resolved_related_entity:
            event_metadata["related_entity"] = str(
                resolved_related_entity
            )

        if resolved_related_id is not None:
            event_metadata["related_record_id"] = resolved_related_id

        timestamp = event_timestamp or self._timestamp()

        with self._connect() as connection:
            connection.execute("""
                INSERT INTO application_events (
                    action,
                    description,
                    metadata,
                    event_timestamp,
                    category,
                    entity_name,
                    university_id,
                    related_entity,
                    related_record_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                action.strip(),
                str(description or "").strip(),
                json.dumps(event_metadata, ensure_ascii=False, default=str),
                timestamp,
                resolved_category,
                str(resolved_entity_name),
                university_id,
                str(resolved_related_entity),
                resolved_related_id,
            ))

        return True

    def get_application_events(self, limit: int | None = None):
        """
        Return application events newest first.

        limit=None returns all application events. A numeric limit is retained
        for compatibility with older callers.
        """

        query = """
            SELECT *
            FROM application_events
            ORDER BY event_timestamp DESC, id DESC
        """
        parameters = ()

        if limit is not None:
            limit = max(1, int(limit))
            query += " LIMIT ?"
            parameters = (limit,)

        with self._connect() as connection:
            rows = connection.execute(query, parameters).fetchall()

        events = []

        for row in rows:
            event = dict(row)

            try:
                metadata = json.loads(event.get("metadata") or "{}")
                if not isinstance(metadata, dict):
                    metadata = {}
            except (TypeError, json.JSONDecodeError):
                metadata = {}

            event["metadata"] = metadata
            event["event_type"] = event.get("action") or "Activity"
            event["university_name"] = (
                event.get("entity_name")
                or metadata.get("university_name")
                or metadata.get("entity_name")
                or "Application"
            )
            event["university_id"] = (
                event.get("university_id")
                if event.get("university_id") is not None
                else metadata.get("university_id")
            )
            event["related_record_id"] = (
                event.get("related_record_id")
                or metadata.get("related_record_id")
            )
            event["gmail_draft_id"] = metadata.get("gmail_draft_id")
            event["source"] = "application_events"

            events.append(event)

        return events

    def _get_legacy_university_events(self):
        """
        Read legacy university activity records.

        These records are retained for compatibility with the existing
        database implementation. New audit events should use record().
        """

        getter = getattr(self.database, "get_activity_history", None)

        if not callable(getter):
            return []

        try:
            records = getter()
        except (sqlite3.Error, AttributeError):
            return []

        events = []

        for record in records or []:
            event = dict(record)

            action = (
                event.get("action")
                or event.get("event_type")
                or "University Activity"
            )

            event["action"] = action
            event["event_type"] = action
            event["category"] = "Universities"
            event["description"] = event.get("description") or ""
            event["university_name"] = (
                event.get("university_name") or "University"
            )
            event["metadata"] = event.get("metadata") or {}
            event["source"] = "activity_history"

            events.append(event)

        return events

    def get_all_history(self, limit: int | None = None):
        """
        Combine legacy university activity and independent application events.

        No history is reconstructed from current university or draft records.
        """

        combined = self._get_legacy_university_events()
        combined.extend(self.get_application_events())

        combined.sort(
            key=lambda item: (
                str(item.get("event_timestamp") or ""),
                int(item.get("id") or 0),
            ),
            reverse=True,
        )

        if limit is not None:
            combined = combined[:max(1, int(limit))]

        return combined

    def clear_history(self) -> int:
        """
        Permanently clear both persistent activity sources.

        The caller must obtain user confirmation before calling this method.
        Returns the number of deleted rows.
        """

        deleted = 0

        with self._connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM application_events"
            ).fetchone()
            deleted += int(row[0] or 0)

            connection.execute("DELETE FROM application_events")

            # The legacy table may not exist in every database version.
            table = connection.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'activity_history'
            """).fetchone()

            if table:
                row = connection.execute(
                    "SELECT COUNT(*) FROM activity_history"
                ).fetchone()
                deleted += int(row[0] or 0)
                connection.execute("DELETE FROM activity_history")

        return deleted

    def import_history(self, records: list[dict[str, Any]]) -> int:
        """
        Import validated history records as independent audit events.

        Imported events receive new local IDs. Original timestamps and
        descriptive metadata are retained.
        """

        if not isinstance(records, list):
            raise TypeError("History records must be provided as a list.")

        imported = 0

        for record in records:
            if not isinstance(record, dict):
                continue

            action = (
                record.get("action")
                or record.get("event_type")
                or record.get("activity")
            )

            if not isinstance(action, str) or not action.strip():
                continue

            raw_metadata = record.get("metadata", {})

            if isinstance(raw_metadata, str):
                try:
                    raw_metadata = json.loads(raw_metadata)
                except json.JSONDecodeError:
                    raw_metadata = {}

            if not isinstance(raw_metadata, dict):
                raw_metadata = {}

            metadata = dict(raw_metadata)

            # Preserve additional imported fields not represented by the
            # standard columns.
            standard_fields = {
                "id", "action", "event_type", "activity",
                "description", "metadata", "event_timestamp",
                "timestamp", "category", "entity_name",
                "university_name", "university_id",
                "related_entity", "related_record_id",
                "gmail_draft_id", "source",
            }

            for key, value in record.items():
                if key not in standard_fields and value is not None:
                    metadata.setdefault(key, value)

            university_id = record.get("university_id")
            try:
                university_id = (
                    int(university_id)
                    if university_id not in (None, "")
                    else None
                )
            except (TypeError, ValueError):
                university_id = None

            timestamp = (
                record.get("event_timestamp")
                or record.get("timestamp")
                or self._timestamp()
            )

            self.record(
                action=action,
                description=record.get("description", ""),
                metadata=metadata,
                university_id=university_id,
                category=record.get("category"),
                entity_name=(
                    record.get("entity_name")
                    or record.get("university_name")
                ),
                related_entity=record.get("related_entity"),
                related_record_id=record.get("related_record_id"),
                event_timestamp=str(timestamp),
            )

            imported += 1

        return imported

    # ------------------------------------------------------------------
    # Convenience methods retained for existing application callers.
    # ------------------------------------------------------------------

    def gmail_connected(self, email: str):
        return self.record(
            "Gmail Connected",
            f"Gmail account connected: {email}",
            category="Gmail Connection",
            entity_name=email,
            related_entity="Gmail Account",
        )

    def gmail_disconnected(self):
        return self.record(
            "Gmail Disconnected",
            "Gmail account disconnected.",
            category="Gmail Connection",
            related_entity="Gmail Account",
        )

    def draft_created(
        self,
        subject: str,
        gmail_draft_id=None,
        *,
        university_id=None,
        university_name=None,
        recipient_email=None,
        local_draft_id=None,
    ):
        metadata = {
            "gmail_draft_id": gmail_draft_id,
            "local_draft_id": local_draft_id,
            "subject": subject,
            "recipient_email": recipient_email,
        }

        return self.record(
            "Gmail Draft Created",
            f"Gmail draft created: {subject}",
            metadata,
            university_id,
            category="Drafts Emails",
            entity_name=university_name,
            related_entity="Gmail Draft",
            related_record_id=gmail_draft_id or local_draft_id,
        )

    def draft_opened(self, subject: str, gmail_draft_id=None):
        return self.record(
            "Gmail Draft Opened",
            f"Gmail draft opened: {subject}",
            {"gmail_draft_id": gmail_draft_id, "subject": subject},
            category="Drafts Emails",
            related_entity="Gmail Draft",
            related_record_id=gmail_draft_id,
        )

    def draft_deleted(
        self,
        subject: str,
        gmail_draft_id=None,
        *,
        university_id=None,
        university_name=None,
        local_draft_id=None,
    ):
        return self.record(
            "Gmail Draft Deleted",
            f"Gmail draft deleted: {subject}",
            {
                "gmail_draft_id": gmail_draft_id,
                "local_draft_id": local_draft_id,
                "subject": subject,
            },
            university_id,
            category="Drafts Emails",
            entity_name=university_name,
            related_entity="Gmail Draft",
            related_record_id=gmail_draft_id or local_draft_id,
        )

    def ai_generation_succeeded(
        self,
        count: int,
        drafts: list[dict[str, Any]] | None = None,
    ):
        """
        Record generated drafts individually when their details are supplied.

        Callers should pass one dictionary per generated university. The
        count-only form remains for compatibility with older callers, but
        produces a campaign-level completion event, not individual draft
        events.
        """

        count = max(0, int(count))

        if drafts is not None:
            recorded = 0

            for draft in drafts:
                if not isinstance(draft, dict):
                    continue

                university_name = (
                    draft.get("university_name")
                    or draft.get("entity_name")
                    or "University"
                )
                subject = draft.get("subject") or "Email draft"
                university_id = draft.get("university_id")
                local_draft_id = draft.get("local_draft_id") or draft.get(
                    "draft_id"
                )

                self.record(
                    "Email Draft Generated",
                    f"AI generated an email draft for {university_name}.",
                    {
                        "subject": subject,
                        "recipient_email": draft.get("recipient_email"),
                        "generation_method": draft.get(
                            "generation_method", "AI"
                        ),
                        "local_draft_id": local_draft_id,
                    },
                    university_id,
                    category="Bulk Email",
                    entity_name=university_name,
                    related_entity="Generated Email Draft",
                    related_record_id=local_draft_id,
                )
                recorded += 1

            return recorded

        return self.record(
            "AI Generation Completed",
            f"Successfully generated {count} email draft(s).",
            {"draft_count": count},
            category="Bulk Email",
            related_entity="Bulk Email Generation",
        )

    def ai_generation_failed(self, error: str):
        return self.record(
            "AI Generation Failed",
            f"Email generation failed: {error}",
            category="Bulk Email",
            related_entity="Bulk Email Generation",
        )

    def application_error(self, description: str):
        return self.record(
            "Application Error",
            description,
            category="Application",
        )
