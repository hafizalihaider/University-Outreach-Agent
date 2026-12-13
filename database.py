
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime


DATABASE_PATH = Path(__file__).resolve().parent / "data" / "outreach.db"

STATUSES = (
    "Not Contacted",
    "Draft Created",
    "Sent",
    "Awaiting Reply",
    "Replied",
    "Accepted",
    "Declined",
)

CAMPAIGN_STATUSES = (
    "Draft",
    "Generated",
    "Completed",
    "Archived",
)

# Approved remains valid for an individual generated email draft.
DRAFT_REVIEW_STATUSES = (
    "Pending Review",
    "Approved",
    "Rejected",
)

GMAIL_DRAFT_SYNC_STATUSES = (
    "Local Only",
    "Pending Create",
    "Synced",
    "Pending Update",
    "Failed",
)


def local_timestamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Database:
    """SQLite database manager for University Outreach Agent."""

    def __init__(self, database_path=DATABASE_PATH):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize_database()

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(
            self.database_path,
            timeout=30
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")

        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    # ---------------------------------------------------------
    # INITIALIZATION AND MIGRATIONS
    # ---------------------------------------------------------

    def initialize_database(self):
        with self.connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS universities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    university_name TEXT NOT NULL,
                    country TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    current_status TEXT NOT NULL
                        DEFAULT 'Not Contacted',
                    added_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    gmail_thread_id TEXT,
                    gmail_message_id TEXT,
                    last_reply_at TEXT,
                    notes TEXT,
                    archived_at TEXT,
                    website TEXT,
                    host_courses TEXT,
                    uet_remaining_courses TEXT,
                    tuition_fees TEXT,
                    CHECK (
                        current_status IN (
                            'Not Contacted',
                            'Draft Created',
                            'Sent',
                            'Awaiting Reply',
                            'Replied',
                            'Accepted',
                            'Declined'
                        )
                    )
                )
            """)

            self._ensure_column(
                connection, "universities", "archived_at", "TEXT"
            )
            self._ensure_column(
                connection, "universities", "website", "TEXT"
            )
            self._ensure_column(
                connection, "universities", "host_courses", "TEXT"
            )
            self._ensure_column(
                connection,
                "universities",
                "uet_remaining_courses",
                "TEXT"
            )
            self._ensure_column(
                connection, "universities", "tuition_fees", "TEXT"
            )

            connection.execute("""
                CREATE TABLE IF NOT EXISTS email_templates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    template_name TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS activity_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    university_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    previous_status TEXT,
                    new_status TEXT,
                    description TEXT,
                    event_timestamp TEXT NOT NULL,
                    gmail_message_id TEXT,
                    FOREIGN KEY (university_id)
                        REFERENCES universities(id)
                        ON DELETE RESTRICT
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_activity_university
                ON activity_history(university_id)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_activity_timestamp
                ON activity_history(event_timestamp)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_universities_archived
                ON universities(archived_at)
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS gmail_sync (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    connected_email TEXT,
                    last_sync_at TEXT,
                    history_id TEXT
                )
            """)

            connection.execute("""
                INSERT OR IGNORE INTO gmail_sync (id)
                VALUES (1)
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS outreach_campaigns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    campaign_name TEXT NOT NULL,
                    master_subject TEXT NOT NULL,
                    master_body TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'Draft',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    template_id INTEGER,
                    template_name_snapshot TEXT,
                    FOREIGN KEY (template_id)
                        REFERENCES email_templates(id)
                        ON DELETE SET NULL,
                    CHECK (
                        status IN (
                            'Draft', 'Generated', 'Completed', 'Archived'
                        )
                    )
                )
            """)

            self._ensure_column(
                connection,
                "outreach_campaigns",
                "template_id",
                "INTEGER REFERENCES email_templates(id) "
                "ON DELETE SET NULL"
            )
            self._ensure_column(
                connection,
                "outreach_campaigns",
                "template_name_snapshot",
                "TEXT"
            )

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_campaign_status
                ON outreach_campaigns(status)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_campaign_created
                ON outreach_campaigns(created_at)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_campaign_template
                ON outreach_campaigns(template_id)
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS generated_email_drafts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    campaign_id INTEGER NOT NULL,
                    university_id INTEGER NOT NULL,
                    recipient_email TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    review_status TEXT NOT NULL
                        DEFAULT 'Pending Review',
                    generation_method TEXT NOT NULL
                        DEFAULT 'Local Processing',
                    approved_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (campaign_id)
                        REFERENCES outreach_campaigns(id)
                        ON DELETE CASCADE,
                    FOREIGN KEY (university_id)
                        REFERENCES universities(id)
                        ON DELETE RESTRICT,
                    UNIQUE (campaign_id, university_id),
                    CHECK (
                        review_status IN (
                            'Pending Review', 'Approved', 'Rejected'
                        )
                    )
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_generated_drafts_campaign
                ON generated_email_drafts(campaign_id)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_generated_drafts_university
                ON generated_email_drafts(university_id)
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_generated_drafts_review
                ON generated_email_drafts(review_status)
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS gmail_draft_sync (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    local_draft_id INTEGER NOT NULL UNIQUE,
                    gmail_draft_id TEXT UNIQUE,
                    sync_status TEXT NOT NULL DEFAULT 'Local Only',
                    last_synced_at TEXT,
                    error_message TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (local_draft_id)
                        REFERENCES generated_email_drafts(id)
                        ON DELETE CASCADE,
                    CHECK (
                        sync_status IN (
                            'Local Only', 'Pending Create', 'Synced',
                            'Pending Update', 'Failed'
                        )
                    )
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_gmail_draft_sync_status
                ON gmail_draft_sync(sync_status)
            """)

        # Run this after the normal initialization transaction has closed.
        self._migrate_university_status_constraint()
        self._synchronize_draft_university_statuses()

    @staticmethod
    def _ensure_column(connection, table, column, definition):
        columns = {
            row["name"]
            for row in connection.execute(
                f"PRAGMA table_info({table})"
            ).fetchall()
        }

        if column not in columns:
            connection.execute(
                f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
            )

    def _migrate_university_status_constraint(self):
        """
        Rebuild the universities table if its CHECK constraint still
        permits the obsolete university-level Approved status.

        Existing Approved records are migrated conservatively:
        1. Gmail-confirmed Email Sent activity -> Sent.
        2. Existing generated email draft -> Draft Created.
        3. No evidence -> Not Contacted.

        Existing generated-draft review statuses are not modified.
        """
        connection = sqlite3.connect(
            self.database_path,
            timeout=30
        )
        connection.row_factory = sqlite3.Row

        try:
            connection.execute("PRAGMA foreign_keys = OFF")
            connection.execute("PRAGMA busy_timeout = 30000")

            table_row = connection.execute("""
                SELECT sql
                FROM sqlite_master
                WHERE type = 'table'
                  AND name = 'universities'
            """).fetchone()

            if not table_row:
                return

            original_sql = table_row["sql"] or ""

            if "'Approved'" not in original_sql:
                return

            connection.execute("BEGIN IMMEDIATE")

            columns = connection.execute(
                "PRAGMA table_info(universities)"
            ).fetchall()

            if not columns:
                raise RuntimeError(
                    "Could not inspect the universities table."
                )

            # Preserve explicit indexes and triggers during the rebuild.
            schema_objects = connection.execute("""
                SELECT type, name, sql
                FROM sqlite_master
                WHERE tbl_name = 'universities'
                  AND type IN ('index', 'trigger')
                  AND sql IS NOT NULL
                ORDER BY type, name
            """).fetchall()

            preserved_objects = [
                row["sql"] for row in schema_objects
            ]

            definitions = []

            for column in columns:
                name = column["name"]
                column_type = column["type"] or ""
                not_null = bool(column["notnull"])
                default = column["dflt_value"]
                primary_key = bool(column["pk"])

                quoted_name = '"' + name.replace('"', '""') + '"'

                if primary_key and name == "id":
                    definition = f"{quoted_name} INTEGER PRIMARY KEY AUTOINCREMENT"
                else:
                    definition = f"{quoted_name} {column_type}".rstrip()

                    if not_null:
                        definition += " NOT NULL"

                    if default is not None:
                        definition += f" DEFAULT {default}"

                    if primary_key:
                        definition += " PRIMARY KEY"

                definitions.append(definition)

            column_names = [row["name"] for row in columns]

            if "email" in column_names:
                definitions.append('UNIQUE ("email")')

            definitions.append("""
                CHECK (
                    current_status IN (
                        'Not Contacted',
                        'Draft Created',
                        'Sent',
                        'Awaiting Reply',
                        'Replied',
                        'Accepted',
                        'Declined'
                    )
                )
            """)

            connection.execute("""
                DROP TABLE IF EXISTS universities__status_migration
            """)

            connection.execute(
                "CREATE TABLE universities__status_migration (" +
                ", ".join(definitions) +
                ")"
            )

            quoted_columns = ", ".join(
                '"' + name.replace('"', '""') + '"'
                for name in column_names
            )

            connection.execute(
                f"""
                INSERT INTO universities__status_migration (
                    {quoted_columns}
                )
                SELECT {quoted_columns}
                FROM universities
                """
            )

            # Only university-level Approved records are migrated.
            # A confirmed send is stronger evidence than a local draft.
            has_activity = connection.execute("""
                SELECT 1
                FROM sqlite_master
                WHERE type = 'table'
                  AND name = 'activity_history'
            """).fetchone()

            has_drafts = connection.execute("""
                SELECT 1
                FROM sqlite_master
                WHERE type = 'table'
                  AND name = 'generated_email_drafts'
            """).fetchone()

            if has_activity:
                sent_condition = """
                    EXISTS (
                        SELECT 1
                        FROM activity_history AS a
                        WHERE a.university_id =
                              universities__status_migration.id
                          AND a.event_type = 'Email Sent'
                          AND a.gmail_message_id IS NOT NULL
                          AND TRIM(a.gmail_message_id) != ''
                    )
                """
            else:
                sent_condition = "0"

            if has_drafts:
                draft_condition = """
                    EXISTS (
                        SELECT 1
                        FROM generated_email_drafts AS d
                        WHERE d.university_id =
                              universities__status_migration.id
                    )
                """
            else:
                draft_condition = "0"

            connection.execute(f"""
                UPDATE universities__status_migration
                SET current_status = CASE
                    WHEN {sent_condition} THEN 'Sent'
                    WHEN {draft_condition} THEN 'Draft Created'
                    ELSE 'Not Contacted'
                END
                WHERE current_status = 'Approved'
            """)

            connection.execute("DROP TABLE universities")

            connection.execute("""
                ALTER TABLE universities__status_migration
                RENAME TO universities
            """)

            for statement in preserved_objects:
                connection.execute(statement)

            violations = connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if violations:
                raise RuntimeError(
                    "Foreign-key validation failed after university "
                    f"status migration: {len(violations)} violation(s)."
                )

            connection.commit()

        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _synchronize_draft_university_statuses(self):
        """
        Reconcile existing generated drafts with university statuses.

        Only changes Not Contacted to Draft Created.
        Never overwrites a university's later status.
        """
        timestamp = local_timestamp()

        with self.connect() as connection:
            universities = connection.execute("""
                SELECT u.id, u.university_name
                FROM universities AS u
                WHERE u.archived_at IS NULL
                AND u.current_status = 'Not Contacted'
                AND EXISTS (
                    SELECT 1
                    FROM generated_email_drafts AS d
                    WHERE d.university_id = u.id
                )
            """).fetchall()

            for university in universities:
                result = connection.execute("""
                    UPDATE universities
                    SET current_status = 'Draft Created',
                        updated_at = ?
                    WHERE id = ?
                    AND archived_at IS NULL
                    AND current_status = 'Not Contacted'
                """, (timestamp, university["id"]))

                if result.rowcount:
                    self._record_event(
                        connection,
                        university["id"],
                        "Status Changed",
                        "Not Contacted",
                        "Draft Created",
                        (
                            f"{university['university_name']}: "
                            "Not Contacted -> Draft Created. "
                            "Existing generated email draft detected."
                        )
                    )

    # ---------------------------------------------------------
    # UNIVERSITY MANAGEMENT
    # ---------------------------------------------------------

    def add_university(
        self,
        name,
        country,
        email,
        current_status="Not Contacted",
        website="",
        host_courses="",
        uet_remaining_courses="",
        tuition_fees=""
    ):
        name = (name or "").strip()
        country = (country or "").strip()
        email = (email or "").strip().lower()
        website = (website or "").strip()
        host_courses = (host_courses or "").strip()
        uet_remaining_courses = (uet_remaining_courses or "").strip()
        tuition_fees = (tuition_fees or "").strip()

        if not name or not country or not email:
            raise ValueError(
                "University name, country, and email are required."
            )

        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError("Enter a valid email address.")

        if current_status not in STATUSES:
            raise ValueError(f"Invalid university status: {current_status}")

        timestamp = local_timestamp()

        with self.connect() as connection:
            cursor = connection.execute("""
                INSERT INTO universities (
                    university_name,
                    country,
                    email,
                    current_status,
                    added_at,
                    updated_at,
                    archived_at,
                    website,
                    host_courses,
                    uet_remaining_courses,
                    tuition_fees
                )
                VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?)
            """, (
                name,
                country,
                email,
                current_status,
                timestamp,
                timestamp,
                website,
                host_courses,
                uet_remaining_courses,
                tuition_fees
            ))

            university_id = cursor.lastrowid

            self._record_event(
                connection,
                university_id,
                "University Added",
                None,
                current_status,
                f"Added {name} to the outreach database."
            )

            return university_id

    def get_universities(self):
        with self.connect() as connection:
            rows = connection.execute("""
                SELECT *
                FROM universities
                WHERE archived_at IS NULL
                ORDER BY added_at DESC, id DESC
            """).fetchall()

            return [dict(row) for row in rows]

    def get_archived_universities(self):
        with self.connect() as connection:
            rows = connection.execute("""
                SELECT *
                FROM universities
                WHERE archived_at IS NOT NULL
                ORDER BY archived_at DESC, id DESC
            """).fetchall()

            return [dict(row) for row in rows]

    def get_university(self, university_id):
        with self.connect() as connection:
            row = connection.execute("""
                SELECT *
                FROM universities
                WHERE id = ?
                  AND archived_at IS NULL
            """, (university_id,)).fetchone()

            return dict(row) if row else None

    def search_universities(self, search_text):
        pattern = f"%{(search_text or '').strip()}%"

        with self.connect() as connection:
            rows = connection.execute("""
                SELECT *
                FROM universities
                WHERE archived_at IS NULL
                  AND (
                    university_name LIKE ?
                    OR country LIKE ?
                    OR email LIKE ?
                    OR website LIKE ?
                    OR host_courses LIKE ?
                    OR uet_remaining_courses LIKE ?
                    OR tuition_fees LIKE ?
                  )
                ORDER BY university_name COLLATE NOCASE
            """, (
                pattern, pattern, pattern, pattern,
                pattern, pattern, pattern
            )).fetchall()

            return [dict(row) for row in rows]

    def update_university(
        self,
        university_id,
        name,
        country,
        email,
        website="",
        current_status=None,
        host_courses="",
        uet_remaining_courses="",
        tuition_fees=""
    ):
        name = (name or "").strip()
        country = (country or "").strip()
        email = (email or "").strip().lower()
        website = (website or "").strip()
        host_courses = (host_courses or "").strip()
        uet_remaining_courses = (uet_remaining_courses or "").strip()
        tuition_fees = (tuition_fees or "").strip()

        if not name or not country or not email:
            raise ValueError(
                "University name, country, and email are required."
            )

        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError("Enter a valid email address.")

        if current_status is not None and current_status not in STATUSES:
            raise ValueError(f"Invalid university status: {current_status}")

        with self.connect() as connection:
            university = connection.execute("""
                SELECT university_name, current_status
                FROM universities
                WHERE id = ? AND archived_at IS NULL
            """, (university_id,)).fetchone()

            if university is None:
                raise ValueError("Active university does not exist.")

            connection.execute("""
                UPDATE universities
                SET university_name = ?,
                    country = ?,
                    email = ?,
                    website = ?,
                    current_status = COALESCE(?, current_status),
                    host_courses = ?,
                    uet_remaining_courses = ?,
                    tuition_fees = ?,
                    updated_at = ?
                WHERE id = ? AND archived_at IS NULL
            """, (
                name,
                country,
                email,
                website,
                current_status,
                host_courses,
                uet_remaining_courses,
                tuition_fees,
                local_timestamp(),
                university_id
            ))

            if (
                current_status is not None
                and university["current_status"] != current_status
            ):
                self._record_event(
                    connection,
                    university_id,
                    "Status Changed",
                    university["current_status"],
                    current_status,
                    (
                        f"{name}: {university['current_status']} "
                        f"-> {current_status}"
                    )
                )

            self._record_event(
                connection,
                university_id,
                "University Updated",
                description=f"Updated university details for {name}."
            )

    def delete_universities_permanently(self, university_ids):
        """Permanently delete universities and dependent local records."""
        ids = list(dict.fromkeys(int(value) for value in university_ids))

        if not ids:
            return []

        placeholders = ",".join("?" for _ in ids)

        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT id, university_name
                FROM universities
                WHERE id IN ({placeholders})
                ORDER BY id
                """,
                ids
            ).fetchall()

            deleted = [dict(row) for row in rows]

            if not deleted:
                return []

            existing_ids = [row["id"] for row in deleted]
            child_placeholders = ",".join(
                "?" for _ in existing_ids
            )

            draft_rows = connection.execute(
                f"""
                SELECT id
                FROM generated_email_drafts
                WHERE university_id IN ({child_placeholders})
                """,
                existing_ids
            ).fetchall()

            draft_ids = [row["id"] for row in draft_rows]

            if draft_ids:
                draft_placeholders = ",".join(
                    "?" for _ in draft_ids
                )

                connection.execute(
                    f"""
                    DELETE FROM gmail_draft_sync
                    WHERE local_draft_id IN ({draft_placeholders})
                    """,
                    draft_ids
                )

                connection.execute(
                    f"""
                    DELETE FROM generated_email_drafts
                    WHERE id IN ({draft_placeholders})
                    """,
                    draft_ids
                )

            connection.execute(
                f"""
                DELETE FROM activity_history
                WHERE university_id IN ({child_placeholders})
                """,
                existing_ids
            )

            connection.execute(
                f"""
                DELETE FROM universities
                WHERE id IN ({child_placeholders})
                """,
                existing_ids
            )

            return deleted

    # ---------------------------------------------------------
    # ARCHIVING / RESTORATION
    # ---------------------------------------------------------

    def archive_universities(self, university_ids):
        ids = list(dict.fromkeys(int(value) for value in university_ids))

        if not ids:
            return []

        timestamp = local_timestamp()
        placeholders = ",".join("?" for _ in ids)

        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT id, university_name
                FROM universities
                WHERE archived_at IS NULL
                  AND id IN ({placeholders})
                """,
                ids
            ).fetchall()

            archived = [dict(row) for row in rows]

            for university in archived:
                connection.execute("""
                    UPDATE universities
                    SET archived_at = ?, updated_at = ?
                    WHERE id = ? AND archived_at IS NULL
                """, (
                    timestamp,
                    timestamp,
                    university["id"]
                ))

                self._record_event(
                    connection,
                    university["id"],
                    "University Archived",
                    description=(
                        f"Archived {university['university_name']} "
                        "from the active university directory."
                    )
                )

            return archived

    def archive_university(self, university_id):
        return bool(self.archive_universities([university_id]))

    def archive_all_universities(self):
        with self.connect() as connection:
            ids = connection.execute("""
                SELECT id
                FROM universities
                WHERE archived_at IS NULL
                ORDER BY id
            """).fetchall()

        return self.archive_universities(
            [row["id"] for row in ids]
        )

    def restore_university(self, university_id):
        with self.connect() as connection:
            row = connection.execute("""
                SELECT university_name
                FROM universities
                WHERE id = ? AND archived_at IS NOT NULL
            """, (university_id,)).fetchone()

            if row is None:
                return False

            connection.execute("""
                UPDATE universities
                SET archived_at = NULL, updated_at = ?
                WHERE id = ?
            """, (
                local_timestamp(),
                university_id
            ))

            self._record_event(
                connection,
                university_id,
                "University Restored",
                description=(
                    f"Restored {row['university_name']} "
                    "to the active university directory."
                )
            )

            return True

    # ---------------------------------------------------------
    # CONFIRMED GMAIL SEND -> UNIVERSITY STATUS
    # ---------------------------------------------------------

    def record_gmail_draft_sent(
        self,
        gmail_draft_id,
        gmail_message_id,
        recipient=""
    ):
        """
        Record a Gmail-confirmed send against exactly one university.

        Association priority:
        1. Existing local Gmail draft synchronization mapping.
        2. Exact recipient-email match against active universities.

        Only Not Contacted and Draft Created can transition to Sent.
        Later statuses are preserved.
        """
        gmail_draft_id = str(gmail_draft_id or "").strip()
        gmail_message_id = str(gmail_message_id or "").strip()
        recipient = str(recipient or "").strip()

        if not gmail_message_id:
            raise ValueError("A confirmed Gmail message ID is required.")

        if not gmail_draft_id and not recipient:
            raise ValueError(
                "A Gmail draft ID or recipient is required."
            )

        from email.utils import getaddresses

        timestamp = local_timestamp()

        with self.connect() as connection:
            duplicate = connection.execute("""
                SELECT id, university_id
                FROM activity_history
                WHERE event_type = 'Email Sent'
                  AND gmail_message_id = ?
            """, (gmail_message_id,)).fetchone()

            if duplicate:
                university = connection.execute("""
                    SELECT university_name, current_status
                    FROM universities
                    WHERE id = ?
                """, (duplicate["university_id"],)).fetchone()

                return {
                    "success": True,
                    "duplicate": True,
                    "university_id": duplicate["university_id"],
                    "university_name": (
                        university["university_name"]
                        if university else None
                    ),
                    "status": (
                        university["current_status"]
                        if university else None
                    ),
                    "reason": "This sent message was already recorded."
                }

            university_id = None
            association_method = None

            if gmail_draft_id:
                mapped_rows = connection.execute("""
                    SELECT DISTINCT
                        d.university_id,
                        u.university_name
                    FROM gmail_draft_sync AS s
                    JOIN generated_email_drafts AS d
                        ON d.id = s.local_draft_id
                    JOIN universities AS u
                        ON u.id = d.university_id
                    WHERE s.gmail_draft_id = ?
                      AND u.archived_at IS NULL
                """, (gmail_draft_id,)).fetchall()

                if len(mapped_rows) == 1:
                    university_id = mapped_rows[0]["university_id"]
                    association_method = "Gmail draft mapping"

                elif len(mapped_rows) > 1:
                    return {
                        "success": False,
                        "reason": (
                            "The Gmail draft is associated with "
                            "multiple universities."
                        )
                    }

            if university_id is None:
                addresses = {
                    address.strip().lower()
                    for _, address in getaddresses([recipient])
                    if address.strip()
                }

                if not addresses:
                    return {
                        "success": False,
                        "reason": "No valid recipient email was found."
                    }

                placeholders = ",".join("?" for _ in addresses)

                matched_rows = connection.execute(
                    f"""
                    SELECT id, university_name, email
                    FROM universities
                    WHERE archived_at IS NULL
                      AND LOWER(TRIM(email)) IN ({placeholders})
                    """,
                    tuple(sorted(addresses))
                ).fetchall()

                if len(matched_rows) != 1:
                    return {
                        "success": False,
                        "reason": (
                            "Recipient matching did not identify "
                            "exactly one active university."
                        ),
                        "matched_universities": len(matched_rows)
                    }

                university_id = matched_rows[0]["id"]
                association_method = "Exact recipient email"

            university = connection.execute("""
                SELECT university_name, current_status
                FROM universities
                WHERE id = ?
                  AND archived_at IS NULL
            """, (university_id,)).fetchone()

            if university is None:
                return {
                    "success": False,
                    "reason": "The associated university is not active."
                }

            previous_status = university["current_status"]

            update_status = previous_status in {
                "Not Contacted",
                "Draft Created",
            }

            if update_status:
                connection.execute("""
                    UPDATE universities
                    SET current_status = 'Sent',
                        updated_at = ?
                    WHERE id = ?
                      AND archived_at IS NULL
                      AND current_status IN (
                          'Not Contacted', 'Draft Created'
                      )
                """, (timestamp, university_id))

                new_status = "Sent"
            else:
                new_status = previous_status

            description = (
                f"Email successfully sent through Gmail to "
                f"{university['university_name']}. "
                f"Association: {association_method}. "
                f"Gmail message ID: {gmail_message_id}."
            )

            if update_status:
                description += (
                    f" Application status changed from "
                    f"{previous_status} to Sent."
                )
            else:
                description += (
                    f" Existing application status "
                    f"({previous_status}) was preserved."
                )

            self._record_event(
                connection,
                university_id,
                "Email Sent",
                previous_status,
                new_status,
                description,
                gmail_message_id
            )

            return {
                "success": True,
                "duplicate": False,
                "university_id": university_id,
                "university_name": university["university_name"],
                "previous_status": previous_status,
                "status": new_status,
                "status_updated": update_status,
                "association_method": association_method,
                "gmail_message_id": gmail_message_id
            }

    # ---------------------------------------------------------
    # INCOMING GMAIL CLASSIFICATION -> UNIVERSITY STATUS
    # ---------------------------------------------------------

    def apply_incoming_gmail_decision(
        self,
        university_id,
        category,
        gmail_message_id,
        explicit_decision=False
    ):
        """
        Apply a classified incoming university email to its status.

        AI classification is not proof that an email was sent.
        Therefore this method never creates Sent or Awaiting Reply.

        An incoming message can move a university from Sent,
        Awaiting Reply, or Replied to Replied.

        Accepted/Declined require explicit_decision=True and a
        matching acceptance/rejection category.

        Existing Accepted/Declined statuses are never overwritten.
        """
        university_id = int(university_id)
        category = str(category or "").strip()
        gmail_message_id = str(gmail_message_id or "").strip()

        if not category:
            raise ValueError("An incoming email category is required.")

        if not gmail_message_id:
            raise ValueError("A Gmail message ID is required.")

        normalized = category.casefold().replace("_", " ").replace("-", " ")
        normalized = " ".join(normalized.split())

        acceptance_categories = {
            "acceptance",
            "accepted",
            "offer",
            "offer of admission",
            "admission offer",
        }

        rejection_categories = {
            "rejection",
            "rejected",
            "declined",
            "unsuccessful",
        }

        is_acceptance = normalized in acceptance_categories
        is_rejection = normalized in rejection_categories

        if is_acceptance and explicit_decision:
            target_status = "Accepted"
        elif is_rejection and explicit_decision:
            target_status = "Declined"
        else:
            target_status = "Replied"

        timestamp = local_timestamp()

        with self.connect() as connection:
            university = connection.execute("""
                SELECT university_name, current_status
                FROM universities
                WHERE id = ?
                  AND archived_at IS NULL
            """, (university_id,)).fetchone()

            if university is None:
                return {
                    "success": False,
                    "updated": False,
                    "reason": "The university does not exist or is archived."
                }

            # Prevent duplicate classification events for the same message.
            duplicate = connection.execute("""
                SELECT id
                FROM activity_history
                WHERE university_id = ?
                  AND gmail_message_id = ?
                  AND event_type = 'Incoming Email Classified'
            """, (
                university_id,
                gmail_message_id
            )).fetchone()

            if duplicate:
                return {
                    "success": True,
                    "updated": False,
                    "duplicate": True,
                    "status": university["current_status"]
                }

            previous_status = university["current_status"]

            # Never regress a final decision.
            if previous_status in {"Accepted", "Declined"}:
                self._record_event(
                    connection,
                    university_id,
                    "Incoming Email Classified",
                    previous_status,
                    previous_status,
                    (
                        f"Incoming email classified as {category}. "
                        "Existing final university status was preserved. "
                        f"Gmail message ID: {gmail_message_id}."
                    ),
                    gmail_message_id
                )

                return {
                    "success": True,
                    "updated": False,
                    "status": previous_status,
                    "reason": "Existing final status was preserved."
                }

            # Do not infer that a message is an application reply if
            # the database has no confirmed sent-outreach status.
            eligible_statuses = {
                "Sent",
                "Awaiting Reply",
                "Replied",
            }

            if previous_status not in eligible_statuses:
                self._record_event(
                    connection,
                    university_id,
                    "Incoming Email Classified",
                    previous_status,
                    previous_status,
                    (
                        f"Incoming email classified as {category}, "
                        "but no confirmed sent-outreach status exists. "
                        "University status was not changed. "
                        f"Gmail message ID: {gmail_message_id}."
                    ),
                    gmail_message_id
                )

                return {
                    "success": True,
                    "updated": False,
                    "status": previous_status,
                    "reason": (
                        "No confirmed sent-outreach status exists."
                    )
                }

            # A final decision is accepted only when the classifier's
            # explicit phrase gate has independently approved it.
            if target_status in {"Accepted", "Declined"}:
                pass
            else:
                target_status = "Replied"

            if previous_status == target_status:
                new_status = previous_status
                updated = False
            else:
                connection.execute("""
                    UPDATE universities
                    SET current_status = ?,
                        last_reply_at = ?,
                        updated_at = ?
                    WHERE id = ?
                      AND archived_at IS NULL
                """, (
                    target_status,
                    timestamp,
                    timestamp,
                    university_id
                ))

                new_status = target_status
                updated = True

            if not updated:
                # Still update the last-reply timestamp for a new message.
                connection.execute("""
                    UPDATE universities
                    SET last_reply_at = ?,
                        updated_at = ?
                    WHERE id = ?
                      AND archived_at IS NULL
                """, (
                    timestamp,
                    timestamp,
                    university_id
                ))

            self._record_event(
                connection,
                university_id,
                "Incoming Email Classified",
                previous_status,
                new_status,
                (
                    f"Incoming university email classified as "
                    f"{category}. "
                    f"University status: {previous_status} -> "
                    f"{new_status}. "
                    f"Gmail message ID: {gmail_message_id}."
                ),
                gmail_message_id
            )

            return {
                "success": True,
                "updated": updated,
                "previous_status": previous_status,
                "status": new_status,
                "category": category,
                "gmail_message_id": gmail_message_id
            }

    # ---------------------------------------------------------
    # STATUS MANAGEMENT
    # ---------------------------------------------------------

    def update_status(self, university_id, new_status, description=None):
        if new_status not in STATUSES:
            raise ValueError(f"Invalid status: {new_status}")

        timestamp = local_timestamp()

        with self.connect() as connection:
            university = connection.execute("""
                SELECT current_status, university_name
                FROM universities
                WHERE id = ? AND archived_at IS NULL
            """, (university_id,)).fetchone()

            if university is None:
                raise ValueError("Active university does not exist.")

            old_status = university["current_status"]

            if old_status == new_status:
                return False

            connection.execute("""
                UPDATE universities
                SET current_status = ?, updated_at = ?
                WHERE id = ?
            """, (
                new_status,
                timestamp,
                university_id
            ))

            self._record_event(
                connection,
                university_id,
                "Status Changed",
                old_status,
                new_status,
                description or (
                    f"{university['university_name']}: "
                    f"{old_status} -> {new_status}"
                )
            )

            return True

    # ---------------------------------------------------------
    # ACTIVITY HISTORY
    # ---------------------------------------------------------

    def _record_event(
        self,
        connection,
        university_id,
        event_type,
        previous_status=None,
        new_status=None,
        description=None,
        gmail_message_id=None
    ):
        connection.execute("""
            INSERT INTO activity_history (
                university_id,
                event_type,
                previous_status,
                new_status,
                description,
                event_timestamp,
                gmail_message_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            university_id,
            event_type,
            previous_status,
            new_status,
            description,
            local_timestamp(),
            gmail_message_id
        ))

    def record_activity(
        self,
        university_id,
        event_type,
        description,
        gmail_message_id=None
    ):
        with self.connect() as connection:
            exists = connection.execute("""
                SELECT id
                FROM universities
                WHERE id = ?
            """, (university_id,)).fetchone()

            if exists is None:
                raise ValueError("University does not exist.")

            if gmail_message_id is not None:
                duplicate = connection.execute("""
                    SELECT id
                    FROM activity_history
                    WHERE university_id = ?
                      AND event_type = ?
                      AND gmail_message_id = ?
                """, (
                    university_id,
                    event_type,
                    gmail_message_id
                )).fetchone()

                if duplicate:
                    return False

            self._record_event(
                connection,
                university_id,
                event_type,
                description=description,
                gmail_message_id=gmail_message_id
            )

            return True

    def get_activity_history(self, university_id=None):
        with self.connect() as connection:
            if university_id is None:
                rows = connection.execute("""
                    SELECT activity_history.*,
                           universities.university_name
                    FROM activity_history
                    JOIN universities
                      ON universities.id = activity_history.university_id
                    ORDER BY activity_history.event_timestamp DESC,
                             activity_history.id DESC
                """).fetchall()
            else:
                rows = connection.execute("""
                    SELECT activity_history.*,
                           universities.university_name
                    FROM activity_history
                    JOIN universities
                      ON universities.id = activity_history.university_id
                    WHERE activity_history.university_id = ?
                    ORDER BY activity_history.event_timestamp DESC,
                             activity_history.id DESC
                """, (university_id,)).fetchall()

            return [dict(row) for row in rows]

    # ---------------------------------------------------------
    # EMAIL TEMPLATE MANAGEMENT
    # ---------------------------------------------------------

    def save_email_template(
        self,
        template_name,
        subject,
        body,
        template_id=None
    ):
        template_name = template_name.strip()
        subject = subject.strip()
        body = body.strip()

        if not template_name or not subject or not body:
            raise ValueError(
                "Template name, subject, and body are required."
            )

        timestamp = local_timestamp()

        with self.connect() as connection:
            if template_id is None:
                cursor = connection.execute("""
                    INSERT INTO email_templates (
                        template_name,
                        subject,
                        body,
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    template_name,
                    subject,
                    body,
                    timestamp,
                    timestamp
                ))

                return cursor.lastrowid

            result = connection.execute("""
                UPDATE email_templates
                SET template_name = ?,
                    subject = ?,
                    body = ?,
                    updated_at = ?
                WHERE id = ?
            """, (
                template_name,
                subject,
                body,
                timestamp,
                template_id
            ))

            if result.rowcount == 0:
                raise ValueError("Email template does not exist.")

            return template_id

    def get_email_templates(self):
        with self.connect() as connection:
            rows = connection.execute("""
                SELECT *
                FROM email_templates
                ORDER BY updated_at DESC, id DESC
            """).fetchall()

            return [dict(row) for row in rows]

    def get_email_template(self, template_id):
        with self.connect() as connection:
            row = connection.execute("""
                SELECT *
                FROM email_templates
                WHERE id = ?
            """, (template_id,)).fetchone()

            return dict(row) if row else None

    def delete_email_templates(self, template_ids):
        ids = list(dict.fromkeys(int(value) for value in template_ids))

        if not ids:
            return []

        placeholders = ",".join("?" for _ in ids)

        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT id, template_name
                FROM email_templates
                WHERE id IN ({placeholders})
                ORDER BY id
                """,
                ids
            ).fetchall()

            deleted = [dict(row) for row in rows]

            if deleted:
                connection.execute(
                    f"""
                    DELETE FROM email_templates
                    WHERE id IN ({placeholders})
                    """,
                    ids
                )

            return deleted

    # ---------------------------------------------------------
    # OUTREACH CAMPAIGNS
    # ---------------------------------------------------------

    def create_campaign(
        self,
        campaign_name,
        master_subject=None,
        master_body=None,
        template_id=None
    ):
        campaign_name = campaign_name.strip()

        if not campaign_name:
            raise ValueError("Campaign name is required.")

        template_name_snapshot = None

        with self.connect() as connection:
            if template_id is not None:
                template = connection.execute("""
                    SELECT template_name, subject, body
                    FROM email_templates
                    WHERE id = ?
                """, (template_id,)).fetchone()

                if template is None:
                    raise ValueError(
                        "Selected email template does not exist."
                    )

                master_subject = template["subject"]
                master_body = template["body"]
                template_name_snapshot = template["template_name"]

            if (
                not isinstance(master_subject, str)
                or not master_subject.strip()
            ):
                raise ValueError("Master email subject is required.")

            if (
                not isinstance(master_body, str)
                or not master_body.strip()
            ):
                raise ValueError("Master email body is required.")

            timestamp = local_timestamp()

            cursor = connection.execute("""
                INSERT INTO outreach_campaigns (
                    campaign_name,
                    master_subject,
                    master_body,
                    status,
                    created_at,
                    updated_at,
                    template_id,
                    template_name_snapshot
                )
                VALUES (?, ?, ?, 'Draft', ?, ?, ?, ?)
            """, (
                campaign_name,
                master_subject.strip(),
                master_body.strip(),
                timestamp,
                timestamp,
                template_id,
                template_name_snapshot
            ))

            return cursor.lastrowid

    def get_campaigns(self, include_archived=False):
        with self.connect() as connection:
            if include_archived:
                rows = connection.execute("""
                    SELECT *
                    FROM outreach_campaigns
                    ORDER BY created_at DESC, id DESC
                """).fetchall()
            else:
                rows = connection.execute("""
                    SELECT *
                    FROM outreach_campaigns
                    WHERE status != 'Archived'
                    ORDER BY created_at DESC, id DESC
                """).fetchall()

            return [dict(row) for row in rows]

    def get_campaign(self, campaign_id):
        with self.connect() as connection:
            row = connection.execute("""
                SELECT *
                FROM outreach_campaigns
                WHERE id = ?
            """, (campaign_id,)).fetchone()

            return dict(row) if row else None

    def update_campaign(
        self,
        campaign_id,
        campaign_name,
        master_subject,
        master_body
    ):
        campaign_name = campaign_name.strip()
        master_subject = master_subject.strip()
        master_body = master_body.strip()

        if not campaign_name or not master_subject or not master_body:
            raise ValueError(
                "Campaign name, subject, and body are required."
            )

        with self.connect() as connection:
            campaign = connection.execute("""
                SELECT id
                FROM outreach_campaigns
                WHERE id = ? AND status != 'Archived'
            """, (campaign_id,)).fetchone()

            if campaign is None:
                raise ValueError("Campaign does not exist.")

            connection.execute("""
                UPDATE outreach_campaigns
                SET campaign_name = ?,
                    master_subject = ?,
                    master_body = ?,
                    updated_at = ?
                WHERE id = ?
            """, (
                campaign_name,
                master_subject,
                master_body,
                local_timestamp(),
                campaign_id
            ))

    def update_campaign_status(self, campaign_id, new_status):
        if new_status not in CAMPAIGN_STATUSES:
            raise ValueError(f"Invalid campaign status: {new_status}")

        with self.connect() as connection:
            result = connection.execute("""
                UPDATE outreach_campaigns
                SET status = ?, updated_at = ?
                WHERE id = ?
            """, (
                new_status,
                local_timestamp(),
                campaign_id
            ))

            if result.rowcount == 0:
                raise ValueError("Campaign does not exist.")

            return True

    # ---------------------------------------------------------
    # GENERATED EMAIL DRAFTS
    # ---------------------------------------------------------

    @staticmethod
    def _validate_draft(draft):
        try:
            university_id = int(draft["university_id"])
            recipient_email = draft["recipient_email"].strip().lower()
            subject = draft["subject"].strip()
            body = draft["body"].strip()
        except (KeyError, TypeError, ValueError, AttributeError):
            raise ValueError(
                "Each draft requires a valid university ID, "
                "recipient email, subject, and body."
            )

        if not recipient_email or not subject or not body:
            raise ValueError(
                "Recipient, subject, and body are required."
            )

        if (
            "@" not in recipient_email
            or "." not in recipient_email.split("@")[-1]
        ):
            raise ValueError(
                f"Invalid recipient email: {recipient_email}"
            )

        return {
            "university_id": university_id,
            "recipient_email": recipient_email,
            "subject": subject,
            "body": body
        }

    def create_generated_email_draft(
        self,
        campaign_id,
        draft,
        generation_method="Ollama"
    ):
        created = self.create_generated_email_drafts(
            campaign_id,
            [draft],
            generation_method=generation_method
        )

        return created[0]


    def create_generated_email_drafts(
        self,
        campaign_id,
        drafts,
        generation_method="Local Processing"
    ):
        if not drafts:
            raise ValueError("No email drafts were provided.")

        if (
            not isinstance(generation_method, str)
            or not generation_method.strip()
        ):
            raise ValueError("Generation method is required.")

        validated_drafts = [
            self._validate_draft(draft) for draft in drafts
        ]

        timestamp = local_timestamp()
        created_ids = []

        with self.connect() as connection:
            campaign = connection.execute("""
                SELECT id, status
                FROM outreach_campaigns
                WHERE id = ? AND status != 'Archived'
            """, (campaign_id,)).fetchone()

            if campaign is None:
                raise ValueError("Active campaign does not exist.")

            for draft in validated_drafts:
                university = connection.execute("""
                    SELECT university_name, current_status
                    FROM universities
                    WHERE id = ? AND archived_at IS NULL
                """, (draft["university_id"],)).fetchone()

                if university is None:
                    raise ValueError(
                        f"Active university {draft['university_id']} "
                        "does not exist."
                    )

                cursor = connection.execute("""
                    INSERT INTO generated_email_drafts (
                        campaign_id,
                        university_id,
                        recipient_email,
                        subject,
                        body,
                        review_status,
                        generation_method,
                        approved_at,
                        created_at,
                        updated_at
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, 'Pending Review',
                        ?, NULL, ?, ?
                    )
                """, (
                    campaign_id,
                    draft["university_id"],
                    draft["recipient_email"],
                    draft["subject"],
                    draft["body"],
                    generation_method.strip(),
                    timestamp,
                    timestamp
                ))

                draft_id = cursor.lastrowid
                created_ids.append(draft_id)

                connection.execute("""
                    INSERT INTO gmail_draft_sync (
                        local_draft_id,
                        gmail_draft_id,
                        sync_status,
                        created_at,
                        updated_at
                    )
                    VALUES (?, NULL, 'Local Only', ?, ?)
                """, (
                    draft_id,
                    timestamp,
                    timestamp
                ))

                university_name = university["university_name"]
                previous_status = university["current_status"]

                # Move the university into Draft Created only when
                # it has not already progressed beyond Not Contacted.
                if previous_status == "Not Contacted":
                    connection.execute("""
                        UPDATE universities
                        SET current_status = 'Draft Created',
                            updated_at = ?
                        WHERE id = ?
                        AND archived_at IS NULL
                        AND current_status = 'Not Contacted'
                    """, (
                        timestamp,
                        draft["university_id"]
                    ))

                    self._record_event(
                        connection,
                        draft["university_id"],
                        "Status Changed",
                        "Not Contacted",
                        "Draft Created",
                        (
                            f"{university_name}: Not Contacted -> "
                            "Draft Created. An email draft was generated."
                        )
                    )

                self._record_event(
                    connection,
                    draft["university_id"],
                    "Email Draft Generated",
                    description=(
                        f"Generated email draft {draft_id} for "
                        f"{university_name} in campaign {campaign_id}. "
                        "Saved locally; not synchronized with Gmail."
                    )
                )

            connection.execute("""
                UPDATE outreach_campaigns
                SET status = 'Generated', updated_at = ?
                WHERE id = ?
            """, (timestamp, campaign_id))

        return created_ids


    def get_generated_email_drafts(
        self,
        campaign_id=None,
        university_id=None,
        review_status=None
    ):
        if (
            review_status is not None
            and review_status not in DRAFT_REVIEW_STATUSES
        ):
            raise ValueError(
                f"Invalid review status: {review_status}"
            )

        conditions = []
        parameters = []

        if campaign_id is not None:
            conditions.append("d.campaign_id = ?")
            parameters.append(int(campaign_id))

        if university_id is not None:
            conditions.append("d.university_id = ?")
            parameters.append(int(university_id))

        if review_status is not None:
            conditions.append("d.review_status = ?")
            parameters.append(review_status)

        where_clause = (
            "WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        with self.connect() as connection:
            rows = connection.execute(
                f"""
                SELECT d.*,
                       u.university_name,
                       u.country,
                       s.gmail_draft_id,
                       s.sync_status,
                       s.last_synced_at,
                       s.error_message AS gmail_error
                FROM generated_email_drafts AS d
                JOIN universities AS u
                    ON u.id = d.university_id
                LEFT JOIN gmail_draft_sync AS s
                    ON s.local_draft_id = d.id
                {where_clause}
                ORDER BY d.created_at DESC, d.id DESC
                """,
                parameters
            ).fetchall()

            return [dict(row) for row in rows]

    def get_generated_email_draft(self, draft_id):
        with self.connect() as connection:
            row = connection.execute("""
                SELECT d.*,
                       u.university_name,
                       u.country,
                       s.gmail_draft_id,
                       s.sync_status,
                       s.last_synced_at,
                       s.error_message AS gmail_error
                FROM generated_email_drafts AS d
                JOIN universities AS u
                    ON u.id = d.university_id
                LEFT JOIN gmail_draft_sync AS s
                    ON s.local_draft_id = d.id
                WHERE d.id = ?
            """, (draft_id,)).fetchone()

            return dict(row) if row else None

    def update_generated_email_draft(
        self,
        draft_id,
        recipient_email,
        subject,
        body
    ):
        recipient_email = recipient_email.strip().lower()
        subject = subject.strip()
        body = body.strip()

        if not recipient_email or not subject or not body:
            raise ValueError(
                "Recipient, subject, and body are required."
            )

        if (
            "@" not in recipient_email
            or "." not in recipient_email.split("@")[-1]
        ):
            raise ValueError(
                "Enter a valid recipient email address."
            )

        timestamp = local_timestamp()

        with self.connect() as connection:
            draft = connection.execute("""
                SELECT university_id
                FROM generated_email_drafts
                WHERE id = ?
            """, (draft_id,)).fetchone()

            if draft is None:
                raise ValueError(
                    "Generated email draft does not exist."
                )

            connection.execute("""
                UPDATE generated_email_drafts
                SET recipient_email = ?,
                    subject = ?,
                    body = ?,
                    review_status = 'Pending Review',
                    approved_at = NULL,
                    updated_at = ?
                WHERE id = ?
            """, (
                recipient_email,
                subject,
                body,
                timestamp,
                draft_id
            ))

            sync = connection.execute("""
                SELECT gmail_draft_id, sync_status
                FROM gmail_draft_sync
                WHERE local_draft_id = ?
            """, (draft_id,)).fetchone()

            if sync is not None:
                new_status = (
                    "Pending Update"
                    if sync["gmail_draft_id"]
                    else "Local Only"
                )

                connection.execute("""
                    UPDATE gmail_draft_sync
                    SET sync_status = ?,
                        error_message = NULL,
                        updated_at = ?
                    WHERE local_draft_id = ?
                """, (
                    new_status,
                    timestamp,
                    draft_id
                ))

            self._record_event(
                connection,
                draft["university_id"],
                "Email Draft Edited",
                description=f"Edited local email draft {draft_id}."
            )

        return True

    # ---------------------------------------------------------
    # GENERATED DRAFT REVIEW
    # ---------------------------------------------------------

    def approve_generated_email_draft(self, draft_id):
        timestamp = local_timestamp()

        with self.connect() as connection:
            draft = connection.execute("""
                SELECT d.university_id,
                       d.review_status,
                       d.recipient_email,
                       d.subject,
                       d.body,
                       u.university_name,
                       u.archived_at
                FROM generated_email_drafts AS d
                JOIN universities AS u
                    ON u.id = d.university_id
                WHERE d.id = ?
            """, (draft_id,)).fetchone()

            if draft is None:
                raise ValueError(
                    "Generated email draft does not exist."
                )

            if draft["archived_at"] is not None:
                raise ValueError(
                    "Cannot approve a draft for an archived university."
                )

            if not all((
                draft["recipient_email"].strip(),
                draft["subject"].strip(),
                draft["body"].strip()
            )):
                raise ValueError(
                    "Cannot approve an incomplete email draft."
                )

            if draft["review_status"] == "Approved":
                return False

            connection.execute("""
                UPDATE generated_email_drafts
                SET review_status = 'Approved',
                    approved_at = ?,
                    updated_at = ?
                WHERE id = ?
            """, (
                timestamp,
                timestamp,
                draft_id
            ))

            self._record_event(
                connection,
                draft["university_id"],
                "Email Draft Approved",
                description=(
                    f"Approved email draft {draft_id} "
                    f"for {draft['university_name']}."
                )
            )

            return True

    def reject_generated_email_draft(self, draft_id):
        timestamp = local_timestamp()

        with self.connect() as connection:
            draft = connection.execute("""
                SELECT university_id, review_status
                FROM generated_email_drafts
                WHERE id = ?
            """, (draft_id,)).fetchone()

            if draft is None:
                raise ValueError(
                    "Generated email draft does not exist."
                )

            if draft["review_status"] == "Rejected":
                return False

            connection.execute("""
                UPDATE generated_email_drafts
                SET review_status = 'Rejected',
                    approved_at = NULL,
                    updated_at = ?
                WHERE id = ?
            """, (
                timestamp,
                draft_id
            ))

            self._record_event(
                connection,
                draft["university_id"],
                "Email Draft Rejected",
                description=f"Rejected email draft {draft_id}."
            )

            return True

    def get_campaign_draft_statistics(self, campaign_id):
        with self.connect() as connection:
            campaign = connection.execute("""
                SELECT id
                FROM outreach_campaigns
                WHERE id = ?
            """, (campaign_id,)).fetchone()

            if campaign is None:
                raise ValueError("Campaign does not exist.")

            rows = connection.execute("""
                SELECT review_status, COUNT(*) AS total
                FROM generated_email_drafts
                WHERE campaign_id = ?
                GROUP BY review_status
            """, (campaign_id,)).fetchall()

            counts = {
                status: 0
                for status in DRAFT_REVIEW_STATUSES
            }

            for row in rows:
                counts[row["review_status"]] = row["total"]

            counts["total"] = sum(counts.values())

            return counts

    # ---------------------------------------------------------
    # GMAIL DRAFT SYNCHRONIZATION METADATA
    # ---------------------------------------------------------

    def update_gmail_draft_sync(
        self,
        local_draft_id,
        sync_status,
        gmail_draft_id=None,
        error_message=None
    ):
        if sync_status not in GMAIL_DRAFT_SYNC_STATUSES:
            raise ValueError(
                f"Invalid Gmail synchronization status: {sync_status}"
            )

        timestamp = local_timestamp()

        if gmail_draft_id is not None:
            gmail_draft_id = gmail_draft_id.strip()

            if not gmail_draft_id:
                raise ValueError("Gmail draft ID cannot be empty.")

        with self.connect() as connection:
            draft = connection.execute("""
                SELECT id
                FROM generated_email_drafts
                WHERE id = ?
            """, (local_draft_id,)).fetchone()

            if draft is None:
                raise ValueError(
                    "Local email draft does not exist."
                )

            existing = connection.execute("""
                SELECT gmail_draft_id
                FROM gmail_draft_sync
                WHERE local_draft_id = ?
            """, (local_draft_id,)).fetchone()

            effective_gmail_id = (
                gmail_draft_id
                if gmail_draft_id is not None
                else (
                    existing["gmail_draft_id"]
                    if existing else None
                )
            )

            if sync_status == "Synced" and not effective_gmail_id:
                raise ValueError(
                    "A Gmail draft ID is required for synced drafts."
                )

            last_synced_at = (
                timestamp if sync_status == "Synced" else None
            )

            if existing is None:
                connection.execute("""
                    INSERT INTO gmail_draft_sync (
                        local_draft_id,
                        gmail_draft_id,
                        sync_status,
                        last_synced_at,
                        error_message,
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    local_draft_id,
                    effective_gmail_id,
                    sync_status,
                    last_synced_at,
                    error_message,
                    timestamp,
                    timestamp
                ))
            else:
                connection.execute("""
                    UPDATE gmail_draft_sync
                    SET gmail_draft_id = ?,
                        sync_status = ?,
                        last_synced_at = COALESCE(
                            ?, last_synced_at
                        ),
                        error_message = ?,
                        updated_at = ?
                    WHERE local_draft_id = ?
                """, (
                    effective_gmail_id,
                    sync_status,
                    last_synced_at,
                    error_message,
                    timestamp,
                    local_draft_id
                ))

        return True

    def get_gmail_draft_sync(self, local_draft_id):
        with self.connect() as connection:
            row = connection.execute("""
                SELECT *
                FROM gmail_draft_sync
                WHERE local_draft_id = ?
            """, (local_draft_id,)).fetchone()

            return dict(row) if row else None

    def get_pending_gmail_draft_syncs(self):
        with self.connect() as connection:
            rows = connection.execute("""
                SELECT s.*,
                       d.campaign_id,
                       d.university_id,
                       d.recipient_email,
                       d.subject,
                       d.body,
                       d.review_status
                FROM gmail_draft_sync AS s
                JOIN generated_email_drafts AS d
                  ON d.id = s.local_draft_id
                WHERE s.sync_status IN (
                    'Pending Create', 'Pending Update', 'Failed'
                )
                ORDER BY s.updated_at ASC, s.id ASC
            """).fetchall()

            return [dict(row) for row in rows]

    # ---------------------------------------------------------
    # DASHBOARD STATISTICS
    # ---------------------------------------------------------

    def get_dashboard_statistics(self):
        with self.connect() as connection:
            total = connection.execute("""
                SELECT COUNT(*)
                FROM universities
                WHERE archived_at IS NULL
            """).fetchone()[0]

            status_rows = connection.execute("""
                SELECT current_status, COUNT(*) AS total
                FROM universities
                WHERE archived_at IS NULL
                GROUP BY current_status
            """).fetchall()

            status_counts = {
                status: 0
                for status in STATUSES
            }

            for row in status_rows:
                status = row["current_status"]

                # Ignore any unexpected legacy value rather than crashing
                # the dashboard. The migration should remove Approved.
                if status in status_counts:
                    status_counts[status] = row["total"]

            return {
                "total_universities": total,
                "drafts_created": status_counts["Draft Created"],
                "sent": status_counts["Sent"],
                "accepted": status_counts["Accepted"],
                "declined": status_counts["Declined"],
                "status_counts": status_counts,
            }

    # ---------------------------------------------------------
    # GMAIL ACCOUNT IDENTIFIERS
    # ---------------------------------------------------------

    def save_gmail_identifiers(
        self,
        university_id,
        message_id,
        thread_id
    ):
        with self.connect() as connection:
            result = connection.execute("""
                UPDATE universities
                SET gmail_message_id = ?,
                    gmail_thread_id = ?
                WHERE id = ? AND archived_at IS NULL
            """, (
                message_id,
                thread_id,
                university_id
            ))

            if result.rowcount == 0:
                raise ValueError("Active university does not exist.")

    def update_gmail_sync(self, connected_email, history_id=None):
        with self.connect() as connection:
            connection.execute("""
                UPDATE gmail_sync
                SET connected_email = ?,
                    last_sync_at = ?,
                    history_id = ?
                WHERE id = 1
            """, (
                connected_email,
                local_timestamp(),
                history_id
            ))

    def get_gmail_sync(self):
        with self.connect() as connection:
            row = connection.execute("""
                SELECT *
                FROM gmail_sync
                WHERE id = 1
            """).fetchone()

            return dict(row) if row else None
