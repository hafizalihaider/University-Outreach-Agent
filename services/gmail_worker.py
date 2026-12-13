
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
from services.university_email_filter import classify_message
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
        "send_draft",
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
                "send_draft": self._send_draft,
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
            "headers",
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
            headers=self.arguments.get("headers"),
        )

    def _delete_draft(self, client):
        self._validate_arguments({"draft_id"})

        draft_id = self.arguments.get("draft_id")

        if not draft_id:
            raise ValueError("A Gmail draft ID is required.")

        return client.delete_draft(draft_id)

    def _send_draft(self, client):
        """Send the selected existing Gmail draft."""
        self._validate_arguments({"draft_id"})

        draft_id = self.arguments.get("draft_id")

        if not isinstance(draft_id, str) or not draft_id.strip():
            raise ValueError("A valid Gmail draft ID is required.")

        return client.send_draft(draft_id.strip())

    def _count_drafts(self, client):
        self._validate_arguments(set())
        return client.count_drafts()

    def _sync_university_messages(self, client):
        """
        Retrieve, verify, persist, and classify university-related messages.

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

        for direction, counts in classification_result["by_direction"].items():
            print(
                f"  {direction.capitalize()}: "
                f"{counts['classified']} classified, "
                f"{counts['failed']} failed, "
                f"{counts['remaining']} remaining."
            )

        return messages

    def _classify_pending_messages(
        self,
        store: UniversityMessageStore,
        model_name: str,
    ) -> dict[str, Any]:
        """Classify pending incoming, sent, and draft messages."""

        directions = ("incoming", "sent", "draft")
        pending_messages = store.get_pending_classifications()

        by_direction = {
            direction: {
                "classified": 0,
                "failed": 0,
                "remaining": 0,
            }
            for direction in directions
        }

        if not pending_messages:
            return {
                "classified": 0,
                "failed": 0,
                "remaining": 0,
                "by_direction": by_direction,
            }

        ollama = OllamaClient(model=model_name)

        try:
            ollama.ensure_model_loaded()

        except Exception as error:
            print(
                "Ollama model could not be loaded. "
                f"Classification postponed: {error}"
            )

            for message in pending_messages:
                direction = message.get("direction")

                if direction in by_direction:
                    by_direction[direction]["failed"] += 1

            remaining_messages = store.get_pending_classifications()

            for message in remaining_messages:
                direction = message.get("direction")

                if direction in by_direction:
                    by_direction[direction]["remaining"] += 1

            return {
                "classified": 0,
                "failed": len(pending_messages),
                "remaining": len(remaining_messages),
                "by_direction": by_direction,
            }

        classified = 0
        failed = 0

        for message in pending_messages:
            message_id = message["gmail_message_id"]
            direction = message.get("direction")

            if direction not in by_direction:
                failed += 1
                print(
                    f"Classification skipped: unsupported direction "
                    f"for message {message_id}."
                )
                continue

            subject = message.get("subject") or ""
            body = message.get("body") or message.get("snippet") or ""

            if not body.strip():
                failed += 1
                by_direction[direction]["failed"] += 1

                print(
                    "Classification skipped: "
                    f"message {message_id} has no usable body."
                )
                continue

            try:
                result = classify_message(
                    ollama_client=ollama,
                    subject=subject,
                    body=body,
                    direction=direction,
                )

                saved = store.save_ai_classification(
                    gmail_message_id=message_id,
                    category=result["category"],
                    confidence=result["confidence"],
                    rationale=result["rationale"],
                    direction=direction,
                )

                if saved:
                    classified += 1
                    by_direction[direction]["classified"] += 1

                else:
                    print(
                        "Classification result not applied: "
                        f"message {message_id} was already classified "
                        "or manually categorized."
                    )

            except Exception as error:
                failed += 1
                by_direction[direction]["failed"] += 1

                print(
                    "AI classification failed for "
                    f"{direction} message {message_id}: {error}"
                )

        remaining_messages = store.get_pending_classifications()

        for message in remaining_messages:
            direction = message.get("direction")

            if direction in by_direction:
                by_direction[direction]["remaining"] += 1

        return {
            "classified": classified,
            "failed": failed,
            "remaining": len(remaining_messages),
            "by_direction": by_direction,
        }

    def _validate_arguments(self, allowed: set[str]) -> None:
        unexpected = self.arguments.keys() - allowed

        if unexpected:
            raise ValueError(
                "Unexpected arguments for "
                f"{self.operation}: {', '.join(sorted(unexpected))}"
            )
