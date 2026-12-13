
"""
Background Gmail worker for University Outreach Agent.

Runs Gmail API operations outside the GUI thread.

Create a new GmailWorker instance for each operation. Keep a reference
to the worker until its finished signal is emitted.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QThread, Signal

from database import Database
from services.gmail_client import GmailClient
from services.university_gmail_sync import retrieve_university_messages


class GmailWorker(QThread):
    """
    Execute one Gmail operation in a separate thread.

    Supported operations:
        list_drafts
        get_draft
        create_draft
        delete_draft
        count_drafts
        sync_university_messages

    Signals:
        operation_succeeded(operation, result)
        operation_failed(operation, error_message)
    """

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
        """Execute the requested Gmail operation."""

        try:
            client = GmailClient()

            if self.operation == "list_drafts":
                result = self._list_drafts(client)

            elif self.operation == "get_draft":
                result = self._get_draft(client)

            elif self.operation == "create_draft":
                result = self._create_draft(client)

            elif self.operation == "delete_draft":
                result = self._delete_draft(client)

            elif self.operation == "count_drafts":
                result = self._count_drafts(client)

            elif self.operation == "sync_university_messages":
                result = self._sync_university_messages(client)

            else:
                raise ValueError(
                    f"Unsupported Gmail operation: {self.operation}"
                )

            self.operation_succeeded.emit(
                self.operation,
                result,
            )

        except Exception as error:
            self.operation_failed.emit(
                self.operation,
                str(error),
            )

    def _list_drafts(
        self,
        client: GmailClient,
    ) -> list[dict[str, Any]]:
        allowed_arguments = {"max_results", "query"}

        self._validate_arguments(allowed_arguments)

        return client.list_drafts(
            max_results=self.arguments.get("max_results", 100),
            query=self.arguments.get("query"),
        )

    def _get_draft(
        self,
        client: GmailClient,
    ) -> dict[str, Any]:
        self._validate_arguments({"draft_id"})

        draft_id = self.arguments.get("draft_id")

        if not draft_id:
            raise ValueError("A Gmail draft ID is required.")

        return client.get_draft(draft_id)

    def _create_draft(
        self,
        client: GmailClient,
    ) -> dict[str, Any]:
        allowed_arguments = {
            "to",
            "subject",
            "body",
            "cc",
            "bcc",
            "thread_id",
        }

        self._validate_arguments(allowed_arguments)

        required_arguments = {"to", "subject", "body"}
        missing = required_arguments - self.arguments.keys()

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

    def _delete_draft(
        self,
        client: GmailClient,
    ) -> bool:
        self._validate_arguments({"draft_id"})

        draft_id = self.arguments.get("draft_id")

        if not draft_id:
            raise ValueError("A Gmail draft ID is required.")

        return client.delete_draft(draft_id)

    def _count_drafts(
        self,
        client: GmailClient,
    ) -> int:
        """Return the exact Gmail draft count."""

        self._validate_arguments(set())

        return client.count_drafts()

    def _sync_university_messages(
        self,
        client: GmailClient,
    ) -> list[dict[str, Any]]:
        """
        Retrieve messages involving active university email addresses.

        Gmail API access and retrieval both run in this worker thread.
        The retrieval service performs exact-address verification after
        Gmail candidate searches. This operation does not persist messages,
        classify them with AI, or modify university statuses.
        """

        self._validate_arguments({"max_results_per_query"})

        max_results = self.arguments.get(
            "max_results_per_query",
            500,
        )

        database = Database()
        universities = database.get_universities()

        # Avoid unnecessary Gmail API access when the directory is empty.
        if not universities:
            return []

        gmail_service = client._get_service()

        return retrieve_university_messages(
            gmail_service=gmail_service,
            university_rows=universities,
            max_results_per_query=max_results,
            user_id="me",
        )

    def _validate_arguments(self, allowed: set[str]) -> None:
        """Reject unexpected arguments rather than silently ignoring them."""

        unexpected = self.arguments.keys() - allowed

        if unexpected:
            raise ValueError(
                "Unexpected arguments for "
                f"{self.operation}: {', '.join(sorted(unexpected))}"
            )
