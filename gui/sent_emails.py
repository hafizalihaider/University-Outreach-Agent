
"""Sent Emails page for University Outreach Agent.

Features:
- Search and refresh Gmail sent messages.
- Individual email checkboxes with a manually painted white tick.
- Select All.
- One toolbar Delete button beside Refresh.
- Toolbar Delete removes checked emails, or the open email if none are checked.
- Preview Delete Email removes only the currently open email.
- Move emails to Gmail Trash after confirmation.
- Preserve local records when Gmail deletion fails.
- Background Gmail operations with worker serialization.
"""

from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from PySide6.QtCore import (
    Qt, Signal, QSize, QRectF, QPointF, QUrl
)
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QDesktopServices,
    QPixmap,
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
    QApplication,
    QCheckBox,
    QDialog,
    QStyle,
    QStyleOptionButton,
)

from services.university_message_store import UniversityMessageStore
from gui.app_dialogs import AppConfirmationDialog


# =============================================================
# CUSTOM CHECKBOX
# =============================================================

class VisibleCheckBox(QCheckBox):
    """Checkbox with a manually painted white tick."""

    def paintEvent(self, event):
        super().paintEvent(event)

        if not self.isChecked():
            return

        option = QStyleOptionButton()
        option.initFrom(self)

        indicator_rect = self.style().subElementRect(
            QStyle.SubElement.SE_CheckBoxIndicator,
            option,
            self,
        )

        if not indicator_rect.isValid():
            return

        painter = QPainter(self)
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing,
            True,
        )

        pen = QPen(QColor("#FFFFFF"), 2.1)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        left = indicator_rect.left()
        top = indicator_rect.top()

        painter.drawLine(
            QPointF(left + 3.5, top + 7.5),
            QPointF(left + 6.5, top + 10.5),
        )
        painter.drawLine(
            QPointF(left + 6.5, top + 10.5),
            QPointF(left + 12.0, top + 4.5),
        )

        painter.end()


