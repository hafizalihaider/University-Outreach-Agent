
"""
Persistent storage for verified university-related Gmail messages.

Stores original message content, exact university associations,
AI classifications, and manual category corrections.
"""

import json
from datetime import datetime, timezone

from database import Database


class UniversityMessageStore:
    """Store Gmail messages and their exact university associations."""

    CATEGORIES = {
        "Acceptance",
        "Rejection",
        "Waiting List",
        "Acknowledgement",
        "Information Requested",
        "Eligibility",
        "Funding",
        "Program Information",
        "Follow-up Required",
        "Other",
        "Unclear",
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

            connection.execute("""
                CREATE TABLE IF NOT EXISTS gmail_message_universities (
                    gmail_message_id TEXT NOT NULL,
                    university_id INTEGER NOT NULL,

                    PRIMARY KEY (
                        gmail_message_id,
                        university_id
                    ),

                    FOREIGN KEY (gmail_message_id)
                        REFERENCES gmail_messages(gmail_message_id)
                        ON DELETE CASCADE,

                    FOREIGN KEY (university_id)
                        REFERENCES universities(id)
                        ON DELETE CASCADE
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_gmail_messages_direction
                ON gmail_messages(direction)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_gmail_messages_internal_date
                ON gmail_messages(internal_date)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_gmail_messages_thread
                ON gmail_messages(gmail_thread_id)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_gmail_message_university
                ON gmail_message_universities(university_id)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_gmail_messages_ai_category
                ON gmail_messages(ai_category)
            """)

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

    def save_messages(self, messages):
        """
        Insert or update verified messages in one transaction.

        Existing AI classifications and manual categories are deliberately
        preserved during subsequent Gmail synchronization.
        """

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

                if not message_id:
                    skipped_count += 1
                    continue

                direction = str(
                    message.get("direction") or ""
                ).strip().lower()

                if direction not in {"incoming", "sent", "draft"}:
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
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?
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

                # Reconcile associations against currently verified matches.
                connection.execute("""
                    DELETE FROM gmail_message_universities
                    WHERE gmail_message_id = ?
                """, (message_id,))

                matched_universities = (
                    message.get("matched_universities") or []
                )

                for university in matched_universities:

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
                    """, (
                        message_id,
                        university_id,
                    ))

                    association_count += max(cursor.rowcount, 0)

        return {
            "saved": saved_count,
            "associations": association_count,
            "skipped": skipped_count,
        }

    def get_pending_incoming_classifications(self):
        """
        Return incoming messages that still need AI classification.

        Sent messages and drafts are never returned.

        Messages with an existing AI category or manual category are
        excluded, preventing repeated classification and protecting
        human corrections.
        """

        with self.database.connect() as connection:
            rows = connection.execute("""
                SELECT
                    gmail_message_id,
                    subject,
                    body,
                    snippet,
                    ai_category,
                    manual_category
                FROM gmail_messages
                WHERE direction = 'incoming'
                  AND ai_category IS NULL
                  AND manual_category IS NULL
                ORDER BY
                    CASE
                        WHEN internal_date IS NULL THEN 1
                        ELSE 0
                    END,
                    internal_date DESC,
                    id DESC
            """).fetchall()

        return [dict(row) for row in rows]

    def save_ai_classification(
        self,
        gmail_message_id,
        category,
        confidence,
        rationale,
    ):
        """
        Save an AI classification without overwriting manual corrections.

        Returns True only when the classification was applied to an
        incoming message that still had no AI or manual category.
        """

        message_id = str(gmail_message_id or "").strip()

        if not message_id:
            raise ValueError("A Gmail message ID is required.")

        category = str(category or "").strip()

        if category not in self.CATEGORIES:
            category = "Unclear"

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
                  AND direction = 'incoming'
                  AND ai_category IS NULL
                  AND manual_category IS NULL
            """, (
                category,
                confidence,
                rationale,
                message_id,
            ))

            return cursor.rowcount == 1

    def set_manual_category(
        self,
        gmail_message_id,
        category,
    ):
        """
        Set or clear a user's manual category correction.

        Pass None or an empty string to clear the manual category.
        The original AI classification is retained for reference.
        """

        message_id = str(gmail_message_id or "").strip()

        if not message_id:
            raise ValueError("A Gmail message ID is required.")

        if category is None or not str(category).strip():
            normalized_category = None
        else:
            normalized_category = str(category).strip()

            if normalized_category not in self.CATEGORIES:
                raise ValueError(
                    f"Unsupported email category: {normalized_category}"
                )

        with self.database.connect() as connection:
            cursor = connection.execute("""
                UPDATE gmail_messages
                SET manual_category = ?
                WHERE gmail_message_id = ?
            """, (
                normalized_category,
                message_id,
            ))

            if cursor.rowcount != 1:
                raise ValueError(
                    f"Gmail message not found: {message_id}"
                )

        return True

    def get_message_category(self, gmail_message_id):
        """
        Return both AI and manual categories.

        The manual category takes precedence for display. The original
        AI result remains available for audit and comparison.
        """

        with self.database.connect() as connection:
            row = connection.execute("""
                SELECT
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
            result["manual_category"] or result["ai_category"]
        )

        return result
