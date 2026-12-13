
"""
Persistent storage for verified university-related Gmail messages.

The message store preserves complete Gmail message content, thread IDs,
headers, and exact university associations. Legacy classification columns
remain for compatibility with the existing synchronization worker.
"""

import json
from datetime import datetime, timezone

from database import Database

from services.university_email_filter import (
    INCOMING_CATEGORIES,
    SENT_CATEGORIES,
    DRAFT_CATEGORIES,
)


class UniversityMessageStore:
    """Store Gmail messages and their exact university associations."""

    DIRECTIONS = ("incoming", "sent", "draft")

    CATEGORIES_BY_DIRECTION = {
        "incoming": INCOMING_CATEGORIES,
        "sent": SENT_CATEGORIES,
        "draft": DRAFT_CATEGORIES,
    }

    def __init__(self, database=None):
        self.database = database or Database()
        self._initialize_tables()

    def _initialize_tables(self):
        with self.database.connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS gmail_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    gmail_message_id TEXT NOT NULL UNIQUE,
                    gmail_thread_id TEXT,
                    gmail_draft_id TEXT,
                    direction TEXT NOT NULL CHECK (
                        direction IN ('incoming', 'sent', 'draft')
                    ),
                    sender TEXT,
                    to_recipients TEXT,
                    cc_recipients TEXT,
                    bcc_recipients TEXT,
                    subject TEXT,
                    date_header TEXT,
                    internal_date TEXT,
                    snippet TEXT,
                    body TEXT,
                    html_body TEXT,
                    headers_json TEXT NOT NULL DEFAULT '{}',
                    label_ids_json TEXT NOT NULL DEFAULT '[]',
                    ai_category TEXT,
                    ai_confidence REAL,
                    ai_rationale TEXT,
                    manual_category TEXT,
                    first_seen_at TEXT NOT NULL,
                    last_synced_at TEXT NOT NULL
                )
            """)

            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(gmail_messages)"
                ).fetchall()
            }

            if "gmail_thread_id" not in columns:
                connection.execute(
                    "ALTER TABLE gmail_messages "
                    "ADD COLUMN gmail_thread_id TEXT"
                )

            connection.execute("""
                CREATE TABLE IF NOT EXISTS gmail_message_universities (
                    gmail_message_id TEXT NOT NULL,
                    university_id INTEGER NOT NULL,
                    PRIMARY KEY (gmail_message_id, university_id),
                    FOREIGN KEY (gmail_message_id)
                        REFERENCES gmail_messages(gmail_message_id)
                        ON DELETE CASCADE,
                    FOREIGN KEY (university_id)
                        REFERENCES universities(id)
                        ON DELETE CASCADE
                )
            """)

            for statement in (
                "CREATE INDEX IF NOT EXISTS idx_gmail_messages_direction "
                "ON gmail_messages(direction)",
                "CREATE INDEX IF NOT EXISTS idx_gmail_messages_internal_date "
                "ON gmail_messages(internal_date)",
                "CREATE INDEX IF NOT EXISTS idx_gmail_messages_thread "
                "ON gmail_messages(gmail_thread_id)",
                "CREATE INDEX IF NOT EXISTS idx_gmail_message_university "
                "ON gmail_message_universities(university_id)",
                "CREATE INDEX IF NOT EXISTS idx_gmail_messages_ai_category "
                "ON gmail_messages(ai_category)",
            ):
                connection.execute(statement)

    @staticmethod
    def _timestamp():
        return datetime.now(timezone.utc).astimezone().isoformat(
            timespec="seconds"
        )

    @staticmethod
    def _serialize(value, default):
        try:
            return json.dumps(
                value if value is not None else default,
                ensure_ascii=False,
            )
        except (TypeError, ValueError):
            return json.dumps(default)

    @classmethod
    def _normalize_direction(cls, direction):
        normalized = str(direction or "").strip().lower()

        if normalized not in cls.DIRECTIONS:
            raise ValueError(
                "direction must be 'incoming', 'sent', or 'draft'."
            )

        return normalized

    @classmethod
    def _categories_for_direction(cls, direction):
        return cls.CATEGORIES_BY_DIRECTION[
            cls._normalize_direction(direction)
        ]

    def save_messages(self, messages):
        """Upsert synchronized messages and reconcile university links."""
        if not isinstance(messages, list):
            raise TypeError("messages must be a list.")

        now = self._timestamp()
        saved_count = 0
        association_count = 0
        skipped_count = 0

        with self.database.connect() as connection:
            for message in messages:
                if not isinstance(message, dict):
                    skipped_count += 1
                    continue

                message_id = str(
                    message.get("gmail_message_id") or ""
                ).strip()

                direction = str(
                    message.get("direction") or ""
                ).strip().lower()

                if not message_id or direction not in self.DIRECTIONS:
                    skipped_count += 1
                    continue

                headers = message.get("headers") or {}
                if not isinstance(headers, dict):
                    headers = {}

                label_ids = message.get("label_ids") or []
                if not isinstance(label_ids, list):
                    label_ids = []

                connection.execute("""
                    INSERT INTO gmail_messages (
                        gmail_message_id,
                        gmail_thread_id,
                        gmail_draft_id,
                        direction,
                        sender,
                        to_recipients,
                        cc_recipients,
                        bcc_recipients,
                        subject,
                        date_header,
                        internal_date,
                        snippet,
                        body,
                        html_body,
                        headers_json,
                        label_ids_json,
                        first_seen_at,
                        last_synced_at
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    ON CONFLICT(gmail_message_id) DO UPDATE SET
                        gmail_thread_id = excluded.gmail_thread_id,
                        gmail_draft_id = excluded.gmail_draft_id,
                        direction = excluded.direction,
                        sender = excluded.sender,
                        to_recipients = excluded.to_recipients,
                        cc_recipients = excluded.cc_recipients,
                        bcc_recipients = excluded.bcc_recipients,
                        subject = excluded.subject,
                        date_header = excluded.date_header,
                        internal_date = excluded.internal_date,
                        snippet = excluded.snippet,
                        body = excluded.body,
                        html_body = excluded.html_body,
                        headers_json = excluded.headers_json,
                        label_ids_json = excluded.label_ids_json,
                        last_synced_at = excluded.last_synced_at
                """, (
                    message_id,
                    message.get("gmail_thread_id"),
                    message.get("gmail_draft_id"),
                    direction,
                    message.get("from", ""),
                    message.get("to", ""),
                    message.get("cc", ""),
                    message.get("bcc", ""),
                    message.get("subject", ""),
                    message.get("date_header", ""),
                    message.get("internal_date"),
                    message.get("snippet", ""),
                    message.get("body", ""),
                    message.get("html_body", ""),
                    self._serialize(headers, {}),
                    self._serialize(label_ids, []),
                    now,
                    now,
                ))

                saved_count += 1

                connection.execute("""
                    DELETE FROM gmail_message_universities
                    WHERE gmail_message_id = ?
                """, (message_id,))

                for university in (
                    message.get("matched_universities") or []
                ):
                    if not isinstance(university, dict):
                        continue

                    university_id = university.get("id")
                    if university_id is None:
                        continue

                    cursor = connection.execute("""
                        INSERT OR IGNORE INTO gmail_message_universities (
                            gmail_message_id,
                            university_id
                        )
                        SELECT ?, id
                        FROM universities
                        WHERE id = ?
                          AND archived_at IS NULL
                    """, (message_id, university_id))

                    association_count += max(cursor.rowcount, 0)

        return {
            "saved": saved_count,
            "associations": association_count,
            "skipped": skipped_count,
        }

    def get_pending_classifications(self, direction=None):
        """Return messages that have neither AI nor manual classification."""
        parameters = []

        query = """
            SELECT
                gmail_message_id,
                direction,
                subject,
                body,
                snippet,
                ai_category,
                manual_category
            FROM gmail_messages
            WHERE ai_category IS NULL
              AND manual_category IS NULL
        """

        if direction is not None:
            query += " AND direction = ?"
            parameters.append(self._normalize_direction(direction))

        query += """
            ORDER BY
                CASE WHEN internal_date IS NULL THEN 1 ELSE 0 END,
                internal_date DESC,
                id DESC
        """

        with self.database.connect() as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        return [dict(row) for row in rows]

    def get_pending_incoming_classifications(self):
        """Backward-compatible incoming-only classification queue."""
        return self.get_pending_classifications("incoming")

    def save_ai_classification(
        self,
        gmail_message_id,
        category,
        confidence,
        rationale,
        direction="incoming",
    ):
        """Save a classification only when no prior classification exists."""
        message_id = str(gmail_message_id or "").strip()

        if not message_id:
            raise ValueError("A Gmail message ID is required.")

        direction = self._normalize_direction(direction)
        category = str(category or "").strip()

        if category not in self._categories_for_direction(direction):
            raise ValueError(
                f"Unsupported category '{category}' for {direction} email."
            )

        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 0.0

        confidence = max(0.0, min(1.0, confidence))
        rationale = str(rationale or "").strip()[:500]

        with self.database.connect() as connection:
            cursor = connection.execute("""
                UPDATE gmail_messages
                SET
                    ai_category = ?,
                    ai_confidence = ?,
                    ai_rationale = ?
                WHERE gmail_message_id = ?
                  AND direction = ?
                  AND ai_category IS NULL
                  AND manual_category IS NULL
            """, (
                category,
                confidence,
                rationale,
                message_id,
                direction,
            ))

        return cursor.rowcount == 1

    def set_manual_category(self, gmail_message_id, category):
        """Set or clear a legacy manual category without changing AI data."""
        message_id = str(gmail_message_id or "").strip()

        if not message_id:
            raise ValueError("A Gmail message ID is required.")

        with self.database.connect() as connection:
            row = connection.execute("""
                SELECT direction
                FROM gmail_messages
                WHERE gmail_message_id = ?
            """, (message_id,)).fetchone()

            if row is None:
                raise ValueError(
                    f"Gmail message not found: {message_id}"
                )

            direction = self._normalize_direction(row["direction"])

            if category is None or not str(category).strip():
                normalized_category = None
            else:
                normalized_category = str(category).strip()

                if normalized_category not in (
                    self._categories_for_direction(direction)
                ):
                    raise ValueError(
                        f"Unsupported category '{normalized_category}' "
                        f"for {direction} email."
                    )

            connection.execute("""
                UPDATE gmail_messages
                SET manual_category = ?
                WHERE gmail_message_id = ?
            """, (
                normalized_category,
                message_id,
            ))

        return True

    def get_messages(self, direction=None):
        """
        Retrieve complete messages, including thread IDs and university links.

        The university join uses universities.university_name, the column
        used by this application's database schema.
        """
        parameters = []

        query = """
            SELECT
                m.id,
                m.gmail_message_id,
                m.gmail_thread_id,
                m.gmail_draft_id,
                m.direction,
                m.sender,
                m.to_recipients,
                m.cc_recipients,
                m.bcc_recipients,
                m.subject,
                m.date_header,
                m.internal_date,
                m.snippet,
                m.body,
                m.html_body,
                m.headers_json,
                m.label_ids_json,
                m.ai_category,
                m.ai_confidence,
                m.ai_rationale,
                m.manual_category,
                m.first_seen_at,
                m.last_synced_at,
                (
                    SELECT GROUP_CONCAT(u.university_name, ', ')
                    FROM gmail_message_universities AS mu
                    JOIN universities AS u
                        ON u.id = mu.university_id
                    WHERE mu.gmail_message_id = m.gmail_message_id
                ) AS university_names,
                (
                    SELECT GROUP_CONCAT(u.id, ',')
                    FROM gmail_message_universities AS mu
                    JOIN universities AS u
                        ON u.id = mu.university_id
                    WHERE mu.gmail_message_id = m.gmail_message_id
                ) AS university_ids
            FROM gmail_messages AS m
        """

        if direction is not None:
            query += " WHERE m.direction = ?"
            parameters.append(self._normalize_direction(direction))

        query += """
            ORDER BY
                CASE WHEN m.internal_date IS NULL THEN 1 ELSE 0 END,
                m.internal_date DESC,
                m.id DESC
        """

        with self.database.connect() as connection:
            rows = connection.execute(
                query,
                parameters,
            ).fetchall()

        messages = []

        for row in rows:
            message = dict(row)

            message["display_category"] = (
                message.get("manual_category")
                or message.get("ai_category")
            )

            try:
                message["headers"] = json.loads(
                    message.pop("headers_json") or "{}"
                )
            except (TypeError, ValueError):
                message["headers"] = {}

            try:
                message["label_ids"] = json.loads(
                    message.pop("label_ids_json") or "[]"
                )
            except (TypeError, ValueError):
                message["label_ids"] = []

            messages.append(message)

        return messages

    def get_message(self, gmail_message_id):
        """Retrieve one complete stored message by Gmail message ID."""
        message_id = str(gmail_message_id or "").strip()

        if not message_id:
            raise ValueError("A Gmail message ID is required.")

        for message in self.get_messages():
            if message["gmail_message_id"] == message_id:
                return message

        return None

    def delete_message(self, gmail_message_id):
        """
        Remove one message from local storage.

        IMPORTANT:
        Call this only after Gmail's messages.trash API has succeeded.
        This method does not communicate with Gmail and does not permanently
        delete anything from the Gmail account.
        """
        message_id = str(gmail_message_id or "").strip()

        if not message_id:
            raise ValueError("A Gmail message ID is required.")

        with self.database.connect() as connection:
            connection.execute("""
                DELETE FROM gmail_message_universities
                WHERE gmail_message_id = ?
            """, (message_id,))

            cursor = connection.execute("""
                DELETE FROM gmail_messages
                WHERE gmail_message_id = ?
            """, (message_id,))

            return cursor.rowcount > 0

    def get_message_category(self, gmail_message_id):
        """Return legacy AI/manual classification metadata."""
        with self.database.connect() as connection:
            row = connection.execute("""
                SELECT
                    direction,
                    ai_category,
                    ai_confidence,
                    ai_rationale,
                    manual_category
                FROM gmail_messages
                WHERE gmail_message_id = ?
            """, (
                str(gmail_message_id or "").strip(),
            )).fetchone()

        if row is None:
            return None

        result = dict(row)

        result["display_category"] = (
            result["manual_category"]
            or result["ai_category"]
        )

        return result
