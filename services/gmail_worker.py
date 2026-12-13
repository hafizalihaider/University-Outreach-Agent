
"""
Background Gmail worker for University Outreach Agent.

Runs Gmail API operations, message persistence, and AI classification
outside the GUI thread.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QThread, Signal

from database import Database
from services.gmail_client import GmailClient
from services.ollama_client import OllamaClient
from services.university_email_filter import classify_incoming_message
from services.university_gmail_sync import retrieve_university_messages
from services.university_message_store import UniversityMessageStore


class GmailWorker(QThread):
    operation_succeeded = Signal(str, object)
    operation_failed = Signal(str, str)

    SUPPORTED_OPERATIONS = (
        "list_drafts",
        "get_draft",
        "create_draft",
        "delete_draft",
        "count_drafts",
        "sync_university_messages",
    )

    DEFAULT_CLASSIFICATION_MODEL = "qwen3.5:0.8b"

    def __init__(
        self,
        operation: str,
        arguments: dict[str, Any] | None = None,
        parent=None,
    ):
        super().__init__(parent)

        if operation not in self.SUPPORTED_OPERATIONS:
            raise ValueError(
                f"Unsupported Gmail operation: {operation}"
            )

        self.operation = operation
        self.arguments = dict(arguments or {})

    def run(self) -> None:
        try:
            client = GmailClient()

            operations = {
                "list_drafts": self._list_drafts,
                "get_draft": self._get_draft,
                "create_draft": self._create_draft,
                "delete_draft": self._delete_draft,
                "count_drafts": self._count_drafts,
                "sync_university_messages": self._sync_university_messages,
            }

            result = operations[self.operation](client)

            self.operation_succeeded.emit(
                self.operation,
                result,
            )

        except Exception as error:
            self.operation_failed.emit(
                self.operation,
                str(error),
            )

    def _list_drafts(self, client):
        self._validate_arguments({"max_results", "query"})

        return client.list_drafts(
            max_results=self.arguments.get("max_results", 100),
            query=self.arguments.get("query"),
        )

    def _get_draft(self, client):
        self._validate_arguments({"draft_id"})

        draft_id = self.arguments.get("draft_id")

        if not draft_id:
            raise ValueError("A Gmail draft ID is required.")

        return client.get_draft(draft_id)

    def _create_draft(self, client):
        allowed = {
            "to",
            "subject",
            "body",
            "cc",
            "bcc",
            "thread_id",
        }

        self._validate_arguments(allowed)

        required = {"to", "subject", "body"}
        missing = required - self.arguments.keys()

        if missing:
            raise ValueError(
                "Missing required draft arguments: "
                + ", ".join(sorted(missing))
            )

        return client.create_draft(
            to=self.arguments["to"],
            subject=self.arguments["subject"],
            body=self.arguments["body"],
            cc=self.arguments.get("cc", ""),
            bcc=self.arguments.get("bcc", ""),
            thread_id=self.arguments.get("thread_id"),
        )

    def _delete_draft(self, client):
        self._validate_arguments({"draft_id"})

        draft_id = self.arguments.get("draft_id")

        if not draft_id:
            raise ValueError("A Gmail draft ID is required.")

        return client.delete_draft(draft_id)

    def _count_drafts(self, client):
        self._validate_arguments(set())
        return client.count_drafts()

    def _sync_university_messages(self, client):
        """
        Retrieve, verify, persist, and classify university-related messages.

        Retrieval performs exact-address verification. Only verified
        incoming messages are eligible for AI classification.

        Classification is performed only when ai_category is NULL and
        manual_category is NULL. Existing classifications are preserved.

        This operation never modifies university application statuses.
        """

        self._validate_arguments({
            "max_results_per_query",
            "classification_model",
        })

        max_results = self.arguments.get(
            "max_results_per_query",
            500,
        )

        if (
            isinstance(max_results, bool)
            or not isinstance(max_results, int)
            or max_results < 1
        ):
            raise ValueError(
                "max_results_per_query must be a positive integer."
            )

        classification_model = str(
            self.arguments.get(
                "classification_model",
                self.DEFAULT_CLASSIFICATION_MODEL,
            )
        ).strip()

        if not classification_model:
            raise ValueError(
                "classification_model cannot be empty."
            )

        database = Database()
        universities = database.get_universities()

        if not universities:
            return []

        gmail_service = client._get_service()

        messages = retrieve_university_messages(
            gmail_service=gmail_service,
            university_rows=universities,
            max_results_per_query=max_results,
            user_id="me",
        )

        store = UniversityMessageStore(database)

        storage_result = store.save_messages(messages)

        print(
            "University Gmail persistence completed: "
            f"{storage_result['saved']} messages saved/updated, "
            f"{storage_result['associations']} new university associations, "
            f"{storage_result['skipped']} skipped."
        )

        classification_result = self._classify_pending_messages(
            store=store,
            model_name=classification_model,
        )

        print(
            "University email AI classification completed: "
            f"{classification_result['classified']} classified, "
            f"{classification_result['failed']} failed, "
            f"{classification_result['remaining']} awaiting classification."
        )

        # Preserve the existing MainWindow result contract.
        return messages

    def _classify_pending_messages(
        self,
        store: UniversityMessageStore,
        model_name: str,
    ) -> dict[str, int]:
        """
        Classify previously unclassified incoming messages.

        A classification failure does not invalidate successful Gmail
        retrieval or persistence. Failed records remain unclassified
        and can be retried during a later synchronization.
        """

        pending_messages = store.get_pending_incoming_classifications()

        if not pending_messages:
            return {
                "classified": 0,
                "failed": 0,
                "remaining": 0,
            }

        ollama = OllamaClient(model=model_name)

        classified = 0
        failed = 0

        for message in pending_messages:
            message_id = message["gmail_message_id"]

            subject = message.get("subject") or ""
            body = message.get("body") or message.get("snippet") or ""

            if not body.strip():
                failed += 1
                print(
                    "Classification skipped: "
                    f"message {message_id} has no usable body."
                )
                continue

            try:
                result = classify_incoming_message(
                    ollama_client=ollama,
                    subject=subject,
                    body=body,
                )

                saved = store.save_ai_classification(
                    gmail_message_id=message_id,
                    category=result["category"],
                    confidence=result["confidence"],
                    rationale=result["rationale"],
                )

                if saved:
                    classified += 1
                else:
                    # A manual category or another completed classification
                    # may have been saved before this update.
                    print(
                        "Classification result not applied: "
                        f"message {message_id} was already classified "
                        "or manually categorized."
                    )

            except Exception as error:
                failed += 1
                print(
                    "AI classification failed for "
                    f"message {message_id}: {error}"
                )

        remaining = len(store.get_pending_incoming_classifications())

        return {
            "classified": classified,
            "failed": failed,
            "remaining": remaining,
        }

    def _validate_arguments(self, allowed: set[str]) -> None:
        unexpected = self.arguments.keys() - allowed

        if unexpected:
            raise ValueError(
                "Unexpected arguments for "
                f"{self.operation}: {', '.join(sorted(unexpected))}"
            )
