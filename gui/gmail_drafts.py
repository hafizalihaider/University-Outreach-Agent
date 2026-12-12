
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

        self._build_ui()

    # ---------------------------------------------------------
    # UI HELPERS
    # ---------------------------------------------------------

    def _label(self, text, object_name=None):
        label = QLabel(text)
        label.setWordWrap(True)

        # Prevent QLabel from painting an opaque background.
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

        # -----------------------------------------------------
        # TOP TOOLBAR
        # -----------------------------------------------------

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
            "Review and manage drafts saved in your connected Gmail account.",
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

        # -----------------------------------------------------
        # STATUS
        # -----------------------------------------------------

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

        # -----------------------------------------------------
        # MAIN SPLIT VIEW
        # -----------------------------------------------------

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setObjectName("GmailDraftsSplitter")
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(8)

        # -----------------------------------------------------
        # LEFT: DRAFT LIST
        # -----------------------------------------------------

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

        # -----------------------------------------------------
        # RIGHT: PREVIEW
        # -----------------------------------------------------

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

        self.date_label = self._label(
            "—",
            "SecondaryText",
        )

        preview_layout.addWidget(self.date_label)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet(
            "background-color: #263B53; border: none; max-height: 1px;"
        )
        preview_layout.addWidget(separator)

        body_heading = self._label("MESSAGE BODY", "MetricTitle")
        preview_layout.addWidget(body_heading)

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

        # -----------------------------------------------------
        # ACTIONS
        # -----------------------------------------------------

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

        action_row.addWidget(self.delete_button)
        action_row.addStretch()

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
            return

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

    def _release_worker(self, worker):
        if worker in self.workers:
            self.workers.remove(worker)

        self._set_busy(bool(self.workers))

    def _set_busy(self, busy: bool):
        self.refresh_button.setEnabled(not busy)
        self.search_input.setEnabled(not busy)
        self.drafts_table.setEnabled(not busy)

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

        elif operation == "delete_draft":
            deleted_id = self.current_draft.get("id") if self.current_draft else None

            self.drafts = [
                draft for draft in self.drafts
                if draft.get("id") != deleted_id
            ]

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

        elif operation == "create_draft":
            self.status_label.setText(
                "Draft created in Gmail. Refreshing draft list..."
            )
            self.refresh()

    def _on_operation_failed(self, operation, error_message):
        self._loading_preview_id = None

        self.status_label.setText(
            f"Gmail operation failed: {error_message}"
        )

        if operation == "get_draft" and self.current_draft:
            self._show_preview(self.current_draft)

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
                display_value = str(value or "—")

                item = QTableWidgetItem(display_value)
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
        self.delete_button.setEnabled(True)

        # Display available information immediately.
        self._show_preview(draft)

        # Retrieve the complete draft from Gmail.
        # The list operation may contain only a snippet.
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
        self.delete_button.setEnabled(True)

    def _clear_preview(self):
        self.current_draft = None
        self._loading_preview_id = None

        self.recipient_label.setText(
            "No recipient selected."
        )
        self.subject_label.setText(
            "Select a draft to view its subject."
        )
        self.date_label.setText("—")

        self.body_preview.clear()

        self.preview_badge.setText("NOT SELECTED")
        self.delete_button.setEnabled(False)

    # ---------------------------------------------------------
    # DELETE
    # ---------------------------------------------------------

    def _delete_selected_draft(self):
        if not self.current_draft or self.workers:
            return

        draft_id = self.current_draft.get("id")

        if not draft_id:
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Delete Gmail Draft")
        dialog.setModal(True)
        dialog.setMinimumWidth(420)

        dialog.setStyleSheet("""
            QDialog {
                background-color: #111D2D;
                color: #E5EDF8;
                border: 1px solid #29415D;
                border-radius: 12px;
            }
            QLabel {
                background: transparent;
                color: #D5E0EE;
            }
        """)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(23, 21, 23, 21)
        layout.setSpacing(15)

        title = self._label(
            "Delete this draft?",
            "SectionTitle",
        )
        layout.addWidget(title)

        message = QLabel(
            "This permanently deletes the selected draft from Gmail. "
            "You cannot undo this action."
        )
        message.setWordWrap(True)
        message.setStyleSheet(
            "color: #A9BCD3; background: transparent;"
        )
        layout.addWidget(message)

        subject = QLabel(
            str(self.current_draft.get("subject") or "(No subject)")
        )
        subject.setWordWrap(True)
        subject.setStyleSheet("""
            QLabel {
                background-color: #192A40;
                border: 1px solid #29415D;
                border-radius: 8px;
                padding: 11px;
                color: #EAF2FF;
                font-weight: 700;
            }
        """)
        layout.addWidget(subject)

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel_button = self._button(
            "Cancel",
            "SecondaryButton",
        )
        confirm_button = self._button(
            "Delete Permanently",
            "DangerButton",
        )

        cancel_button.clicked.connect(dialog.reject)
        confirm_button.clicked.connect(dialog.accept)

        buttons.addWidget(cancel_button)
        buttons.addWidget(confirm_button)

        layout.addLayout(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        self._run_worker(
            "delete_draft",
            {"draft_id": draft_id},
        )