class SentEmailsPage(QWidget):
    """Display, preview, select, and manage sent Gmail messages."""

    activity_requested = Signal(str, str, dict)

    def __init__(self, database, parent=None):
        super().__init__(parent)

        from services.gmail_worker import GmailWorker

        self.database = database
        self.store = UniversityMessageStore(database)
        self.GmailWorker = GmailWorker

        self.messages: list[dict[str, Any]] = []
        self.current_message: dict[str, Any] | None = None
        self.workers = []

        self._selected_message_id = None
        self.selected_message_ids: set[str] = set()
        self._pending_delete_ids: set[str] = set()

        self._build_ui()
        self._set_status(
            "Connect Gmail to load your sent emails.",
            "info",
        )
        self.refresh()

    # ---------------------------------------------------------
    # ICONS
    # ---------------------------------------------------------

    @staticmethod
    def _icon_from_painter(draw_callback, color="#A9C0D8"):
        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing,
            True,
        )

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
            painter.drawLine(
                QPointF(14.7, 14.7),
                QPointF(20.0, 20.0),
            )

        return cls._icon_from_painter(draw, "#8FA8C4")

    @classmethod
    def _refresh_icon(cls):
        def draw(painter):
            rect = QRectF(4.0, 4.0, 16.0, 16.0)

            path = QPainterPath()
            path.arcMoveTo(rect, 45)
            path.arcTo(rect, 45, 145)
            painter.drawPath(path)

            painter.drawPolygon(QPolygonF([
                QPointF(18.8, 3.5),
                QPointF(20.4, 9.0),
                QPointF(14.9, 7.5),
            ]))

            path2 = QPainterPath()
            path2.arcMoveTo(rect, 225)
            path2.arcTo(rect, 225, 145)
            painter.drawPath(path2)

            painter.drawPolygon(QPolygonF([
                QPointF(5.2, 20.5),
                QPointF(3.7, 15.0),
                QPointF(9.2, 16.5),
            ]))

        return cls._icon_from_painter(draw, "#FFFFFF")

    @classmethod
    def _delete_icon(cls):
        def draw(painter):
            painter.drawLine(QPointF(5, 7), QPointF(19, 7))
            painter.drawLine(QPointF(9, 7), QPointF(9, 5))
            painter.drawLine(QPointF(9, 5), QPointF(15, 5))
            painter.drawLine(QPointF(15, 5), QPointF(15, 7))

            path = QPainterPath()
            path.moveTo(7, 8)
            path.lineTo(8, 20)
            path.lineTo(16, 20)
            path.lineTo(17, 8)
            painter.drawPath(path)

            painter.drawLine(QPointF(10, 10), QPointF(10, 17))
            painter.drawLine(QPointF(14, 10), QPointF(14, 17))

        return cls._icon_from_painter(draw, "#FFFFFF")

    # ---------------------------------------------------------
    # UI HELPERS
    # ---------------------------------------------------------

    def _panel(self):
        panel = QFrame()
        panel.setObjectName("SentPanel")
        panel.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        panel.setStyleSheet("""
            QFrame#SentPanel {
                background-color: #111F32;
                border: 1px solid #263B53;
                border-radius: 16px;
            }
        """)
        return panel

    @staticmethod
    def _preview_field_label(text):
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

    @staticmethod
    def _action_button_style(kind="secondary"):
        if kind == "danger":
            return """
                QPushButton {
                    background-color: #552B38;
                    color: #FFDCE2;
                    border: 1px solid #854052;
                    border-radius: 8px;
                    padding: 8px 12px;
                    font-size: 11px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    background-color: #713548;
                    border-color: #B4566C;
                    color: #FFFFFF;
                }
                QPushButton:pressed {
                    background-color: #45222D;
                }
                QPushButton:disabled {
                    background-color: #26313F;
                    color: #71849A;
                    border-color: #293B50;
                }
            """

        if kind == "primary":
            return """
                QPushButton {
                    background-color: #1769A5;
                    color: #FFFFFF;
                    border: 1px solid #287DB5;
                    border-radius: 8px;
                    padding: 8px 12px;
                    font-size: 11px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    background-color: #207DBE;
                    border-color: #55A6D8;
                }
                QPushButton:pressed {
                    background-color: #125685;
                }
                QPushButton:disabled {
                    background-color: #26364A;
                    color: #71849A;
                    border-color: #293B50;
                }
            """

        return """
            QPushButton {
                background-color: #192B3E;
                color: #B9CCE0;
                border: 1px solid #344B63;
                border-radius: 8px;
                padding: 8px 10px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #214B6D;
                border-color: #4385B0;
                color: #FFFFFF;
            }
            QPushButton:pressed {
                background-color: #173653;
            }
            QPushButton:disabled {
                background-color: #26313F;
                color: #71849A;
                border-color: #293B50;
            }
        """

    def _make_action_button(self, text, kind="secondary"):
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(35)
        button.setStyleSheet(self._action_button_style(kind))
        return button

    @staticmethod
    def _checkbox_style():
        return """
            QCheckBox {
                color: #B9CCE0;
                font-size: 11px;
                font-weight: 700;
                spacing: 6px;
                background: transparent;
                border: none;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border: 1px solid #526B84;
                border-radius: 4px;
                background-color: #14243A;
            }
            QCheckBox::indicator:hover {
                border-color: #70D1FF;
            }
            QCheckBox::indicator:checked {
                background-color: #1769A5;
                border: 1px solid #70D1FF;
            }
            QCheckBox:disabled {
                color: #71849A;
            }
        """

    # ---------------------------------------------------------
    # BUILD UI
    # ---------------------------------------------------------

    def _build_ui(self):
        self.setObjectName("SentEmailsPage")

        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        container = QFrame()
        container.setObjectName("SentEmailsContainer")
        container.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        container.setStyleSheet("""
            QFrame#SentEmailsContainer {
                background-color: #0B1422;
                border: 1px solid #17263A;
                border-radius: 21px;
            }
        """)

        root = QVBoxLayout(container)
        root.setContentsMargins(11, 11, 11, 11)
        root.setSpacing(11)

        # -----------------------------------------------------
        # SEARCH + REFRESH + DELETE
        # -----------------------------------------------------

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SentSearchInput")
        self.search_input.setPlaceholderText(
            "Search recipient, subject, or university..."
        )
        self.search_input.setFixedHeight(50)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.addAction(
            self._search_icon(),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.search_input.textChanged.connect(
            self._filter_messages
        )
        self.search_input.setStyleSheet("""
            QLineEdit#SentSearchInput {
                background-color: #14243A;
                color: #EAF2FC;
                border: 1px solid transparent;
                border-radius: 12px;
                padding: 0px 12px;
                font-size: 12px;
                selection-background-color: #24618A;
            }
            QLineEdit#SentSearchInput:focus {
                border: 1px solid #3477A5;
            }
            QLineEdit#SentSearchInput::placeholder {
                color: #8FA8C4;
            }
            QLineEdit#SentSearchInput:disabled {
                color: #71849A;
            }
        """)

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName("SentRefreshButton")
        self.refresh_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.refresh_button.setFixedHeight(50)
        self.refresh_button.setMinimumWidth(125)
        self.refresh_button.setIcon(self._refresh_icon())
        self.refresh_button.setIconSize(QSize(16, 16))
        self.refresh_button.setStyleSheet("""
            QPushButton#SentRefreshButton {
                background-color: #1769A5;
                color: #FFFFFF;
                border: none;
                border-radius: 12px;
                padding: 0px 13px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton#SentRefreshButton:hover {
                background-color: #207DBE;
            }
            QPushButton#SentRefreshButton:pressed {
                background-color: #125685;
            }
            QPushButton#SentRefreshButton:disabled {
                background-color: #26364A;
                color: #71849A;
            }
        """)
        self.refresh_button.clicked.connect(self.refresh)

        self.toolbar_delete_button = QPushButton("Delete")
        self.toolbar_delete_button.setObjectName(
            "SentToolbarDeleteButton"
        )
        self.toolbar_delete_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.toolbar_delete_button.setFixedHeight(50)
        self.toolbar_delete_button.setMinimumWidth(105)
        self.toolbar_delete_button.setIcon(self._delete_icon())
        self.toolbar_delete_button.setIconSize(QSize(17, 17))
        self.toolbar_delete_button.setStyleSheet("""
            QPushButton#SentToolbarDeleteButton {
                background-color: #552B38;
                color: #FFDCE2;
                border: 1px solid #854052;
                border-radius: 12px;
                padding: 0px 15px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton#SentToolbarDeleteButton:hover {
                background-color: #713548;
                border-color: #B4566C;
                color: #FFFFFF;
            }
            QPushButton#SentToolbarDeleteButton:pressed {
                background-color: #45222D;
            }
            QPushButton#SentToolbarDeleteButton:disabled {
                background-color: #26313F;
                color: #71849A;
                border-color: #293B50;
            }
        """)
        self.toolbar_delete_button.setEnabled(False)
        self.toolbar_delete_button.clicked.connect(
            self.delete_from_toolbar
        )

        toolbar.addWidget(self.search_input, 1)
        toolbar.addWidget(self.refresh_button)
        toolbar.addWidget(self.toolbar_delete_button)
        root.addLayout(toolbar)

        # -----------------------------------------------------
        # GMAIL STATUS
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

        self.status_label = QLabel(
            "Connect Gmail to load your sent emails."
        )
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
        # MAIN SPLITTER
        # -----------------------------------------------------

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setObjectName("SentEmailsSplitter")
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(12)
        splitter.setStyleSheet("""
            QSplitter#SentEmailsSplitter::handle {
                background: transparent;
            }
        """)

        splitter.addWidget(self._build_message_list())
        splitter.addWidget(self._build_reading_panel())
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([1, 1])

        root.addWidget(splitter, 1)
        page_layout.addWidget(container)

    # ---------------------------------------------------------
    # SENT MESSAGE LIST
    # ---------------------------------------------------------

    def _build_message_list(self):
        panel = self._panel()

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)

        title = QLabel("YOUR SENT EMAILS")
        title.setStyleSheet("""
            QLabel {
                color: #EAF2FC;
                font-size: 13px;
                font-weight: 800;
                background: transparent;
                border: none;
            }
        """)

        self.visible_count_label = QLabel("0 TOTAL")
        self.visible_count_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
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

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.visible_count_label)
        layout.addLayout(header)

        selection_toolbar = QHBoxLayout()
        selection_toolbar.setSpacing(7)

        self.select_all_checkbox = VisibleCheckBox("Select All")
        self.select_all_checkbox.setTristate(False)
        self.select_all_checkbox.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.select_all_checkbox.setStyleSheet(
            self._checkbox_style()
        )
        self.select_all_checkbox.toggled.connect(
            self._toggle_select_all
        )

        self.selection_count_label = QLabel("0 selected")
        self.selection_count_label.setStyleSheet("""
            QLabel {
                color: #8299B3;
                font-size: 10px;
                background: transparent;
                border: none;
            }
        """)

        selection_toolbar.addWidget(self.select_all_checkbox)
        selection_toolbar.addWidget(self.selection_count_label)
        selection_toolbar.addStretch()
        layout.addLayout(selection_toolbar)

        self.messages_list = QListWidget()
        self.messages_list.setObjectName("SentCardsList")
        self.messages_list.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.messages_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.messages_list.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        self.messages_list.setSpacing(0)
        self.messages_list.setFrameShape(QFrame.Shape.NoFrame)
        self.messages_list.setAutoFillBackground(False)
        self.messages_list.viewport().setAutoFillBackground(False)
        self.messages_list.setMouseTracking(True)
        self.messages_list.viewport().setMouseTracking(True)
        self.messages_list.setStyleSheet("""
            QListWidget#SentCardsList {
                background: transparent;
                border: none;
                outline: none;
                padding: 0px;
            }
            QListWidget#SentCardsList::viewport {
                background: transparent;
                border: none;
            }
            QListWidget#SentCardsList::item {
                background: transparent;
                border: none;
                padding: 0px;
            }
            QListWidget#SentCardsList::item:hover,
            QListWidget#SentCardsList::item:selected {
                background: transparent;
                border: none;
            }
        """)
        self.messages_list.currentItemChanged.connect(
            self._on_message_selected
        )

        layout.addWidget(self.messages_list, 1)

        self.empty_label = QLabel(
            "No sent emails to display.\n\n"
            "Connect Gmail and refresh to retrieve your sent messages."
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
        layout.addWidget(self.empty_label, 1)

        return panel

    # ---------------------------------------------------------
    # EMAIL PREVIEW
    # ---------------------------------------------------------

    def _build_reading_panel(self):
        panel = self._panel()

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(8)

        title = QLabel("EMAIL PREVIEW")
        title.setStyleSheet("""
            QLabel {
                color: #EAF2FC;
                font-size: 13px;
                font-weight: 800;
                background: transparent;
                border: none;
            }
        """)

        self.preview_badge = QLabel("SENT EMAIL")
        self.preview_badge.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.preview_badge.setStyleSheet("""
            QLabel {
                color: #65D6A5;
                background-color: #153A35;
                border: none;
                border-radius: 8px;
                padding: 4px 9px;
                font-size: 10px;
                font-weight: 800;
            }
        """)

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.preview_badge)
        layout.addLayout(header)

        layout.addWidget(self._preview_field_label("RECIPIENT"))

        self.recipient_label = QLabel("No recipient selected.")
        self.recipient_label.setWordWrap(True)
        self.recipient_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.recipient_label.setStyleSheet("""
            QLabel {
                color: #D5E0EE;
                font-size: 12px;
                background: transparent;
                border: none;
            }
        """)
        layout.addWidget(self.recipient_label)

        layout.addWidget(self._preview_field_label("SUBJECT"))

        self.subject_label = QLabel(
            "Select a sent email to view its subject."
        )
        self.subject_label.setWordWrap(True)
        self.subject_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.subject_label.setStyleSheet("""
            QLabel {
                color: #F1F6FF;
                font-size: 13px;
                font-weight: 700;
                background: transparent;
                border: none;
            }
        """)
        layout.addWidget(self.subject_label)

        layout.addWidget(self._preview_field_label("SENT"))

        self.date_label = QLabel("—")
        self.date_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.date_label.setStyleSheet("""
            QLabel {
                color: #D5E0EE;
                font-size: 12px;
                background: transparent;
                border: none;
            }
        """)
        layout.addWidget(self.date_label)

        layout.addWidget(self._preview_field_label("UNIVERSITY"))

        self.university_label = QLabel("—")
        self.university_label.setWordWrap(True)
        self.university_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.university_label.setStyleSheet("""
            QLabel {
                color: #D5E0EE;
                font-size: 12px;
                background: transparent;
                border: none;
            }
        """)
        layout.addWidget(self.university_label)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFixedHeight(1)
        separator.setStyleSheet(
            "background-color: #263B53; border: none;"
        )
        layout.addWidget(separator)

        layout.addWidget(self._preview_field_label("MESSAGE BODY"))

        self.body_preview = QTextEdit()
        self.body_preview.setObjectName("SentMessageBody")
        self.body_preview.setReadOnly(True)
        self.body_preview.setPlaceholderText(
            "Select a sent email to read its contents."
        )
        self.body_preview.setStyleSheet("""
            QTextEdit#SentMessageBody {
                background-color: #0B1829;
                color: #D7E3F1;
                border: 1px solid transparent;
                border-radius: 9px;
                padding: 9px;
                font-size: 11px;
                selection-background-color: #24618A;
            }
        """)
        layout.addWidget(self.body_preview, 1)

        # -----------------------------------------------------
        # PREVIEW ACTIONS
        # -----------------------------------------------------

        actions = QHBoxLayout()
        actions.setSpacing(7)

        self.delete_email_button = self._make_action_button(
            "Delete Email",
            "danger",
        )
        self.delete_email_button.setEnabled(False)
        self.delete_email_button.clicked.connect(
            self.delete_open_message
        )

        self.copy_body_button = self._make_action_button(
            "Copy Body"
        )
        self.copy_body_button.setEnabled(False)
        self.copy_body_button.clicked.connect(self.copy_body)

        self.copy_details_button = self._make_action_button(
            "Copy Details"
        )
        self.copy_details_button.setEnabled(False)
        self.copy_details_button.clicked.connect(self.copy_details)

        self.open_gmail_button = self._make_action_button(
            "Open Gmail Conversation",
            "primary",
        )
        self.open_gmail_button.setEnabled(False)
        self.open_gmail_button.clicked.connect(
            self.open_gmail_conversation
        )

        actions.addWidget(self.delete_email_button)
        actions.addWidget(self.copy_body_button)
        actions.addWidget(self.copy_details_button)
        actions.addStretch()
        actions.addWidget(self.open_gmail_button)

        layout.addLayout(actions)

        return panel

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

        self.status_label.setText(str(message))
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

        try:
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
            self._set_status(
                "Communicating with Gmail...",
                "loading",
            )

            worker.start()
            return True

        except Exception as error:
            self._set_busy(False)
            self._set_status(
                f"Could not start Gmail operation: "
                f"{type(error).__name__}: {error}",
                "error",
            )
            return False

    def _release_worker(self, worker):
        if worker in self.workers:
            self.workers.remove(worker)

        self._set_busy(bool(self.workers))

    def _set_busy(self, busy: bool):
        self.refresh_button.setEnabled(not busy)
        self.search_input.setEnabled(not busy)
        self.messages_list.setEnabled(not busy)

        self.refresh_button.setText(
            "Refreshing..." if busy else "Refresh"
        )

        self._update_action_buttons()
        self._update_selection_controls()

        for row in range(self.messages_list.count()):
            item = self.messages_list.item(row)
            card = self.messages_list.itemWidget(item)

            checkbox = getattr(
                card,
                "selection_checkbox",
                None,
            ) if card else None

            if checkbox:
                checkbox.setEnabled(not busy)

    def _update_action_buttons(self):
        has_message = self.current_message is not None
        busy = bool(self.workers)

        self.delete_email_button.setEnabled(
            has_message and not busy
        )
        self.copy_body_button.setEnabled(
            has_message and not busy
        )
        self.copy_details_button.setEnabled(
            has_message and not busy
        )
        self.open_gmail_button.setEnabled(
            has_message
            and bool(self.current_message.get("gmail_thread_id"))
            and not busy
        )

    # ---------------------------------------------------------
    # REFRESH / GMAIL SYNCHRONIZATION
    # ---------------------------------------------------------

    def refresh(self):
        if self.workers:
            return

        self._selected_message_id = (
            self.current_message.get("gmail_message_id")
            if self.current_message
            else self._selected_message_id
        )

        self._run_worker("sync_university_messages", {})

    def _on_operation_succeeded(self, operation, result):
        if operation == "sync_university_messages":
            try:
                self.messages = self.store.get_messages("sent") or []

                existing_ids = {
                    self._message_id(message)
                    for message in self.messages
                }

                self.selected_message_ids.intersection_update(
                    existing_ids
                )

                self._populate_list()

                if self._selected_message_id:
                    self._restore_selection(
                        self._selected_message_id
                    )

                self._set_status(
                    f"{len(self.messages)} sent emails loaded from Gmail.",
                    "success",
                )

            except Exception as error:
                self._set_status(
                    "Gmail synchronized, but sent emails could not "
                    "be loaded: "
                    f"{type(error).__name__}: {error}",
                    "error",
                )
            return

        if operation == "trash_messages":
            result = result or {}

            succeeded = [
                str(value)
                for value in result.get("succeeded", [])
                if value
            ]

            failed = result.get("failed", [])

            # Some workers return a single-message result rather than
            # succeeded[]. Accept that shape only when success is explicit.
            if (
                not succeeded
                and result.get("success") is True
                and result.get("message_id")
            ):
                succeeded = [str(result["message_id"])]

            self._finish_successful_deletions(succeeded)

            if failed:
                self._set_status(
                    f"{len(succeeded)} email(s) moved to Trash; "
                    f"{len(failed)} failed. Failed emails remain in the list.",
                    "error",
                )
            elif succeeded:
                self._set_status(
                    f"{len(succeeded)} email(s) moved to Gmail Trash.",
                    "success",
                )
            else:
                self._pending_delete_ids.clear()
                self._set_status(
                    "Gmail did not report any successfully deleted emails. "
                    "The local records were preserved.",
                    "error",
                )

    def _on_operation_failed(self, operation, error_message):
        self._pending_delete_ids.clear()

        self._set_status(
            f"Gmail operation failed: {error_message}",
            "error",
        )

    # ---------------------------------------------------------
    # MESSAGE IDENTIFICATION
    # ---------------------------------------------------------

    @staticmethod
    def _message_id(message):
        if not isinstance(message, dict):
            return ""

        return str(
            message.get("gmail_message_id") or ""
        ).strip()

    # ---------------------------------------------------------
    # MESSAGE CARD
    # ---------------------------------------------------------

    def _create_message_card(self, message):
        message_id = self._message_id(message)

        card = QFrame()
        card.setObjectName("SentCard")
        card.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        card.setAutoFillBackground(False)
        card.setMinimumHeight(88)
        card.setStyleSheet("""
            QFrame#SentCard {
                background: transparent;
                border: none;
            }
        """)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 2, 0, 2)
        card_layout.setSpacing(0)

        content = QFrame()
        content.setObjectName("SentCardContent")
        content.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        content.setAutoFillBackground(False)
        content.setStyleSheet("""
            QFrame#SentCardContent {
                background-color: #111F32;
                border: 1px solid transparent;
                border-radius: 8px;
            }
        """)

        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(8, 7, 8, 7)
        content_layout.setSpacing(9)

        checkbox = VisibleCheckBox()
        checkbox.setObjectName("SentMessageCheckbox")
        checkbox.setChecked(
            message_id in self.selected_message_ids
        )
        checkbox.setToolTip("Select this email")
        checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
        checkbox.setStyleSheet(self._checkbox_style())

        checkbox.toggled.connect(
            lambda checked, mid=message_id:
                self._set_message_checked(mid, checked)
        )

        content_layout.addWidget(
            checkbox,
            0,
            Qt.AlignmentFlag.AlignVCenter,
        )

        details_widget = QWidget()
        details_widget.setObjectName("SentCardDetails")
        details_widget.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True,
        )
        details_widget.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        details_widget.setAutoFillBackground(False)
        details_widget.setStyleSheet("""
            QWidget#SentCardDetails {
                background: transparent;
                border: none;
            }
            QLabel {
                background: transparent;
                border: none;
            }
        """)

        details_layout = QVBoxLayout(details_widget)
        details_layout.setContentsMargins(0, 0, 0, 0)
        details_layout.setSpacing(5)

        recipient = QLabel(
            str(message.get("to_recipients") or "Unknown recipient")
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
            str(message.get("subject") or "(No subject)")
        )
        subject.setWordWrap(False)
        subject.setStyleSheet("""
            QLabel {
                color: #F1F6FF;
                font-size: 12px;
                font-weight: 700;
                background: transparent;
                border: none;
            }
        """)

        university = str(
            message.get("university_names")
            or "Unmatched university"
        )
        sent_date = self._format_date(message)

        metadata = QLabel(
            f"{university}  •  {sent_date}"
        )
        metadata.setWordWrap(False)
        metadata.setStyleSheet("""
            QLabel {
                color: #91A5BD;
                font-size: 10px;
                background: transparent;
                border: none;
            }
        """)

        details_layout.addWidget(recipient)
        details_layout.addWidget(subject)
        details_layout.addWidget(metadata)

        content_layout.addWidget(details_widget, 1)
        card_layout.addWidget(content)

        divider_track = QWidget()
        divider_track.setObjectName("SentRowDividerTrack")
        divider_track.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        divider_track.setAutoFillBackground(False)
        divider_track.setFixedHeight(7)
        divider_track.setStyleSheet("""
            QWidget#SentRowDividerTrack {
                background: transparent;
                border: none;
            }
        """)

        divider_layout = QHBoxLayout(divider_track)
        divider_layout.setContentsMargins(8, 3, 8, 3)
        divider_layout.setSpacing(0)

        divider = QFrame()
        divider.setObjectName("SentRowDivider")
        divider.setFixedHeight(1)
        divider.setStyleSheet("""
            QFrame#SentRowDivider {
                background-color: #30445D;
                border: none;
            }
        """)

        divider_layout.addWidget(divider)
        card_layout.addWidget(divider_track)

        card.content_frame = content
        card.selection_checkbox = checkbox

        return card

    def _set_card_selected(self, card, selected, hovered=False):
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
            QFrame#SentCardContent {{
                background-color: {background};
                border: 1px solid {border};
                border-radius: 8px;
            }}
        """)

    def _update_card_selection(self):
        current_row = self.messages_list.currentRow()

        for row in range(self.messages_list.count()):
            item = self.messages_list.item(row)
            card = self.messages_list.itemWidget(item)

            if card is not None:
                self._set_card_selected(
                    card,
                    row == current_row,
                )

    # ---------------------------------------------------------
    # CHECKBOX SELECTION
    # ---------------------------------------------------------

    def _visible_message_ids(self):
        result = []

        for row in range(self.messages_list.count()):
            item = self.messages_list.item(row)
            message = item.data(Qt.ItemDataRole.UserRole)

            if isinstance(message, dict):
                message_id = self._message_id(message)
                if message_id:
                    result.append(message_id)

        return result

    def _set_message_checked(self, message_id, checked):
        if not message_id:
            return

        if checked:
            self.selected_message_ids.add(message_id)
        else:
            self.selected_message_ids.discard(message_id)

        self._update_selection_controls()

    def _toggle_select_all(self, checked):
        visible_ids = self._visible_message_ids()

        if checked:
            self.selected_message_ids.update(visible_ids)
        else:
            self.selected_message_ids.difference_update(visible_ids)

        self._refresh_checkbox_widgets()
        self._update_selection_controls()

    def _refresh_checkbox_widgets(self):
        for row in range(self.messages_list.count()):
            item = self.messages_list.item(row)
            message = item.data(Qt.ItemDataRole.UserRole)
            card = self.messages_list.itemWidget(item)

            if not isinstance(message, dict) or card is None:
                continue

            checkbox = getattr(
                card,
                "selection_checkbox",
                None,
            )

            if checkbox is None:
                continue

            message_id = self._message_id(message)

            checkbox.blockSignals(True)
            checkbox.setChecked(
                message_id in self.selected_message_ids
            )
            checkbox.blockSignals(False)

    def _update_selection_controls(self):
        visible_ids = self._visible_message_ids()

        all_visible_checked = (
            bool(visible_ids)
            and all(
                message_id in self.selected_message_ids
                for message_id in visible_ids
            )
        )

        self.selection_count_label.setText(
            f"{len(self.selected_message_ids)} selected"
        )

        self.select_all_checkbox.blockSignals(True)
        self.select_all_checkbox.setChecked(all_visible_checked)
        self.select_all_checkbox.blockSignals(False)

        enabled = not self.workers

        self.select_all_checkbox.setEnabled(
            bool(visible_ids) and enabled
        )

        # The toolbar button can delete checked messages, or the open
        # message when nothing is checked.
        has_checked = bool(self.selected_message_ids)
        has_open_message = self.current_message is not None

        self.toolbar_delete_button.setEnabled(
            enabled and (has_checked or has_open_message)
        )

    # ---------------------------------------------------------
    # POPULATE LIST + SEARCH
    # ---------------------------------------------------------

    def _populate_list(self):
        previous_id = (
            self.current_message.get("gmail_message_id")
            if self.current_message
            else self._selected_message_id
        )

        search_text = (
            self.search_input.text().strip().casefold()
        )

        self.messages_list.blockSignals(True)
        self.messages_list.clear()

        restored_item = None
        restored_message = None

        for message in self.messages:
            searchable = " ".join(
                str(value or "")
                for value in (
                    message.get("sender"),
                    message.get("to_recipients"),
                    message.get("cc_recipients"),
                    message.get("bcc_recipients"),
                    message.get("subject"),
                    message.get("body"),
                    message.get("snippet"),
                    message.get("university_names"),
                )
            ).casefold()

            if search_text and search_text not in searchable:
                continue

            item = QListWidgetItem()
            item.setData(
                Qt.ItemDataRole.UserRole,
                message,
            )
            item.setSizeHint(QSize(0, 91))

            self.messages_list.addItem(item)

            card = self._create_message_card(message)
            self.messages_list.setItemWidget(item, card)

            if (
                previous_id
                and message.get("gmail_message_id") == previous_id
            ):
                restored_item = item
                restored_message = message

        if restored_item is not None:
            self.messages_list.setCurrentItem(restored_item)
            self.current_message = restored_message
            self._selected_message_id = previous_id
        else:
            self.current_message = None

        self.messages_list.blockSignals(False)

        self._update_card_selection()
        self._update_selection_controls()

        displayed = self.messages_list.count()

        if search_text:
            self.visible_count_label.setText(
                f"{displayed} DISPLAYED"
            )
        else:
            self.visible_count_label.setText(
                f"{len(self.messages)} TOTAL"
            )

        self.empty_label.setVisible(displayed == 0)
        self.messages_list.setVisible(displayed > 0)

        if not self.messages:
            self.empty_label.setText(
                "No sent emails found.\n\n"
                "Send an email from Gmail or the application, then refresh "
                "to synchronize your sent messages."
            )
        elif displayed == 0:
            self.empty_label.setText(
                "No sent emails match your search.\n\n"
                "Try another recipient, subject, or university."
            )

        if restored_message is not None:
            self._show_message_preview(restored_message)
        else:
            self._clear_preview()

    def _filter_messages(self, _text):
        self._populate_list()

    # ---------------------------------------------------------
    # DATE FORMATTING
    # ---------------------------------------------------------

    @staticmethod
    def _timestamp_value(message):
        date_header = message.get("date_header")

        if date_header:
            try:
                parsed = parsedate_to_datetime(
                    str(date_header)
                )

                if parsed.tzinfo is None:
                    parsed = parsed.replace(
                        tzinfo=timezone.utc
                    )

                return parsed.timestamp()

            except (TypeError, ValueError, OverflowError):
                pass

        internal_date = message.get("internal_date")

        if internal_date:
            try:
                return float(internal_date) / 1000
            except (TypeError, ValueError, OverflowError):
                pass

        return None

    @classmethod
    def _format_date(cls, message):
        timestamp = cls._timestamp_value(message)

        if timestamp is not None:
            try:
                return datetime.fromtimestamp(
                    timestamp,
                    tz=timezone.utc,
                ).astimezone().strftime(
                    "%d %b %Y, %I:%M %p"
                )

            except (ValueError, OverflowError, OSError):
                pass

        return "—"

    # ---------------------------------------------------------
    # MESSAGE SELECTION + PREVIEW
    # ---------------------------------------------------------

    def _on_message_selected(self, current, previous):
        self._update_card_selection()

        if current is None:
            self.current_message = None
            self._selected_message_id = None
            self._clear_preview()
            self._update_selection_controls()
            return

        message = current.data(Qt.ItemDataRole.UserRole)

        if not isinstance(message, dict):
            return

        message_id = message.get("gmail_message_id")
        if not message_id:
            return

        self._selected_message_id = message_id

        try:
            complete_message = self.store.get_message(
                message_id
            )

        except Exception as error:
            self.current_message = None
            self._clear_preview()
            self._set_status(
                f"Could not load the selected email: {error}",
                "error",
            )
            return

        if (
            complete_message is None
            or complete_message.get("direction") != "sent"
        ):
            self.current_message = None
            self._clear_preview()
            return

        self.current_message = complete_message
        self._show_message_preview(complete_message)

        self.activity_requested.emit(
            "Sent Email Opened",
            "A sent email was opened for preview.",
            {"gmail_message_id": message_id},
        )

        self._update_selection_controls()

    def _show_message_preview(self, message):
        self.current_message = message

        self.recipient_label.setText(
            str(message.get("to_recipients") or "—")
        )
        self.subject_label.setText(
            str(message.get("subject") or "(No subject)")
        )
        self.date_label.setText(
            self._format_date(message)
        )
        self.university_label.setText(
            str(message.get("university_names") or "Unmatched")
        )

        body = (
            message.get("body")
            or message.get("snippet")
            or "No message body was stored."
        )

        self.body_preview.setPlainText(str(body))
        self.preview_badge.setText("SENT EMAIL")

        self._update_action_buttons()
        self._update_selection_controls()

    def _clear_preview(self):
        self.current_message = None

        self.recipient_label.setText("No recipient selected.")
        self.subject_label.setText(
            "Select a sent email to view its subject."
        )
        self.date_label.setText("—")
        self.university_label.setText("—")
        self.body_preview.clear()
        self.preview_badge.setText("SENT EMAIL")

        self.delete_email_button.setEnabled(False)
        self.copy_body_button.setEnabled(False)
        self.copy_details_button.setEnabled(False)
        self.open_gmail_button.setEnabled(False)

        self._update_selection_controls()

    def _restore_selection(self, message_id):
        for row in range(self.messages_list.count()):
            item = self.messages_list.item(row)
            message = item.data(Qt.ItemDataRole.UserRole)

            if (
                isinstance(message, dict)
                and message.get("gmail_message_id") == message_id
            ):
                self.messages_list.setCurrentItem(item)
                self.messages_list.scrollToItem(item)
                return True

        return False

    # ---------------------------------------------------------
    # DELETE CONFIRMATION
    # ---------------------------------------------------------

    def _confirm_move_to_trash(
        self,
        title: str,
        message: str,
        details: str,
    ) -> bool:
        confirmation = AppConfirmationDialog(
            title=title,
            message=message,
            confirm_text="Move to Trash",
            cancel_text="Cancel",
            danger=True,
            parent=self,
            details=details,
        )

        return (
            confirmation.exec()
            == QDialog.DialogCode.Accepted
        )

    # ---------------------------------------------------------
    # TOOLBAR DELETE
    # ---------------------------------------------------------

    def delete_from_toolbar(self):
        if self.workers:
            return

        selected_ids = [
            self._message_id(message)
            for message in self.messages
            if (
                self._message_id(message)
                and self._message_id(message)
                in self.selected_message_ids
            )
        ]

        if selected_ids:
            self._delete_message_ids(
                selected_ids,
                selected=True,
            )
            return

        # No checkbox selection: use the currently open message.
        self.delete_open_message()

    # ---------------------------------------------------------
    # PREVIEW DELETE
    # ---------------------------------------------------------

    def delete_open_message(self):
        if self.workers or not self.current_message:
            return

        message_id = self._message_id(self.current_message)

        if not message_id:
            self._set_status(
                "The selected email has no Gmail message ID.",
                "error",
            )
            return

        subject = str(
            self.current_message.get("subject")
            or "(No subject)"
        )
        recipient = str(
            self.current_message.get("to_recipients")
            or "Unknown recipient"
        )

        confirmed = self._confirm_move_to_trash(
            "Delete Sent Email",
            (
                "Move this sent email to Gmail Trash? "
                "It will be removed from the Sent Emails list "
                "after Gmail confirms the operation."
            ),
            (
                f"Recipient: {recipient}\n"
                f"Subject: {subject}\n\n"
                "This action affects only the email currently open "
                "in the preview."
            ),
        )

        if not confirmed:
            return

        self._delete_message_ids(
            [message_id],
            selected=False,
        )

    # ---------------------------------------------------------
    # DELETE OPERATION
    # ---------------------------------------------------------

    def _delete_message_ids(
        self,
        message_ids: list[str],
        selected: bool = False,
    ):
        if self.workers:
            return

        unique_ids = list(dict.fromkeys(
            str(message_id)
            for message_id in message_ids
            if message_id
        ))

        if not unique_ids:
            self._set_status(
                "No valid Gmail message IDs were selected.",
                "error",
            )
            return

        if selected and len(unique_ids) > 1:
            confirmed = self._confirm_move_to_trash(
                "Move Selected Emails to Trash",
                (
                    f"Move {len(unique_ids)} selected email(s) "
                    "to Gmail Trash?"
                ),
                (
                    f"Selected emails: {len(unique_ids)}\n\n"
                    "Only checked emails will be affected. "
                    "Unchecked emails will remain untouched."
                ),
            )

            if not confirmed:
                return

        elif selected and len(unique_ids) == 1:
            message = next(
                (
                    item for item in self.messages
                    if self._message_id(item) == unique_ids[0]
                ),
                {},
            )

            confirmed = self._confirm_move_to_trash(
                "Move Selected Email to Trash",
                "Move this selected email to Gmail Trash?",
                (
                    f"Recipient: "
                    f"{message.get('to_recipients') or 'Unknown'}\n"
                    f"Subject: "
                    f"{message.get('subject') or '(No subject)'}"
                ),
            )

            if not confirmed:
                return

        self._pending_delete_ids = set(unique_ids)

        started = self._run_worker(
            "trash_messages",
            {"message_ids": unique_ids},
        )

        if not started:
            self._pending_delete_ids.clear()

    # ---------------------------------------------------------
    # UPDATE UI AFTER GMAIL CONFIRMS DELETION
    # ---------------------------------------------------------

    def _finish_successful_deletions(self, message_ids):
        successful_ids = {
            str(message_id)
            for message_id in message_ids
            if message_id
        }

        if not successful_ids:
            self._pending_delete_ids.clear()
            return

        # GmailWorker is responsible for removing local store records
        # only after Gmail confirms that the messages were trashed.
        self.messages = [
            message
            for message in self.messages
            if self._message_id(message) not in successful_ids
        ]

        self.selected_message_ids.difference_update(
            successful_ids
        )

        current_id = (
            self._message_id(self.current_message)
            if self.current_message
            else None
        )

        if current_id in successful_ids:
            self.current_message = None
            self._selected_message_id = None

        self._pending_delete_ids.difference_update(
            successful_ids
        )

        self._populate_list()

        for message_id in successful_ids:
            self.activity_requested.emit(
                "Sent Email Moved to Trash",
                "A sent email was successfully moved to Gmail Trash.",
                {"gmail_message_id": message_id},
            )

        self._update_selection_controls()
        self._update_action_buttons()

    # ---------------------------------------------------------
    # COPY ACTIONS
    # ---------------------------------------------------------

    def copy_body(self):
        if not self.current_message:
            return

        body = (
            self.current_message.get("body")
            or self.current_message.get("snippet")
            or ""
        )

        QApplication.clipboard().setText(str(body))

        self._set_status(
            "Message body copied to clipboard.",
            "success",
        )

    def copy_details(self):
        if not self.current_message:
            return

        message = self.current_message

        details = [
            f"From: {message.get('sender') or '—'}",
            f"To: {message.get('to_recipients') or '—'}",
            f"CC: {message.get('cc_recipients') or '—'}",
            f"BCC: {message.get('bcc_recipients') or '—'}",
            f"Sent: {self._format_date(message)}",
            (
                "University: "
                f"{message.get('university_names') or 'Unmatched'}"
            ),
            f"Subject: {message.get('subject') or '(No subject)'}",
            "",
            "Message:",
            (
                message.get("body")
                or message.get("snippet")
                or "No message body was stored."
            ),
        ]

        QApplication.clipboard().setText(
            "\n".join(str(value) for value in details)
        )

        self._set_status(
            "Message details copied to clipboard.",
            "success",
        )

    # ---------------------------------------------------------
    # OPEN GMAIL
    # ---------------------------------------------------------

    def open_gmail_conversation(self):
        if not self.current_message:
            return

        thread_id = self.current_message.get(
            "gmail_thread_id"
        )

        if not thread_id:
            self._set_status(
                "No Gmail conversation ID is available for this email.",
                "error",
            )
            return

        url = QUrl(
            f"https://mail.google.com/mail/u/0/#all/{thread_id}"
        )

        if not QDesktopServices.openUrl(url):
            self._set_status(
                "Could not open the Gmail conversation.",
                "error",
            )
