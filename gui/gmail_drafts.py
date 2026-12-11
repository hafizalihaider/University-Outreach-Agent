
"""
Gmail Drafts page for University Outreach Agent.

Displays actual Gmail drafts. Gmail is the source of truth.
All Gmail operations execute in background workers.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QPushButton,
    QLineEdit,
    QTextEdit,
    QVBoxLayout,
    QHBoxLayout,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
)

from services.gmail_worker import GmailWorker


class GmailDraftsPage(QWidget):
    """Manage and preview drafts stored in the connected Gmail account."""

    activity_requested = Signal(str, str, dict)

    def __init__(self, database=None, parent=None):
        super().__init__(parent)

        self.database = database
        self.drafts: list[dict[str, Any]] = []
        self.current_draft: dict[str, Any] | None = None
        self.workers: list[GmailWorker] = []

        self._build_ui()

    # ---------------------------------------------------------
    # UI
    # ---------------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search recipient, subject, or university..."
        )
        self.search_input.setMinimumHeight(42)
        self.search_input.textChanged.connect(self._filter_drafts)

        self.refresh_button = QPushButton("Refresh Drafts")
        self.refresh_button.setMinimumHeight(42)
        self.refresh_button.clicked.connect(self.refresh)

        toolbar.addWidget(self.search_input, 1)
        toolbar.addWidget(self.refresh_button)

        root.addLayout(toolbar)

        self.status_label = QLabel(
            "Connect Gmail to load your drafts."
        )
        self.status_label.setObjectName("SecondaryText")
        root.addWidget(self.status_label)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        # Draft list panel
        list_panel = QFrame()
        list_panel.setObjectName("GlassPanel")

        list_layout = QVBoxLayout(list_panel)
        list_layout.setContentsMargins(17, 16, 17, 17)
        list_layout.setSpacing(12)

        list_heading = QLabel("GMAIL DRAFTS")
        list_heading.setObjectName("PanelHeading")
        list_layout.addWidget(list_heading)

        self.drafts_table = QTableWidget(0, 3)
        self.drafts_table.setHorizontalHeaderLabels(
            ["Recipient", "Subject", "Date"]
        )
        self.drafts_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.drafts_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.drafts_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.drafts_table.setAlternatingRowColors(False)
        self.drafts_table.verticalHeader().setVisible(False)
        self.drafts_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.drafts_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.drafts_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        self.drafts_table.itemSelectionChanged.connect(
            self._on_draft_selected
        )

        list_layout.addWidget(self.drafts_table, 1)
        splitter.addWidget(list_panel)

        # Preview panel
        preview_panel = QFrame()
        preview_panel.setObjectName("GlassPanel")

        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(19, 16, 19, 17)
        preview_layout.setSpacing(12)

        preview_heading = QLabel("DRAFT PREVIEW")
        preview_heading.setObjectName("PanelHeading")
        preview_layout.addWidget(preview_heading)

        self.recipient_label = QLabel("To: —")
        self.recipient_label.setObjectName("SecondaryText")
        self.recipient_label.setWordWrap(True)

        self.subject_label = QLabel("Subject: —")
        self.subject_label.setObjectName("PanelHeading")
        self.subject_label.setWordWrap(True)

        self.date_label = QLabel("Date: —")
        self.date_label.setObjectName("SecondaryText")

        self.body_preview = QTextEdit()
        self.body_preview.setReadOnly(True)
        self.body_preview.setPlaceholderText(
            "Select a draft to preview its contents."
        )

        preview_layout.addWidget(self.recipient_label)
        preview_layout.addWidget(self.subject_label)
        preview_layout.addWidget(self.date_label)
        preview_layout.addWidget(self.body_preview, 1)

        self.delete_button = QPushButton("Delete Draft")
        self.delete_button.setMinimumHeight(40)
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self._delete_selected_draft)

        preview_layout.addWidget(self.delete_button)

        splitter.addWidget(preview_panel)
        splitter.setSizes([600, 500])

        root.addWidget(splitter, 1)

    # ---------------------------------------------------------
    # WORKER MANAGEMENT
    # ---------------------------------------------------------

    def _run_worker(
        self,
        operation: str,
        arguments: dict[str, Any] | None = None,
    ):
        worker = GmailWorker(operation, arguments, self)

        worker.operation_succeeded.connect(
            self._on_operation_succeeded
        )
        worker.operation_failed.connect(
            self._on_operation_failed
        )
        worker.finished.connect(
            lambda current=worker: self._release_worker(current)
        )

        self.workers.append(worker)
        worker.start()

        self._set_busy(True)

    def _release_worker(self, worker):
        if worker in self.workers:
            self.workers.remove(worker)

        self._set_busy(bool(self.workers))

    def _set_busy(self, busy: bool):
        self.refresh_button.setEnabled(not busy)
        self.search_input.setEnabled(not busy)

        if busy:
            self.status_label.setText("Communicating with Gmail...")
        elif self.drafts:
            self.status_label.setText(
                f"{len(self.drafts)} Gmail draft(s) loaded."
            )

    # ---------------------------------------------------------
    # LOAD AND REFRESH
    # ---------------------------------------------------------

    def refresh(self):
        if self.workers:
            return

        self._run_worker(
            "list_drafts",
            {"max_results": 100},
        )

    def _on_operation_succeeded(self, operation, result):
        if operation == "list_drafts":
            self.drafts = result or []
            self._populate_table()
            self._clear_preview()

            self.status_label.setText(
                f"{len(self.drafts)} draft(s) loaded from Gmail."
            )

        elif operation == "delete_draft":
            deleted_id = self.current_draft.get("id") if self.current_draft else None

            self.drafts = [
                draft for draft in self.drafts
                if draft.get("id") != deleted_id
            ]

            self.current_draft = None
            self._populate_table()
            self._clear_preview()

            self.status_label.setText("Draft deleted from Gmail.")

            self.activity_requested.emit(
                "Gmail Draft Deleted",
                "A Gmail draft was permanently deleted.",
                {"gmail_draft_id": deleted_id},
            )

        elif operation == "get_draft":
            self._show_preview(result)

        elif operation == "create_draft":
            self.status_label.setText("Draft created in Gmail.")
            self.refresh()

    def _on_operation_failed(self, operation, error_message):
        self.status_label.setText(
            f"Gmail operation failed: {error_message}"
        )

    # ---------------------------------------------------------
    # TABLE
    # ---------------------------------------------------------

    def _populate_table(self):
        self.drafts_table.setRowCount(0)

        search_text = self.search_input.text().strip().lower()

        for draft in self.drafts:
            recipient = draft.get("to", "")
            subject = draft.get("subject", "(No subject)")
            date = draft.get("created_at") or draft.get("date") or ""

            searchable = " ".join(
                str(value)
                for value in (
                    recipient,
                    subject,
                    draft.get("snippet", ""),
                    draft.get("university_name", ""),
                )
            ).lower()

            if search_text and search_text not in searchable:
                continue

            row = self.drafts_table.rowCount()
            self.drafts_table.insertRow(row)

            values = [recipient, subject, date]

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value or "—"))
                item.setData(
                    Qt.ItemDataRole.UserRole,
                    draft.get("id"),
                )
                self.drafts_table.setItem(row, column, item)

        self.status_label.setText(
            f"{self.drafts_table.rowCount()} draft(s) displayed."
        )

    def _filter_drafts(self, _text):
        self._populate_table()

    # ---------------------------------------------------------
    # PREVIEW
    # ---------------------------------------------------------

    def _on_draft_selected(self):
        selected = self.drafts_table.selectionModel().selectedRows()

        if not selected:
            self.current_draft = None
            self.delete_button.setEnabled(False)
            return

        row = selected[0].row()
        item = self.drafts_table.item(row, 0)

        if item is None:
            return

        draft_id = item.data(Qt.ItemDataRole.UserRole)

        self.current_draft = next(
            (
                draft for draft in self.drafts
                if draft.get("id") == draft_id
            ),
            None,
        )

        if self.current_draft is None:
            return

        self._show_preview(self.current_draft)

        self.delete_button.setEnabled(True)

        self.activity_requested.emit(
            "Gmail Draft Opened",
            "A Gmail draft was opened for preview.",
            {"gmail_draft_id": draft_id},
        )

    def _show_preview(self, draft):
        self.current_draft = draft

        self.recipient_label.setText(
            f"To: {draft.get('to') or '—'}"
        )
        self.subject_label.setText(
            f"Subject: {draft.get('subject') or '(No subject)'}"
        )
        self.date_label.setText(
            f"Date: {draft.get('created_at') or draft.get('date') or '—'}"
        )
        self.body_preview.setPlainText(
            draft.get("body") or draft.get("snippet") or ""
        )

        self.delete_button.setEnabled(True)

    def _clear_preview(self):
        self.current_draft = None
        self.recipient_label.setText("To: —")
        self.subject_label.setText("Subject: —")
        self.date_label.setText("Date: —")
        self.body_preview.clear()
        self.delete_button.setEnabled(False)

    # ---------------------------------------------------------
    # DELETE
    # ---------------------------------------------------------

    def _delete_selected_draft(self):
        if not self.current_draft:
            return

        from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QHBoxLayout

        dialog = QDialog(self)
        dialog.setWindowTitle("Delete Gmail Draft")
        dialog.setModal(True)
        dialog.setMinimumWidth(390)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(15)

        message = QLabel(
            "This will permanently delete the selected draft from Gmail.\n"
            "This action cannot be undone."
        )
        message.setWordWrap(True)
        layout.addWidget(message)

        buttons = QHBoxLayout()

        cancel_button = QPushButton("Cancel")
        confirm_button = QPushButton("Delete Permanently")

        cancel_button.clicked.connect(dialog.reject)
        confirm_button.clicked.connect(dialog.accept)

        buttons.addWidget(cancel_button)
        buttons.addWidget(confirm_button)

        layout.addLayout(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        draft_id = self.current_draft.get("id")

        if not draft_id:
            return

        self._run_worker(
            "delete_draft",
            {"draft_id": draft_id},
        )
