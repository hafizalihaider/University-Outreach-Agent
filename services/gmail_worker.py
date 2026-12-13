
"""Background Gmail operations for University Outreach Agent."""

from __future__ import annotations

import base64
from email.message import EmailMessage
from typing import Any

from PySide6.QtCore import QThread, Signal

from database import Database
from services.gmail_client import GmailClient
from services.ollama_client import OllamaClient
from services.university_email_filter import (
    classify_incoming_message,
    has_explicit_admission_decision,
)
from services.university_gmail_sync import retrieve_university_messages
from services.university_message_store import UniversityMessageStore


class GmailWorker(QThread):
    """Run one serialized Gmail operation outside the GUI thread."""

    operation_succeeded = Signal(str, object)
    operation_failed = Signal(str, str)

    SUPPORTED_OPERATIONS = (
        "list_drafts",
        "get_draft",
        "create_draft",
        "delete_draft",
        "send_draft",
        "count_drafts",
        "sync_university_messages",
        "trash_message",
        "trash_messages",
    )

    def __init__(
        self,
        operation: str,
        arguments: dict[str, Any] | None = None,
        parent=None,
        database: Database | None = None,
    ):
        super().__init__(parent)

        self.operation = str(operation or "").strip()
        self.arguments = arguments if arguments is not None else {}

        self.database = database or Database()
        self.gmail_client = GmailClient()
        self.store = UniversityMessageStore(self.database)

    def run(self):
        try:
            self._validate_arguments()

            handler = getattr(
                self,
                f"_{self.operation}",
                None,
            )

            if handler is None:
                raise ValueError(
                    f"Unsupported Gmail operation: {self.operation}"
                )

            result = handler(self.arguments)

            self.operation_succeeded.emit(
                self.operation,
                result,
            )

        except Exception as error:
            self.operation_failed.emit(
                self.operation,
                f"{type(error).__name__}: {error}",
            )

    # ---------------------------------------------------------
    # VALIDATION AND SHARED HELPERS
    # ---------------------------------------------------------

    def _validate_arguments(self):
        if self.operation not in self.SUPPORTED_OPERATIONS:
            raise ValueError(
                f"Unsupported Gmail operation: {self.operation}"
            )

        if not isinstance(self.arguments, dict):
            raise TypeError(
                "Gmail worker arguments must be a dictionary."
            )

    def _service(self):
        """Return the authenticated Gmail API v1 service."""

        service = self.gmail_client._get_service()

        if service is None:
            raise RuntimeError(
                "Gmail API service could not be initialized."
            )

        return service

    @staticmethod
    def _required_text(arguments, key):
        value = str(arguments.get(key) or "").strip()

        if not value:
            raise ValueError(
                f"The '{key}' argument is required."
            )

        return value

    @staticmethod
    def _format_draft(full_draft: dict[str, Any]) -> dict[str, Any]:
        """Convert a Gmail draft resource into the Draft Emails data format."""

        from services.university_gmail_sync import _format_message

        draft_id = str(full_draft.get("id") or "")
        message = full_draft.get("message") or {}

        if not draft_id or not isinstance(message, dict):
            raise ValueError(
                "Gmail returned an invalid draft resource."
            )

        formatted = _format_message(
            message,
            "draft",
            draft_id=draft_id,
        )

        internal_date = formatted.get("internal_date") or ""

        date_value = (
            formatted.get("date_header")
            or internal_date
            or "—"
        )

        return {
            "id": draft_id,
            "message_id": formatted.get("gmail_message_id", ""),
            "thread_id": formatted.get("gmail_thread_id", ""),
            "to": formatted.get("to", ""),
            "cc": formatted.get("cc", ""),
            "bcc": formatted.get("bcc", ""),
            "from": formatted.get("from", ""),
            "subject": formatted.get("subject") or "(No subject)",
            "body": formatted.get("body", ""),
            "html_body": formatted.get("html_body", ""),
            "snippet": formatted.get("snippet", ""),
            "date": date_value,
            "created_at": date_value,
            "internal_date": internal_date,
            "headers": formatted.get("headers", {}),
        }

    def _load_full_draft(self, draft_id: str) -> dict[str, Any]:
        result = (
            self._service()
            .users()
            .drafts()
            .get(
                userId="me",
                id=draft_id,
                format="full",
            )
            .execute()
        )

        if not isinstance(result, dict):
            raise RuntimeError(
                "Gmail returned an invalid draft response."
            )

        return self._format_draft(result)

    def _delete_local_message(self, gmail_message_id: str) -> None:
        """Remove a local message after Gmail confirms the operation."""

        message_id = str(gmail_message_id or "").strip()

        if not message_id:
            return

        with self.database.connect() as connection:
            connection.execute(
                """
                DELETE FROM gmail_messages
                WHERE gmail_message_id = ?
                """,
                (message_id,),
            )

    def _delete_local_draft(
        self,
        draft_id: str,
        message_id: str = "",
    ) -> None:
        """Remove a local draft after Gmail confirms deletion or sending."""

        draft_id = str(draft_id or "").strip()
        message_id = str(message_id or "").strip()

        if not draft_id and not message_id:
            return

        with self.database.connect() as connection:

            if draft_id and message_id:
                connection.execute(
                    """
                    DELETE FROM gmail_messages
                    WHERE direction = 'draft'
                    AND (
                        gmail_draft_id = ?
                        OR gmail_message_id = ?
                    )
                    """,
                    (draft_id, message_id),
                )

            elif draft_id:
                connection.execute(
                    """
                    DELETE FROM gmail_messages
                    WHERE direction = 'draft'
                    AND gmail_draft_id = ?
                    """,
                    (draft_id,),
                )

            else:
                connection.execute(
                    """
                    DELETE FROM gmail_messages
                    WHERE direction = 'draft'
                    AND gmail_message_id = ?
                    """,
                    (message_id,),
                )

    @staticmethod
    def _encode_raw_email(
        to: str,
        subject: str,
        body: str,
        cc: str = "",
        bcc: str = "",
    ) -> str:

        message = EmailMessage()

        message["To"] = to

        if cc:
            message["Cc"] = cc

        if bcc:
            message["Bcc"] = bcc

        message["Subject"] = subject
        message.set_content(body)

        return (
            base64.urlsafe_b64encode(message.as_bytes())
            .decode("ascii")
            .rstrip("=")
        )

    # ---------------------------------------------------------
    # DRAFT OPERATIONS
    # ---------------------------------------------------------

    def _list_drafts(self, arguments):

        maximum = arguments.get("max_results", 100)

        try:
            maximum = int(maximum)
        except (TypeError, ValueError):
            raise ValueError(
                "max_results must be a positive integer."
            )

        if maximum < 1:
            raise ValueError(
                "max_results must be a positive integer."
            )

        maximum = min(maximum, 500)

        response = (
            self._service()
            .users()
            .drafts()
            .list(
                userId="me",
                maxResults=maximum,
            )
            .execute()
        )

        draft_refs = response.get("drafts", []) or []
        drafts = []

        for item in draft_refs:

            draft_id = str(item.get("id") or "").strip()

            if not draft_id:
                continue

            try:
                drafts.append(
                    self._load_full_draft(draft_id)
                )

            except Exception:
                message = item.get("message") or {}

                drafts.append({
                    "id": draft_id,
                    "message_id": str(message.get("id") or ""),
                    "thread_id": str(message.get("threadId") or ""),
                    "to": "",
                    "subject": "(Draft details unavailable)",
                    "body": "",
                    "snippet": "",
                    "date": "—",
                    "created_at": "—",
                })

        return drafts

    def _get_draft(self, arguments):

        draft_id = self._required_text(
            arguments,
            "draft_id",
        )

        return self._load_full_draft(draft_id)

    def _create_draft(self, arguments):

        recipient = self._required_text(
            arguments,
            "to",
        )

        subject = str(
            arguments.get("subject") or ""
        ).strip()

        body = str(
            arguments.get("body") or ""
        )

        if not body.strip():
            raise ValueError(
                "The email body cannot be empty."
            )

        raw = self._encode_raw_email(
            to=recipient,
            subject=subject,
            body=body,
            cc=str(arguments.get("cc") or "").strip(),
            bcc=str(arguments.get("bcc") or "").strip(),
        )

        result = (
            self._service()
            .users()
            .drafts()
            .create(
                userId="me",
                body={
                    "message": {
                        "raw": raw,
                    }
                },
            )
            .execute()
        )

        return result

    def _delete_draft(self, arguments):

        draft_id = self._required_text(
            arguments,
            "draft_id",
        )

        self._service().users().drafts().delete(
            userId="me",
            id=draft_id,
        ).execute()

        self._delete_local_draft(draft_id)

        return {
            "draft_id": draft_id,
            "deleted": True,
        }

    def _send_draft(self, arguments):

        draft_id = self._required_text(
            arguments,
            "draft_id",
        )

        result = (
            self._service()
            .users()
            .drafts()
            .send(
                userId="me",
                body={
                    "id": draft_id,
                },
            )
            .execute()
        )

        message_id = str(
            result.get("id") or ""
        ).strip()

        if not message_id:
            raise RuntimeError(
                "Gmail returned no sent message ID. "
                "Verify the Sent folder before attempting another send."
            )

        self._delete_local_draft(draft_id)

        return {
            "success": True,
            "draft_id": draft_id,
            "message_id": message_id,
            "thread_id": str(
                result.get("threadId") or ""
            ),
        }

    def _count_drafts(self, arguments):

        total = 0
        page_token = None
        service = self._service()

        while True:

            request_args = {
                "userId": "me",
                "maxResults": 500,
            }

            if page_token:
                request_args["pageToken"] = page_token

            response = (
                service.users()
                .drafts()
                .list(**request_args)
                .execute()
            )

            total += len(
                response.get("drafts", []) or []
            )

            page_token = response.get("nextPageToken")

            if not page_token:
                break

        return total

    # ---------------------------------------------------------
    # UNIVERSITY MESSAGE SYNCHRONIZATION AND CLASSIFICATION
    # ---------------------------------------------------------

    def _sync_university_messages(self, arguments):
        """Retrieve Gmail messages, store them, then classify pending replies.

        Gmail retrieval/storage is the primary operation. Ollama classification
        is best-effort: a local model outage must not turn a successful Gmail
        synchronization into a failed operation.
        """
        maximum = arguments.get(
            "max_results_per_query",
            500,
        )

        try:
            maximum = int(maximum)
        except (TypeError, ValueError):
            raise ValueError(
                "max_results_per_query must be a positive integer."
            )

        if maximum < 1:
            raise ValueError(
                "max_results_per_query must be a positive integer."
            )

        university_rows = self.database.get_universities()

        if not isinstance(university_rows, list):
            raise TypeError(
                "Database.get_universities() must return "
                "a list of university records."
            )

        verified_messages = retrieve_university_messages(
            self._service(),
            university_rows,
            max_results_per_query=maximum,
        )

        # Persist Gmail evidence before attempting AI inference.
        self.store.save_messages(verified_messages)

        classification_summary = {
            "classified": 0,
            "failed": 0,
            "skipped": 0,
        }

        try:
            classification_summary = (
                self._classify_pending_incoming_messages()
            )

        except Exception as error:
            # Keep the Gmail sync successful. Pending records remain in the
            # database and can be retried during the next scheduled sync.
            print(
                "Incoming email classification unavailable: "
                f"{type(error).__name__}: {error}"
            )

        return {
            "messages": verified_messages,
            "classification": classification_summary,
        }

    def _classify_pending_incoming_messages(self):
        """Classify only new or materially changed incoming messages.

        The store's pending query must return incoming messages whose current
        content hash has not yet been classified, plus their associated
        university IDs. Existing manual classifications are excluded by the
        store. A message is marked classified only after a successful model
        response and a successful conditional database update.
        """
        pending = self.store.get_pending_incoming_classifications()

        if not pending:
            return {
                "classified": 0,
                "failed": 0,
                "skipped": 0,
            }

        # One client per sync operation; never construct one per email.
        ollama_client = OllamaClient()

        classified = 0
        failed = 0
        skipped = 0

        for message in pending:
            message_id = str(
                message.get("gmail_message_id") or ""
            ).strip()

            if not message_id:
                skipped += 1
                continue

            subject = str(message.get("subject") or "")
            body = str(
                message.get("body") or message.get("snippet") or ""
            )

            try:
                result = classify_incoming_message(
                    ollama_client,
                    subject,
                    body,
                )

                if not isinstance(result, dict):
                    raise TypeError(
                        "Classifier returned an invalid result."
                    )

                category = str(
                    result.get("category") or "Unclear"
                ).strip()

                confidence = result.get("confidence", 0.0)
                rationale = str(
                    result.get("rationale") or ""
                ).strip()

                # Persist only if the content has not changed since it was
                # selected for classification and no manual label exists.
                saved = self.store.save_ai_classification(
                    gmail_message_id=message_id,
                    category=category,
                    confidence=confidence,
                    rationale=rationale,
                    direction="incoming",
                )

                if not saved:
                    skipped += 1
                    continue

                classified += 1

                # AI labels are not automatically treated as final decisions.
                # Only explicit acceptance/rejection language can advance
                # a university to Accepted or Declined.
                explicit_decision = (
                    has_explicit_admission_decision(
                        subject,
                        body,
                        category,
                    )
                )

                university_ids = message.get(
                    "university_ids", []
                )

                if isinstance(university_ids, str):
                    university_ids = [
                        value.strip()
                        for value in university_ids.split(",")
                        if value.strip()
                    ]

                if not isinstance(university_ids, (list, tuple, set)):
                    university_ids = []

                for university_id in university_ids:
                    try:
                        university_id = int(university_id)
                    except (TypeError, ValueError):
                        continue

                    self.database.apply_incoming_gmail_decision(
                        university_id=university_id,
                        category=category,
                        gmail_message_id=message_id,
                        explicit_decision=explicit_decision,
                    )

            except Exception as error:
                failed += 1
                print(
                    "Incoming email classification failed "
                    f"for {message_id}: "
                    f"{type(error).__name__}: {error}"
                )

        return {
            "classified": classified,
            "failed": failed,
            "skipped": skipped,
        }

    # ---------------------------------------------------------
    # MOVE MESSAGE(S) TO GMAIL TRASH
    # ---------------------------------------------------------

    def _trash_message(self, arguments):

        message_id = self._required_text(
            arguments,
            "message_id",
        )

        result = (
            self._service()
            .users()
            .messages()
            .trash(
                userId="me",
                id=message_id,
            )
            .execute()
        )

        if not isinstance(result, dict) or not result.get("id"):
            raise RuntimeError(
                "Gmail did not confirm that the message was trashed."
            )

        self._delete_local_message(message_id)

        return {
            "message_id": message_id,
            "trashed": True,
        }

    def _trash_messages(self, arguments):

        message_ids = arguments.get("message_ids")

        if not isinstance(message_ids, (list, tuple, set)):
            raise TypeError(
                "message_ids must be a list of Gmail message IDs."
            )

        unique_ids = list(dict.fromkeys(
            str(value).strip()
            for value in message_ids
            if str(value).strip()
        ))

        if not unique_ids:
            raise ValueError(
                "At least one Gmail message ID is required."
            )

        succeeded = []
        failed = []

        service = self._service()

        for message_id in unique_ids:

            try:
                result = (
                    service.users()
                    .messages()
                    .trash(
                        userId="me",
                        id=message_id,
                    )
                    .execute()
                )

                if not isinstance(result, dict) or not result.get("id"):
                    raise RuntimeError(
                        "Gmail did not confirm the Trash operation."
                    )

                self._delete_local_message(message_id)
                succeeded.append(message_id)

            except Exception as error:
                failed.append({
                    "message_id": message_id,
                    "error": (
                        f"{type(error).__name__}: {error}"
                    ),
                })

        return {
            "succeeded": succeeded,
            "failed": failed,
        }
