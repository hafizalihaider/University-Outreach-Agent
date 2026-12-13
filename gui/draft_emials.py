
"""
Gmail Drafts page for University Outreach Agent.

Displays actual Gmail drafts. Gmail is the source of truth.
All Gmail operations execute in background workers.

Sending a draft:
1. Requires explicit user confirmation.
2. Sends the existing Gmail draft.
3. Updates the associated university only after Gmail confirms success.
4. Never retries a send because of a local database failure.
"""

from __future__ import annotations

from typing import Any

from gui.app_dialogs import AppConfirmationDialog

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
    QDialog,
)


class GmailDraftsPage(QWidget):
    """Manage and preview drafts stored in the connected Gmail account."""

    activity_requested = Signal(str, str, dict)

    def __init__(self, database=None, parent=None):
        super().__init__(parent)

        from services.gmail_worker import GmailWorker

        self.database = database
        self.GmailWorker = GmailWorker

        self.drafts: list[dict[str, Any]] = []
        self.current_draft: dict[str, Any] | None = None
        self.workers = []

        self._loading_preview_id = None
        self._pending_delete_id = None
        self._pending_send_context = None
        self._refresh_after_send = False

        self._build_ui()

    # ---------------------------------------------------------
    # UI HELPERS
    # ---------------------------------------------------------

    def _label(self, text, object_name=None):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setAutoFillBackground(False)
        label.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )

        if object_name:
            label.setObjectName(object_name)

        label.setStyleSheet("""
            QLabel {
                background-color: transparent;
                border: none;
            }
        """)

        return label

    def _button(self, text, object_name="SecondaryButton"):
        button = QPushButton(text)
        button.setObjectName(object_name)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(40)
        return button

    def _panel(self):
        panel = QFrame()
        panel.setObjectName("Panel")
        return panel

    # ---------------------------------------------------------
    # BUILD UI
    # ---------------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        # TOOLBAR

        toolbar_panel = self._panel()
        toolbar_layout = QVBoxLayout(toolbar_panel)
        toolbar_layout.setContentsMargins(20, 17, 20, 17)
        toolbar_layout.setSpacing(13)

        heading_row = QHBoxLayout()

        heading_group = QVBoxLayout()
        heading_group.setSpacing(4)

        heading = self._label("Gmail Drafts", "SectionTitle")
        heading.setStyleSheet("font-size: 20px; font-weight: 800;")

        description = self._label(
            "Review, send, and manage drafts saved in your connected Gmail account.",
            "SectionDescription",
        )

        heading_group.addWidget(heading)
        heading_group.addWidget(description)

        heading_row.addLayout(heading_group)
        heading_row.addStretch()

        self.count_label = QLabel("0 DRAFTS")
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.count_label.setMinimumWidth(95)
        self.count_label.setStyleSheet("""
            QLabel {
                background-color: #173653;
                color: #70D1FF;
                border: 1px solid #285B80;
                border-radius: 9px;
                padding: 7px 12px;
                font-size: 11px;
                font-weight: 800;
            }
        """)

        heading_row.addWidget(self.count_label)
        toolbar_layout.addLayout(heading_row)

        search_row = QHBoxLayout()
        search_row.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search recipient, subject, or university..."
        )
        self.search_input.setMinimumHeight(43)
        self.search_input.textChanged.connect(self._filter_drafts)

        self.refresh_button = self._button(
            "Refresh Drafts",
            "PrimaryButton",
        )
        self.refresh_button.setMinimumWidth(145)
        self.refresh_button.clicked.connect(self.refresh)

        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(self.refresh_button)

        toolbar_layout.addLayout(search_row)
        root.addWidget(toolbar_panel)

        # STATUS

        status_row = QHBoxLayout()

        self.status_dot = QLabel("●")
        self.status_dot.setStyleSheet(
            "color: #65C7D9; font-size: 11px; background: transparent;"
        )

        self.status_label = self._label(
            "Connect Gmail to load your drafts.",
            "SecondaryText",
        )

        status_row.addWidget(self.status_dot)
        status_row.addWidget(self.status_label, 1)

        root.addLayout(status_row)

        # MAIN SPLITTER

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setObjectName("GmailDraftsSplitter")
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(8)

        # LEFT: DRAFT LIST

        list_panel = self._panel()
        list_layout = QVBoxLayout(list_panel)
        list_layout.setContentsMargins(17, 16, 17, 16)
        list_layout.setSpacing(13)

        list_header = QHBoxLayout()

        list_title = self._label("YOUR DRAFTS", "PanelHeading")
        list_title.setStyleSheet(
            "font-size: 12px; font-weight: 800; letter-spacing: 1px;"
        )

        self.visible_count_label = self._label(
            "0 displayed",
            "SectionDescription",
        )

        list_header.addWidget(list_title)
        list_header.addStretch()
        list_header.addWidget(self.visible_count_label)

        list_layout.addLayout(list_header)

        self.drafts_table = QTableWidget(0, 3)
        self.drafts_table.setObjectName("GmailDraftsTable")

        self.drafts_table.setHorizontalHeaderLabels(
            ["RECIPIENT", "SUBJECT", "DATE"]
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
        self.drafts_table.setShowGrid(False)
        self.drafts_table.setWordWrap(False)
        self.drafts_table.verticalHeader().setVisible(False)
        self.drafts_table.verticalHeader().setDefaultSectionSize(66)

        header = self.drafts_table.horizontalHeader()
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setMinimumHeight(42)

        self.drafts_table.itemSelectionChanged.connect(
            self._on_draft_selected
        )

        self.drafts_table.setStyleSheet("""
            QTableWidget#GmailDraftsTable {
                background-color: transparent;
                border: none;
                gridline-color: transparent;
                outline: none;
                selection-background-color: #1B3854;
                selection-color: #FFFFFF;
                font-size: 12px;
            }

            QTableWidget#GmailDraftsTable::item {
                border: none;
                border-bottom: 1px solid #1C3047;
                padding: 9px 8px;
                color: #D5E0EE;
            }

            QTableWidget#GmailDraftsTable::item:selected {
                background-color: #1B3854;
                color: #FFFFFF;
                border-bottom: 1px solid #315C7E;
            }

            QHeaderView::section {
                background-color: #192B42;
                color: #8FA8C4;
                border: none;
                padding: 12px 8px;
                font-size: 10px;
                font-weight: 800;
            }
        """)

        list_layout.addWidget(self.drafts_table, 1)

        self.empty_label = self._label(
            "No drafts to display.\n\n"
            "Connect Gmail and refresh to retrieve your saved drafts.",
            "SectionDescription",
        )
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.hide()
        list_layout.addWidget(self.empty_label, 1)

        splitter.addWidget(list_panel)

        # RIGHT: PREVIEW

        preview_panel = self._panel()
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(21, 19, 21, 18)
        preview_layout.setSpacing(14)

        preview_header = QHBoxLayout()

        preview_title = self._label("EMAIL PREVIEW", "PanelHeading")
        preview_title.setStyleSheet(
            "font-size: 12px; font-weight: 800; letter-spacing: 1px;"
        )

        self.preview_badge = QLabel("NOT SELECTED")
        self.preview_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_badge.setStyleSheet("""
            QLabel {
                color: #A6B9CE;
                background-color: #192A40;
                border: 1px solid #29415D;
                border-radius: 7px;
                padding: 5px 9px;
                font-size: 9px;
                font-weight: 800;
            }
        """)

        preview_header.addWidget(preview_title)
        preview_header.addStretch()
        preview_header.addWidget(self.preview_badge)

        preview_layout.addLayout(preview_header)

        preview_layout.addWidget(
            self._label("RECIPIENT", "MetricTitle")
        )

        self.recipient_label = self._label(
            "No recipient selected.",
            "SecondaryText",
        )
        self.recipient_label.setStyleSheet(
            "font-size: 13px; color: #D9E6F5; background: transparent;"
        )

        preview_layout.addWidget(self.recipient_label)

        preview_layout.addWidget(
            self._label("SUBJECT", "MetricTitle")
        )

        self.subject_label = self._label(
            "Select a draft to view its subject.",
            "SectionTitle",
        )
        self.subject_label.setStyleSheet(
            "font-size: 17px; color: #F1F6FF; background: transparent;"
        )

        preview_layout.addWidget(self.subject_label)

        preview_layout.addWidget(
            self._label("LAST SAVED", "MetricTitle")
        )

        self.date_label = self._label("—", "SecondaryText")
        preview_layout.addWidget(self.date_label)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet(
            "background-color: #263B53; border: none; max-height: 1px;"
        )
        preview_layout.addWidget(separator)

        preview_layout.addWidget(
            self._label("MESSAGE BODY", "MetricTitle")
        )

        self.body_preview = QTextEdit()
        self.body_preview.setObjectName("GmailDraftBodyPreview")
        self.body_preview.setReadOnly(True)
        self.body_preview.setPlaceholderText(
            "Select a draft to preview its contents."
        )
        self.body_preview.setStyleSheet("""
            QTextEdit#GmailDraftBodyPreview {
                background-color: #0E1A2A;
                color: #D7E3F1;
                border: 1px solid #223951;
                border-radius: 10px;
                padding: 13px;
                font-size: 13px;
                selection-background-color: #24618A;
            }
        """)

        preview_layout.addWidget(self.body_preview, 1)

        # ACTIONS

        action_row = QHBoxLayout()
        action_row.setSpacing(9)

        self.delete_button = self._button(
            "Delete Draft",
            "DangerButton",
        )
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(
            self._delete_selected_draft
        )

        self.send_button = self._button(
            "Send Email",
            "PrimaryButton",
        )
        self.send_button.setEnabled(False)
        self.send_button.clicked.connect(
            self._send_selected_draft
        )

        action_row.addWidget(self.delete_button)
        action_row.addStretch()
        action_row.addWidget(self.send_button)

        preview_layout.addLayout(action_row)

        splitter.addWidget(preview_panel)
        splitter.setSizes([560, 640])

        root.addWidget(splitter, 1)

    # ---------------------------------------------------------
    # WORKER MANAGEMENT
    # ---------------------------------------------------------

    def _run_worker(
        self,
        operation: str,
        arguments: dict[str, Any] | None = None,
    ):
        if self.workers:
            return False

        worker = self.GmailWorker(
            operation,
            arguments or {},
            self,
        )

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
        self._set_busy(True)
        worker.start()

        return True

    def _release_worker(self, worker):
        if worker in self.workers:
            self.workers.remove(worker)

        self._set_busy(bool(self.workers))

        # Gmail has already confirmed the send. Refresh only after
        # the worker has finished and released the busy state.
        if not self.workers and self._refresh_after_send:
            self._refresh_after_send = False
            self.refresh()

    def _set_busy(self, busy: bool):
        self.refresh_button.setEnabled(not busy)
        self.search_input.setEnabled(not busy)
        self.drafts_table.setEnabled(not busy)

        self.delete_button.setEnabled(
            not busy and self.current_draft is not None
        )

        self.send_button.setEnabled(
            not busy
            and self.current_draft is not None
            and bool(self.current_draft.get("body"))
        )

        if busy:
            self.status_dot.setStyleSheet(
                "color: #F4BD65; font-size: 11px; background: transparent;"
            )
            self.status_label.setText(
                "Communicating with Gmail..."
            )
        else:
            self.status_dot.setStyleSheet(
                "color: #65C7D9; font-size: 11px; background: transparent;"
            )

    # ---------------------------------------------------------
    # DATABASE INTEGRATION
    # ---------------------------------------------------------

    def _get_database(self):
        """
        Return the shared database instance when supplied.

        The page is also usable when MainWindow constructs it without
        passing a database instance.
        """
        if self.database is not None:
            return self.database

        from database import Database

        self.database = Database()
        return self.database

    def _record_successful_send(
        self,
        draft_id: str,
        message_id: str,
        recipient: str,
    ):
        """
        Record a Gmail-confirmed send and update the matching university.

        A database failure must never be interpreted as a Gmail send
        failure. Gmail has already completed the consequential action.
        """
        database = self._get_database()

        return database.record_gmail_draft_sent(
            gmail_draft_id=draft_id,
            gmail_message_id=message_id,
            recipient=recipient,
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
            self.current_draft = None
            self._loading_preview_id = None

            self._populate_table()
            self._clear_preview()

            self.status_label.setText(
                f"{len(self.drafts)} draft(s) loaded from Gmail."
            )

        elif operation == "get_draft":
            if not isinstance(result, dict):
                self.status_label.setText(
                    "Gmail returned an invalid draft preview."
                )
                return

            self._show_preview(result)

            for index, draft in enumerate(self.drafts):
                if draft.get("id") == result.get("id"):
                    self.drafts[index] = result
                    break

            self._loading_preview_id = None

            self.status_label.setText(
                "Complete email loaded from Gmail."
            )

        elif operation == "delete_draft":
            deleted_id = self._pending_delete_id

            self.drafts = [
                draft for draft in self.drafts
                if draft.get("id") != deleted_id
            ]

            self._pending_delete_id = None
            self.current_draft = None

            self._populate_table()
            self._clear_preview()

            self.status_label.setText(
                "Draft deleted from Gmail."
            )

            self.activity_requested.emit(
                "Gmail Draft Deleted",
                "A Gmail draft was permanently deleted.",
                {"gmail_draft_id": deleted_id},
            )

        elif operation == "send_draft":
            self._handle_successful_send(result)

        elif operation == "create_draft":
            self.status_label.setText(
                "Draft created in Gmail. Refreshing draft list..."
            )
            self._refresh_after_send = True

    def _handle_successful_send(self, result):
        """
        Handle Gmail's successful send response.

        This method must not send the email again. It only records the
        already-completed send in the local database.
        """
        if not isinstance(result, dict) or not result.get("success"):
            self.status_label.setText(
                "Gmail did not confirm that the draft was sent. "
                "Refresh Gmail to verify its status."
            )
            self._pending_send_context = None
            return

        sent_draft_id = result.get("draft_id")
        sent_message_id = result.get("message_id")

        context = self._pending_send_context or {}
        recipient = context.get("recipient", "")
        subject = context.get("subject", "(No subject)")

        # Gmail has confirmed success. Remove it from the local view
        # regardless of whether the local database update succeeds.
        self.drafts = [
            draft for draft in self.drafts
            if draft.get("id") != sent_draft_id
        ]

        self.current_draft = None
        self._populate_table()
        self._clear_preview()

        self._pending_send_context = None
        self._refresh_after_send = True

        if not sent_message_id:
            self.status_label.setText(
                "Gmail reported a successful send but returned no message ID. "
                "The university status was not updated."
            )
            return

        try:
            database_result = self._record_successful_send(
                draft_id=sent_draft_id,
                message_id=sent_message_id,
                recipient=recipient,
            )

            if not isinstance(database_result, dict):
                raise RuntimeError(
                    "The database returned an invalid send-record result."
                )

            if database_result.get("success"):
                university_name = database_result.get(
                    "university_name"
                )
                status = database_result.get("status")
                status_updated = database_result.get(
                    "status_updated",
                    False,
                )

                if university_name:
                    if status_updated:
                        self.status_label.setText(
                            f"Email sent successfully to {university_name}. "
                            f"University status updated to {status}."
                        )
                    else:
                        self.status_label.setText(
                            f"Email sent successfully to {university_name}. "
                            f"Existing university status preserved: {status}."
                        )
                else:
                    self.status_label.setText(
                        "Gmail confirmed that the email was sent and "
                        "the send was recorded."
                    )

                # record_gmail_draft_sent() already wrote the Email Sent
                # activity record. Do not emit another event for the
                # same successful send.
                return

            reason = database_result.get(
                "reason",
                "No unique university association was found.",
            )

            self.status_label.setText(
                "Email sent successfully through Gmail, but the university "
                f"status was not updated: {reason}"
            )

            # The Gmail action succeeded, but no university activity
            # could be recorded by record_gmail_draft_sent().
            self.activity_requested.emit(
                "Gmail Draft Sent",
                "Gmail confirmed that a draft was sent. "
                "No unique university record could be updated.",
                {
                    "gmail_draft_id": sent_draft_id,
                    "gmail_message_id": sent_message_id,
                    "recipient": recipient,
                    "subject": subject,
                    "database_result": database_result,
                },
            )

        except Exception as error:
            # Never retry sending here. The email is already sent.
            self.status_label.setText(
                "Gmail confirmed that the email was sent, but the local "
                "university status update failed. Do not resend this email. "
                f"Database error: {type(error).__name__}: {error}"
            )

            self.activity_requested.emit(
                "Gmail Draft Sent",
                "Gmail confirmed a successful send, but the local database "
                "could not record the university status update.",
                {
                    "gmail_draft_id": sent_draft_id,
                    "gmail_message_id": sent_message_id,
                    "recipient": recipient,
                    "subject": subject,
                    "database_error": str(error),
                },
            )

    def _on_operation_failed(self, operation, error_message):
        self._loading_preview_id = None

        self.status_label.setText(
            f"Gmail operation failed: {error_message}"
        )

        if operation == "get_draft" and self.current_draft:
            self._show_preview(self.current_draft)

        elif operation == "send_draft":
            self._pending_send_context = None
            self.status_label.setText(
                "Sending failed. The draft has not been removed. "
                f"Gmail error: {error_message}"
            )

    # ---------------------------------------------------------
    # DRAFT TABLE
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

                if column == 0:
                    item.setForeground(Qt.GlobalColor.white)

                self.drafts_table.setItem(row, column, item)

        displayed = self.drafts_table.rowCount()

        self.count_label.setText(
            f"{len(self.drafts)} DRAFTS"
        )
        self.visible_count_label.setText(
            f"{displayed} displayed"
        )

        self.empty_label.setVisible(displayed == 0)
        self.drafts_table.setVisible(displayed > 0)

        if not self.drafts:
            self.empty_label.setText(
                "No Gmail drafts found.\n\n"
                "Create a draft or refresh to check Gmail again."
            )
        elif displayed == 0:
            self.empty_label.setText(
                "No drafts match your search.\n\n"
                "Try another recipient, subject, or university."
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
            self.send_button.setEnabled(False)
            return

        row = selected[0].row()
        item = self.drafts_table.item(row, 0)

        if item is None:
            return

        draft_id = item.data(Qt.ItemDataRole.UserRole)

        draft = next(
            (
                entry for entry in self.drafts
                if entry.get("id") == draft_id
            ),
            None,
        )

        if draft is None:
            return

        self.current_draft = draft
        self.delete_button.setEnabled(not self.workers)
        self.send_button.setEnabled(
            not self.workers and bool(draft.get("body"))
        )

        self._show_preview(draft)

        if (
            draft_id
            and draft_id != self._loading_preview_id
            and not draft.get("body")
            and not self.workers
        ):
            self._loading_preview_id = draft_id

            self.status_label.setText(
                "Loading complete email from Gmail..."
            )

            self._run_worker(
                "get_draft",
                {"draft_id": draft_id},
            )

        self.activity_requested.emit(
            "Gmail Draft Opened",
            "A Gmail draft was opened for preview.",
            {"gmail_draft_id": draft_id},
        )

    def _show_preview(self, draft):
        self.current_draft = draft

        self.recipient_label.setText(
            str(draft.get("to") or "—")
        )

        self.subject_label.setText(
            str(draft.get("subject") or "(No subject)")
        )

        self.date_label.setText(
            str(
                draft.get("created_at")
                or draft.get("date")
                or "—"
            )
        )

        body = draft.get("body") or draft.get("snippet") or ""
        self.body_preview.setPlainText(str(body))

        self.preview_badge.setText("GMAIL DRAFT")
        self.delete_button.setEnabled(not self.workers)
        self.send_button.setEnabled(
            not self.workers and bool(draft.get("body"))
        )

    def _clear_preview(self):
        self.current_draft = None
        self._loading_preview_id = None

        self.recipient_label.setText("No recipient selected.")
        self.subject_label.setText(
            "Select a draft to view its subject."
        )
        self.date_label.setText("—")

        self.body_preview.clear()

        self.preview_badge.setText("NOT SELECTED")
        self.delete_button.setEnabled(False)
        self.send_button.setEnabled(False)

    # ---------------------------------------------------------
    # SEND
    # ---------------------------------------------------------

    def _send_selected_draft(self):
        if not self.current_draft or self.workers:
            return

        draft = self.current_draft
        draft_id = draft.get("id")

        if not draft_id:
            return

        # Do not send a draft based only on a truncated snippet.
        if not draft.get("body"):
            self.status_label.setText(
                "The complete email has not loaded. "
                "Refresh the draft preview before sending."
            )

            if not self._loading_preview_id:
                self._loading_preview_id = draft_id
                self._run_worker(
                    "get_draft",
                    {"draft_id": draft_id},
                )

            return

        recipient = str(draft.get("to") or "").strip()
        subject = str(draft.get("subject") or "(No subject)").strip()

        if not recipient:
            self.status_label.setText(
                "Cannot send this draft: no recipient was found."
            )
            return

        details = (
            f"Recipient: {recipient}\n"
            f"Subject: {subject}"
        )

        confirmation = AppConfirmationDialog(
            title="Send Email",
            message=(
                "You are about to send this email from your connected "
                "Gmail account. This action cannot be undone."
            ),
            confirm_text="Send Email",
            cancel_text="Cancel",
            danger=False,
            parent=self,
            details=details,
        )

        if confirmation.exec() != QDialog.DialogCode.Accepted:
            return

        # Save stable send context before starting the worker.
        # The selected row may change while the worker is running.
        self._pending_send_context = {
            "draft_id": draft_id,
            "recipient": recipient,
            "subject": subject,
        }

        started = self._run_worker(
            "send_draft",
            {"draft_id": draft_id},
        )

        if not started:
            self._pending_send_context = None

    # ---------------------------------------------------------
    # DELETE
    # ---------------------------------------------------------

    def _delete_selected_draft(self):
        if not self.current_draft or self.workers:
            return

        draft_id = self.current_draft.get("id")

        if not draft_id:
            return

        confirmation = AppConfirmationDialog(
            title="Delete Gmail Draft",
            message=(
                "This permanently deletes the selected draft from Gmail. "
                "You cannot undo this action."
            ),
            confirm_text="Delete Permanently",
            cancel_text="Cancel",
            danger=True,
            parent=self,
            details=str(
                self.current_draft.get("subject") or "(No subject)"
            ),
        )

        if confirmation.exec() != QDialog.DialogCode.Accepted:
            return

        self._pending_delete_id = draft_id

        self._run_worker(
            "delete_draft",
            {"draft_id": draft_id},
        )
