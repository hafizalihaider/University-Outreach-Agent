"""
Draft Emails page for University Outreach Agent.

The page displays drafts stored in the connected Gmail account. Gmail
remains the source of truth, and all Gmail operations execute in background
workers.

Design:
- Uses the application's existing shared page header; this widget does not
  create another page heading.
- One integrated rounded container holds the search field, refresh button,
  Gmail status, draft list, and email preview.
- Drafts are presented as stacked cards rather than a table.
- The count beside YOUR DRAFTS shows the total when search is empty and the
  filtered count while a search is active.

Sending a draft:
1. Requires explicit user confirmation.
2. Sends the existing Gmail draft.
3. Updates the associated university only after Gmail confirms success.
4. Never retries a send because of a local database failure.

The GmailDraftsPage alias is retained for compatibility with existing imports.
"""

from __future__ import annotations

from typing import Any

from gui.app_dialogs import AppConfirmationDialog

from PySide6.QtCore import Qt, Signal, QSize, QRectF, QPointF, QEvent
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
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
    QListWidget,
    QListWidgetItem,
    QAbstractItemView,
    QDialog,
)


class DraftEmailsPage(QWidget):
    """Display, preview, send, and delete draft emails stored in Gmail."""

    activity_requested = Signal(str, str, dict)

    # ---------------------------------------------------------
    # INITIALIZATION
    # ---------------------------------------------------------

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
        self._set_status("Connect Gmail to load your draft emails.", "info")

    # ---------------------------------------------------------
    # COLORS
    # ---------------------------------------------------------

    OUTER_BACKGROUND = "#0B1422"
    PANEL_BACKGROUND = "#111F32"
    INPUT_BACKGROUND = "#14243A"
    BODY_BACKGROUND = "#0B1829"

    BORDER_COLOR = "#263B53"
    SELECTED_BORDER = "#3477A5"
    SELECTED_BACKGROUND = "#1B3854"

    PRIMARY_BLUE = "#1769A5"
    PRIMARY_HOVER = "#207DBE"

    TEXT_PRIMARY = "#EAF2FC"
    TEXT_SECONDARY = "#D5E0EE"
    TEXT_MUTED = "#8299B3"
    ACCENT_CYAN = "#70D1FF"

    # ---------------------------------------------------------
    # ICONS
    # ---------------------------------------------------------

    @staticmethod
    def _icon_from_painter(draw_callback, color="#A9C0D8"):
        """Create a small, crisp vector-style QIcon without external assets."""
        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor(color), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        draw_callback(painter)
        painter.end()

        return QIcon(pixmap)

    @classmethod
    def _search_icon(cls):
        def draw(painter):
            painter.drawEllipse(QRectF(4.0, 4.0, 11.5, 11.5))
            painter.drawLine(QPointF(14.7, 14.7), QPointF(20.0, 20.0))

        return cls._icon_from_painter(draw, "#8FA8C4")

    @classmethod
    def _refresh_icon(cls):
        def draw(painter):
            # Upper/right arc.
            path = QPainterPath()
            path.arcMoveTo(QRectF(4.0, 4.0, 16.0, 16.0), 45)
            path.arcTo(QRectF(4.0, 4.0, 16.0, 16.0), 45, 145)
            painter.drawPath(path)
            painter.drawPolygon(
                QPolygonF([
                    QPointF(18.8, 3.5),
                    QPointF(20.4, 9.0),
                    QPointF(14.9, 7.5),
                ])
            )

            # Lower/left arc and arrow head.
            path2 = QPainterPath()
            path2.arcMoveTo(QRectF(4.0, 4.0, 16.0, 16.0), 225)
            path2.arcTo(QRectF(4.0, 4.0, 16.0, 16.0), 225, 145)
            painter.drawPath(path2)
            painter.drawPolygon(
                QPolygonF([
                    QPointF(5.2, 20.5),
                    QPointF(3.7, 15.0),
                    QPointF(9.2, 16.5),
                ])
            )

        return cls._icon_from_painter(draw, "#FFFFFF")

    # ---------------------------------------------------------
    # UI HELPERS
    # ---------------------------------------------------------

    def _panel(self):
        panel = QFrame()
        panel.setObjectName("DraftPanel")
        panel.setStyleSheet("""
            QFrame#DraftPanel {
                background-color: #111F32;
                border: 1px solid #263B53;
                border-radius: 16px;
            }
        """)
        return panel

    def _preview_field_label(self, text):
        label = QLabel(text)
        label.setStyleSheet("""
            QLabel {
                color: #8299B3;
                font-size: 10px;
                font-weight: 800;
                background: transparent;
                border: none;
            }
        """)
        return label

    def _make_action_button(self, text, kind="primary"):
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(33)
        button.setStyleSheet(self._action_button_style(kind))
        return button

    @staticmethod
    def _action_button_style(kind):
        if kind == "danger":
            return """
                QPushButton {
                    background-color: #48212C;
                    color: #FF9AA8;
                    border: none;
                    border-radius: 8px;
                    padding: 8px 10px;
                    font-size: 11px;
                    font-weight: 700;
                }
                QPushButton:hover { background-color: #65303E; }
                QPushButton:pressed { background-color: #391A23; }
                QPushButton:disabled {
                    background-color: #26313F;
                    color: #71849A;
                }
            """

        return """
            QPushButton {
                background-color: #1769A5;
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                padding: 8px 10px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton:hover { background-color: #207DBE; }
            QPushButton:pressed { background-color: #125685; }
            QPushButton:disabled {
                background-color: #26364A;
                color: #71849A;
            }
        """

    # ---------------------------------------------------------
    # BUILD UI
    # ---------------------------------------------------------

    def _build_ui(self):
        self.setObjectName("DraftEmailsPage")

        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        # One outer container. The shared application header is outside
        # this widget, so no second page title is created here.
        container = QFrame()
        container.setObjectName("DraftEmailsContainer")
        container.setStyleSheet("""
            QFrame#DraftEmailsContainer {
                background-color: #0B1422;
                border: 1px solid #17263A;
                border-radius: 21px;
            }
        """)

        root = QVBoxLayout(container)
        root.setContentsMargins(11, 11, 11, 11)
        root.setSpacing(11)

        # -----------------------------------------------------
        # INTEGRATED SEARCH + REFRESH ROW
        # -----------------------------------------------------

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("DraftSearchInput")
        self.search_input.setPlaceholderText(
            "Search recipient, subject, or university..."
        )
        # Lock both controls to the same height; minimum-height alone can
        # allow Qt style metrics to make the button render taller/shorter.
        self.search_input.setFixedHeight(50)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.addAction(
            self._search_icon(),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.search_input.textChanged.connect(self._filter_drafts)
        self.search_input.setStyleSheet("""
            QLineEdit#DraftSearchInput {
                background-color: #14243A;
                color: #EAF2FC;
                border: 1px solid transparent;
                border-radius: 12px;
                padding: 0px 12px;
                font-size: 12px;
                selection-background-color: #24618A;
            }
            QLineEdit#DraftSearchInput:focus {
                border: 1px solid #3477A5;
            }
            QLineEdit#DraftSearchInput::placeholder {
                color: #8FA8C4;
            }
            QLineEdit#DraftSearchInput:disabled {
                color: #71849A;
            }
        """)

        self.refresh_button = QPushButton("Refresh Drafts")
        self.refresh_button.setObjectName("DraftRefreshButton")
        self.refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_button.setFixedHeight(50)
        self.refresh_button.setMinimumWidth(138)
        self.refresh_button.setMaximumHeight(50)
        self.refresh_button.setIcon(self._refresh_icon())
        self.refresh_button.setIconSize(QSize(16, 16))
        self.refresh_button.setStyleSheet("""
            QPushButton#DraftRefreshButton {
                background-color: #1769A5;
                color: #FFFFFF;
                border: none;
                border-radius: 12px;
                padding: 0px 13px;
                font-size: 12px;
                font-weight: 700;
                text-align: center;
            }
            QPushButton#DraftRefreshButton:hover {
                background-color: #207DBE;
            }
            QPushButton#DraftRefreshButton:pressed {
                background-color: #125685;
            }
            QPushButton#DraftRefreshButton:disabled {
                background-color: #26364A;
                color: #71849A;
            }
        """)
        self.refresh_button.clicked.connect(self.refresh)

        toolbar.addWidget(self.search_input, 1)
        toolbar.addWidget(self.refresh_button)
        root.addLayout(toolbar)

        # -----------------------------------------------------
        # GMAIL COMMUNICATION STATUS
        # -----------------------------------------------------

        status_row = QHBoxLayout()
        status_row.setSpacing(7)

        self.status_dot = QLabel("●")
        self.status_dot.setFixedWidth(9)
        self.status_dot.setStyleSheet("""
            QLabel {
                color: #65C7D9;
                font-size: 10px;
                background: transparent;
                border: none;
            }
        """)

        self.status_label = QLabel("Connect Gmail to load your draft emails.")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("""
            QLabel {
                color: #91A5BD;
                font-size: 11px;
                background: transparent;
                border: none;
            }
        """)

        status_row.addWidget(self.status_dot)
        status_row.addWidget(self.status_label, 1)
        root.addLayout(status_row)

        # -----------------------------------------------------
        # MAIN TWO-PANEL SPLITTER
        # -----------------------------------------------------

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setObjectName("DraftEmailsSplitter")
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(12)
        splitter.setStyleSheet("""
            QSplitter#DraftEmailsSplitter::handle {
                background: transparent;
            }
        """)

        # -----------------------------------------------------
        # LEFT PANEL: YOUR DRAFTS
        # -----------------------------------------------------

        list_panel = self._panel()
        list_layout = QVBoxLayout(list_panel)
        list_layout.setContentsMargins(12, 12, 12, 12)
        list_layout.setSpacing(10)

        list_header = QHBoxLayout()
        list_header.setSpacing(8)

        list_title = QLabel("YOUR DRAFTS")
        list_title.setStyleSheet("""
            QLabel {
                color: #EAF2FC;
                font-size: 13px;
                font-weight: 800;
                background: transparent;
                border: none;
            }
        """)

        # Small, dynamic badge: TOTAL with no search; DISPLAYED with search.
        self.visible_count_label = QLabel("0 TOTAL")
        self.visible_count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.visible_count_label.setMinimumWidth(75)
        self.visible_count_label.setStyleSheet("""
            QLabel {
                color: #70D1FF;
                background-color: #173653;
                border: 1px solid #285B80;
                border-radius: 7px;
                padding: 4px 8px;
                font-size: 9px;
                font-weight: 800;
            }
        """)

        list_header.addWidget(list_title)
        list_header.addStretch()
        list_header.addWidget(self.visible_count_label)
        list_layout.addLayout(list_header)

        self.drafts_list = QListWidget()
        self.drafts_list.setObjectName("DraftCardsList")
        self.drafts_list.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.drafts_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.drafts_list.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.drafts_list.setSpacing(0)
        self.drafts_list.setFrameShape(QFrame.Shape.NoFrame)
        self.drafts_list.setAutoFillBackground(True)
        self.drafts_list.setMouseTracking(True)
        self.drafts_list.viewport().setAutoFillBackground(True)
        self.drafts_list.viewport().setMouseTracking(True)
        self.drafts_list.setStyleSheet(f"""
            QListWidget#DraftCardsList {{
                background-color: {self.PANEL_BACKGROUND};
                border: none;
                outline: none;
                padding: 0px;
            }}
            QListWidget#DraftCardsList::viewport {{
                background-color: {self.PANEL_BACKGROUND};
                border: none;
            }}
            QListWidget#DraftCardsList::item {{
                background-color: {self.PANEL_BACKGROUND};
                border: none;
                padding: 0px;
            }}
            QListWidget#DraftCardsList::item:hover,
            QListWidget#DraftCardsList::item:selected {{
                background-color: {self.PANEL_BACKGROUND};
                border: none;
            }}
        """)
        self.drafts_list.currentItemChanged.connect(
            self._on_draft_selected
        )

        list_layout.addWidget(self.drafts_list, 1)

        self.empty_label = QLabel(
            "No draft emails to display.\n\n"
            "Connect Gmail and refresh to retrieve your saved drafts."
        )
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setWordWrap(True)
        self.empty_label.setStyleSheet("""
            QLabel {
                color: #8299B3;
                font-size: 12px;
                background: transparent;
                border: none;
                padding: 20px;
            }
        """)
        self.empty_label.hide()
        list_layout.addWidget(self.empty_label, 1)

        splitter.addWidget(list_panel)

        # -----------------------------------------------------
        # RIGHT PANEL: EMAIL PREVIEW
        # -----------------------------------------------------

        preview_panel = self._panel()
        preview_layout = QVBoxLayout(preview_panel)
        preview_layout.setContentsMargins(12, 12, 12, 12)
        preview_layout.setSpacing(12)

        preview_header = QHBoxLayout()
        preview_header.setSpacing(8)

        preview_title = QLabel("EMAIL PREVIEW")
        preview_title.setStyleSheet("""
            QLabel {
                color: #EAF2FC;
                font-size: 13px;
                font-weight: 800;
                background: transparent;
                border: none;
            }
        """)

        self.preview_badge = QLabel("DRAFT EMAIL")
        self.preview_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_badge.setStyleSheet("""
            QLabel {
                color: #35A5FF;
                background-color: #123354;
                border: none;
                border-radius: 8px;
                padding: 4px 9px;
                font-size: 10px;
                font-weight: 800;
            }
        """)

        preview_header.addWidget(preview_title)
        preview_header.addStretch()
        preview_header.addWidget(self.preview_badge)
        preview_layout.addLayout(preview_header)

        preview_layout.addWidget(self._preview_field_label("RECIPIENT"))

        self.recipient_label = QLabel("No recipient selected.")
        self.recipient_label.setWordWrap(True)
        self.recipient_label.setStyleSheet("""
            QLabel {
                color: #D5E0EE;
                font-size: 12px;
                background: transparent;
                border: none;
            }
        """)
        preview_layout.addWidget(self.recipient_label)

        preview_layout.addWidget(self._preview_field_label("SUBJECT"))

        self.subject_label = QLabel("Select a draft email to view its subject.")
        self.subject_label.setWordWrap(True)
        self.subject_label.setStyleSheet("""
            QLabel {
                color: #F1F6FF;
                font-size: 13px;
                font-weight: 700;
                background: transparent;
                border: none;
            }
        """)
        preview_layout.addWidget(self.subject_label)

        preview_layout.addWidget(self._preview_field_label("LAST SAVED"))

        self.date_label = QLabel("—")
        self.date_label.setStyleSheet("""
            QLabel {
                color: #D5E0EE;
                font-size: 12px;
                background: transparent;
                border: none;
            }
        """)
        preview_layout.addWidget(self.date_label)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFixedHeight(1)
        separator.setStyleSheet(
            "background-color: #263B53; border: none;"
        )
        preview_layout.addWidget(separator)

        preview_layout.addWidget(self._preview_field_label("MESSAGE BODY"))

        self.body_preview = QTextEdit()
        self.body_preview.setObjectName("DraftMessageBody")
        self.body_preview.setReadOnly(True)
        self.body_preview.setPlaceholderText(
            "Select a draft email to preview its contents."
        )
        self.body_preview.setStyleSheet("""
            QTextEdit#DraftMessageBody {
                background-color: #0B1829;
                color: #D7E3F1;
                border: 1px solid transparent;
                border-radius: 9px;
                padding: 9px;
                font-size: 11px;
                selection-background-color: #24618A;
            }
        """)
        preview_layout.addWidget(self.body_preview, 1)

        # -----------------------------------------------------
        # BOTTOM ACTION BUTTONS
        # -----------------------------------------------------

        action_row = QHBoxLayout()
        action_row.setSpacing(8)

        self.delete_button = self._make_action_button(
            "Delete Draft",
            "danger",
        )
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self._delete_selected_draft)

        self.send_button = self._make_action_button(
            "Send Email",
            "primary",
        )
        self.send_button.setEnabled(False)
        self.send_button.clicked.connect(self._send_selected_draft)

        action_row.addWidget(self.delete_button, 1)
        action_row.addWidget(self.send_button, 1)
        preview_layout.addLayout(action_row)

        splitter.addWidget(preview_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([1, 1])

        root.addWidget(splitter, 1)
        page_layout.addWidget(container)

    # ---------------------------------------------------------
    # STATUS
    # ---------------------------------------------------------

    def _set_status(self, message: str, state: str = "info"):
        colors = {
            "info": "#91A5BD",
            "loading": "#F4BD65",
            "success": "#65C7D9",
            "error": "#FF788B",
        }
        color = colors.get(state, colors["info"])

        self.status_label.setText(message)
        self.status_label.setStyleSheet(f"""
            QLabel {{
                color: {color};
                font-size: 11px;
                background: transparent;
                border: none;
            }}
        """)
        self.status_dot.setStyleSheet(f"""
            QLabel {{
                color: {color};
                font-size: 10px;
                background: transparent;
                border: none;
            }}
        """)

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
        self._set_status("Communicating with Gmail...", "loading")
        worker.start()

        return True

    def _release_worker(self, worker):
        if worker in self.workers:
            self.workers.remove(worker)

        self._set_busy(bool(self.workers))

        # Gmail has confirmed the send/create operation. Refresh only after
        # the worker has completed and released the busy state.
        if not self.workers and self._refresh_after_send:
            self._refresh_after_send = False
            self.refresh()

    def _set_busy(self, busy: bool):
        self.refresh_button.setEnabled(not busy)
        self.search_input.setEnabled(not busy)
        self.drafts_list.setEnabled(not busy)

        self.delete_button.setEnabled(
            not busy and self.current_draft is not None
        )
        self.send_button.setEnabled(
            not busy
            and self.current_draft is not None
            and bool(self.current_draft.get("body"))
        )

    # ---------------------------------------------------------
    # DATABASE INTEGRATION
    # ---------------------------------------------------------

    def _get_database(self):
        """Return the shared database, creating it only when necessary."""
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
        """Record a send that Gmail has already confirmed."""
        database = self._get_database()

        return database.record_gmail_draft_sent(
            gmail_draft_id=draft_id,
            gmail_message_id=message_id,
            recipient=recipient,
        )

    # ---------------------------------------------------------
    # REFRESH
    # ---------------------------------------------------------

    def refresh(self):
        if self.workers:
            return

        self._run_worker(
            "list_drafts",
            {"max_results": 100},
        )

    # ---------------------------------------------------------
    # WORKER SUCCESS HANDLER
    # ---------------------------------------------------------

    def _on_operation_succeeded(self, operation, result):
        if operation == "list_drafts":
            self.drafts = result or []
            self.current_draft = None
            self._loading_preview_id = None

            self._populate_list()
            self._clear_preview()

            self._set_status(
                f"{len(self.drafts)} draft emails loaded from Gmail.",
                "success",
            )

        elif operation == "get_draft":
            if not isinstance(result, dict):
                self._loading_preview_id = None
                self._set_status(
                    "Gmail returned an invalid draft email preview.",
                    "error",
                )
                return

            self._show_preview(result)

            for index, draft in enumerate(self.drafts):
                if draft.get("id") == result.get("id"):
                    self.drafts[index] = result
                    break

            selected_item = self.drafts_list.currentItem()
            if selected_item is not None:
                selected_id = selected_item.data(
                    Qt.ItemDataRole.UserRole
                ).get("id")
                if selected_id == result.get("id"):
                    selected_item.setData(
                        Qt.ItemDataRole.UserRole,
                        result,
                    )

            self._loading_preview_id = None
            self._set_status(
                "Complete draft email loaded from Gmail.",
                "success",
            )

        elif operation == "delete_draft":
            deleted_id = self._pending_delete_id

            self.drafts = [
                draft for draft in self.drafts
                if draft.get("id") != deleted_id
            ]

            self._pending_delete_id = None
            self.current_draft = None

            self._populate_list()
            self._clear_preview()

            self._set_status(
                "Draft email deleted from Gmail.",
                "success",
            )

            self.activity_requested.emit(
                "Draft Email Deleted",
                "A draft email was permanently deleted from Gmail.",
                {"gmail_draft_id": deleted_id},
            )

        elif operation == "send_draft":
            self._handle_successful_send(result)

        elif operation == "create_draft":
            self._set_status(
                "Draft email created in Gmail. Refreshing draft list...",
                "success",
            )
            self._refresh_after_send = True

    # ---------------------------------------------------------
    # HANDLE SUCCESSFUL SEND
    # ---------------------------------------------------------

    def _handle_successful_send(self, result):
        """Record Gmail's confirmed send; never issue another send here."""
        if not isinstance(result, dict) or not result.get("success"):
            self._pending_send_context = None
            self._set_status(
                "Gmail did not confirm the send. Check Gmail Sent before "
                "attempting to send this draft email again.",
                "error",
            )
            return

        sent_draft_id = result.get("draft_id")
        sent_message_id = result.get("message_id")

        context = self._pending_send_context or {}
        recipient = context.get("recipient", "")
        subject = context.get("subject", "(No subject)")

        # Gmail has confirmed success. Remove it from this draft list even
        # if the subsequent local database operation fails.
        self.drafts = [
            draft for draft in self.drafts
            if draft.get("id") != sent_draft_id
        ]

        self.current_draft = None
        self._populate_list()
        self._clear_preview()

        self._pending_send_context = None
        self._refresh_after_send = True

        if not sent_message_id:
            self._set_status(
                "Gmail confirmed the send but returned no message ID. "
                "The university status was not updated.",
                "error",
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
                university_name = database_result.get("university_name")
                status = database_result.get("status")
                status_updated = database_result.get(
                    "status_updated",
                    False,
                )

                if university_name and status_updated:
                    self._set_status(
                        f"Draft email sent successfully to {university_name}. "
                        f"University status updated to {status}.",
                        "success",
                    )
                elif university_name:
                    self._set_status(
                        f"Draft email sent successfully to {university_name}. "
                        f"Existing university status preserved: {status}.",
                        "success",
                    )
                else:
                    self._set_status(
                        "Gmail confirmed that the draft email was sent and "
                        "the send was recorded.",
                        "success",
                    )

                # record_gmail_draft_sent() already writes the successful
                # send activity record. Do not create a duplicate event.
                return

            reason = database_result.get(
                "reason",
                "No unique university association was found.",
            )

            self._set_status(
                "Draft email sent successfully through Gmail, but the "
                f"university status was not updated: {reason}",
                "error",
            )

            self.activity_requested.emit(
                "Draft Email Sent",
                "Gmail confirmed that a draft email was sent, but no unique "
                "university record could be updated.",
                {
                    "gmail_draft_id": sent_draft_id,
                    "gmail_message_id": sent_message_id,
                    "recipient": recipient,
                    "subject": subject,
                    "database_result": database_result,
                },
            )

        except Exception as error:
            # The email is already sent. Never retry Gmail sending here.
            self._set_status(
                "Gmail confirmed that the draft email was sent, but the "
                "local university status update failed. Do not resend this "
                f"email. Database error: {type(error).__name__}: {error}",
                "error",
            )

            self.activity_requested.emit(
                "Draft Email Sent",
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

    # ---------------------------------------------------------
    # WORKER FAILURE HANDLER
    # ---------------------------------------------------------

    def _on_operation_failed(self, operation, error_message):
        self._loading_preview_id = None

        self._set_status(
            f"Gmail operation failed: {error_message}",
            "error",
        )

        if operation == "get_draft" and self.current_draft:
            self._show_preview(self.current_draft)

        elif operation == "send_draft":
            self._pending_send_context = None
            self._set_status(
                "Gmail did not confirm the send. Check Gmail Sent before "
                "attempting to send this draft email again. "
                f"Gmail error: {error_message}",
                "error",
            )

        elif operation == "delete_draft":
            self._pending_delete_id = None

    # ---------------------------------------------------------
    # DRAFT CARD
    # ---------------------------------------------------------

    def _create_draft_card(self, draft):
        """Create one flat draft row with a subtle divider underneath."""
        card = QFrame()
        card.setObjectName("DraftCard")
        card.setMinimumHeight(88)
        card.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True,
        )
        card.setStyleSheet(
            f"QFrame#DraftCard {{ background-color: {self.PANEL_BACKGROUND}; border: none; }}"
        )

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 2, 0, 2)
        card_layout.setSpacing(0)

        content = QFrame()
        content.setObjectName("DraftCardContent")
        content.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        content.setMouseTracking(True)
        content.installEventFilter(self)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(8, 7, 8, 7)
        content_layout.setSpacing(5)

        recipient = QLabel(
            str(draft.get("to") or "Unknown recipient")
        )
        recipient.setStyleSheet("""
            QLabel {
                color: #70D1FF;
                font-size: 10px;
                background: transparent;
                border: none;
            }
        """)

        subject = QLabel(
            str(draft.get("subject") or "(No subject)")
        )
        subject.setWordWrap(False)
        subject.setTextInteractionFlags(
            Qt.TextInteractionFlag.NoTextInteraction
        )
        subject.setStyleSheet("""
            QLabel {
                color: #F1F6FF;
                font-size: 12px;
                font-weight: 700;
                background: transparent;
                border: none;
            }
        """)

        date = QLabel(
            str(
                draft.get("created_at")
                or draft.get("date")
                or "—"
            )
        )
        date.setStyleSheet("""
            QLabel {
                color: #91A5BD;
                font-size: 10px;
                background: transparent;
                border: none;
            }
        """)

        content_layout.addWidget(recipient)
        content_layout.addWidget(subject)
        content_layout.addWidget(date)
        card_layout.addWidget(content)

        # A fine, inset divider visually separates each email row. The
        # rounded ends keep it consistent with the rounded row selection.
        divider_track = QWidget()
        divider_track.setObjectName("DraftRowDividerTrack")
        divider_track.setFixedHeight(7)
        divider_track.setStyleSheet(
            "QWidget#DraftRowDividerTrack { background: transparent; border: none; }"
        )
        divider_layout = QHBoxLayout(divider_track)
        divider_layout.setContentsMargins(8, 3, 8, 3)
        divider_layout.setSpacing(0)

        divider = QFrame()
        divider.setObjectName("DraftRowDivider")
        divider.setFixedHeight(1)
        divider.setStyleSheet(
            "QFrame#DraftRowDivider { background-color: #30445D; "
            "border: none; border-radius: 1px; }"
        )
        divider_layout.addWidget(divider)
        card_layout.addWidget(divider_track)

        # Keep references so selection styling changes only the row surface,
        # never the separator line.
        card.content_frame = content
        self._set_card_selected(card, False)
        return card

    def eventFilter(self, watched, event):
        """Give a draft row a clear hover treatment without black item fills."""
        if watched.objectName() == "DraftCardContent":
            card = watched.parentWidget()
            if event.type() == QEvent.Type.Enter:
                self._set_card_selected(
                    card,
                    self.drafts_list.itemWidget(
                        self.drafts_list.currentItem()
                    ) is card if self.drafts_list.currentItem() else False,
                    hovered=True,
                )
            elif event.type() == QEvent.Type.Leave:
                self._set_card_selected(
                    card,
                    self.drafts_list.itemWidget(
                        self.drafts_list.currentItem()
                    ) is card if self.drafts_list.currentItem() else False,
                    hovered=False,
                )
        return super().eventFilter(watched, event)

    @staticmethod
    def _set_card_selected(card, selected, hovered=False):
        content = getattr(card, "content_frame", None)
        if content is None:
            return

        if selected:
            background = "#1B3854"
            border = "#3477A5"
        elif hovered:
            background = "#172B42"
            border = "#294761"
        else:
            background = "#111F32"
            border = "transparent"

        content.setStyleSheet(f"""
            QFrame#DraftCardContent {{
                background-color: {background};
                border: 1px solid {border};
                border-radius: 8px;
            }}
        """)

    def _update_card_selection(self):
        current_row = self.drafts_list.currentRow()

        for row in range(self.drafts_list.count()):
            item = self.drafts_list.item(row)
            card = self.drafts_list.itemWidget(item)
            if card is not None:
                content = getattr(card, "content_frame", None)
                hovered = bool(content and content.underMouse())
                self._set_card_selected(card, row == current_row, hovered)

    # ---------------------------------------------------------
    # POPULATE DRAFT LIST + DYNAMIC COUNT
    # ---------------------------------------------------------

    def _populate_list(self):
        previous_id = (
            self.current_draft.get("id")
            if self.current_draft
            else None
        )

        search_text = self.search_input.text().strip().lower()
        self.drafts_list.blockSignals(True)
        self.drafts_list.clear()

        restored_item = None
        restored_draft = None

        for draft in self.drafts:
            recipient = str(draft.get("to") or "")
            subject = str(draft.get("subject") or "(No subject)")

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

            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, draft)
            item.setSizeHint(QSize(0, 91))
            self.drafts_list.addItem(item)

            card = self._create_draft_card(draft)
            self.drafts_list.setItemWidget(item, card)

            if previous_id and draft.get("id") == previous_id:
                restored_item = item
                restored_draft = draft

        if restored_item is not None:
            self.drafts_list.setCurrentItem(restored_item)
            self.current_draft = restored_draft
        else:
            self.current_draft = None

        self.drafts_list.blockSignals(False)
        self._update_card_selection()

        displayed = self.drafts_list.count()

        if search_text:
            self.visible_count_label.setText(
                f"{displayed} DISPLAYED"
            )
        else:
            self.visible_count_label.setText(
                f"{len(self.drafts)} TOTAL"
            )

        self.empty_label.setVisible(displayed == 0)
        self.drafts_list.setVisible(displayed > 0)

        if not self.drafts:
            self.empty_label.setText(
                "No draft emails found.\n\n"
                "Create a draft email or refresh to check Gmail again."
            )
        elif displayed == 0:
            self.empty_label.setText(
                "No draft emails match your search.\n\n"
                "Try another recipient, subject, or university."
            )

        # If a selected draft was filtered out, clear its old preview.
        if previous_id and restored_item is None:
            self._clear_preview()
        elif restored_draft is not None:
            self._show_preview(restored_draft)

    def _filter_drafts(self, _text):
        self._populate_list()

    # ---------------------------------------------------------
    # SELECTION + PREVIEW
    # ---------------------------------------------------------

    def _on_draft_selected(self, current, previous):
        self._update_card_selection()

        if current is None:
            self.current_draft = None
            self.delete_button.setEnabled(False)
            self.send_button.setEnabled(False)
            return

        draft = current.data(Qt.ItemDataRole.UserRole)
        if not isinstance(draft, dict):
            return

        draft_id = draft.get("id")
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
            self._set_status(
                "Loading complete draft email from Gmail...",
                "loading",
            )
            self._run_worker(
                "get_draft",
                {"draft_id": draft_id},
            )

        self.activity_requested.emit(
            "Draft Email Opened",
            "A draft email was opened for preview.",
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
        self.preview_badge.setText("DRAFT EMAIL")

        self.delete_button.setEnabled(not self.workers)
        self.send_button.setEnabled(
            not self.workers and bool(draft.get("body"))
        )

    def _clear_preview(self):
        self.current_draft = None

        self.recipient_label.setText("No recipient selected.")
        self.subject_label.setText(
            "Select a draft email to view its subject."
        )
        self.date_label.setText("—")
        self.body_preview.clear()
        self.preview_badge.setText("DRAFT EMAIL")

        self.delete_button.setEnabled(False)
        self.send_button.setEnabled(False)

    # ---------------------------------------------------------
    # SEND DRAFT EMAIL
    # ---------------------------------------------------------

    def _send_selected_draft(self):
        if not self.current_draft or self.workers:
            return

        draft = self.current_draft
        draft_id = draft.get("id")

        if not draft_id:
            return

        # Never send a draft based only on a truncated snippet.
        if not draft.get("body"):
            self._set_status(
                "The complete draft email has not loaded. "
                "Load its full preview before sending.",
                "loading",
            )

            if not self._loading_preview_id:
                self._loading_preview_id = draft_id
                self._run_worker(
                    "get_draft",
                    {"draft_id": draft_id},
                )
            return

        recipient = str(draft.get("to") or "").strip()
        subject = str(
            draft.get("subject") or "(No subject)"
        ).strip()

        if not recipient:
            self._set_status(
                "Cannot send this draft email: no recipient was found.",
                "error",
            )
            return

        confirmation = AppConfirmationDialog(
            title="Send Draft Email",
            message=(
                "You are about to send this draft email from your connected "
                "Gmail account. This action cannot be undone."
            ),
            confirm_text="Send Email",
            cancel_text="Cancel",
            danger=False,
            parent=self,
            details=(
                f"Recipient: {recipient}\n"
                f"Subject: {subject}"
            ),
        )

        if confirmation.exec() != QDialog.DialogCode.Accepted:
            return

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
    # DELETE DRAFT EMAIL
    # ---------------------------------------------------------

    def _delete_selected_draft(self):
        if not self.current_draft or self.workers:
            return

        draft_id = self.current_draft.get("id")
        if not draft_id:
            return

        confirmation = AppConfirmationDialog(
            title="Delete Draft Email",
            message=(
                "This permanently deletes the selected draft email from "
                "your connected Gmail account. You cannot undo this action."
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


# Backward compatibility: MainWindow or other modules may still import the
# previous class name. New code should import DraftEmailsPage.
GmailDraftsPage = DraftEmailsPage
