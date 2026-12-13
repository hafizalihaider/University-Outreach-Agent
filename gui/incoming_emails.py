"""
Incoming Emails page for University Outreach Agent.

Features:
- Synchronizes verified university-related incoming Gmail messages.
- Displays searchable message cards and a detailed preview.
- Preserves the existing reply workflow.
- Supports individual and bulk message selection.
- Moves confirmed deletions to Gmail Trash.
- Removes messages from the local store only after Gmail confirms success.
"""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

from gui.reply_composer import ReplyComposerDialog
from gui.app_dialogs import AppConfirmationDialog

from PySide6.QtCore import Qt, Signal, QSize, QUrl, QRectF, QPointF
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QDesktopServices,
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


class IncomingEmailsPage(QWidget):
    """Display, search, preview, reply to, and delete incoming emails."""

    reply_requested = Signal(object)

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

    def __init__(self, database=None, parent=None):
        super().__init__(parent)

        from services.gmail_worker import GmailWorker

        self.database = database
        self.store = UniversityMessageStore(database)
        self.GmailWorker = GmailWorker

        self.messages: list[dict[str, Any]] = []
        self.current_message: dict[str, Any] | None = None
        self.workers = []

        self.selected_message_ids: set[str] = set()

        self._build_ui()

        self._set_status(
            "Refresh to retrieve incoming university emails from Gmail.",
            "info",
        )
        self.refresh()

    # ---------------------------------------------------------
    # UI HELPERS
    # ---------------------------------------------------------

    @staticmethod
    def _panel():
        panel = QFrame()
        panel.setObjectName("IncomingPanel")
        panel.setStyleSheet("""
            QFrame#IncomingPanel {
                background-color: #111F32;
                border: 1px solid #263B53;
                border-radius: 12px;
            }
        """)
        return panel

    @staticmethod
    def _field_label(text):
        label = QLabel(text)
        label.setStyleSheet("""
            QLabel {
                color: #8299B3;
                font-size: 9px;
                font-weight: 800;
                letter-spacing: 1px;
                background: transparent;
                border: none;
            }
        """)
        return label

    @staticmethod
    def _icon_from_painter(draw_callback, color="#A9C0D8"):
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
            painter.drawLine(
                QPointF(14.7, 14.7),
                QPointF(20.0, 20.0),
            )

        return cls._icon_from_painter(draw, "#8FA8C4")

    @classmethod
    def _refresh_icon(cls):
        def draw(painter):
            path = QPainterPath()
            path.arcMoveTo(QRectF(4.0, 4.0, 16.0, 16.0), 45)
            path.arcTo(QRectF(4.0, 4.0, 16.0, 16.0), 45, 145)
            painter.drawPath(path)

            painter.drawPolygon(QPolygonF([
                QPointF(18.8, 3.5),
                QPointF(20.4, 9.0),
                QPointF(14.9, 7.5),
            ]))

            path2 = QPainterPath()
            path2.arcMoveTo(QRectF(4.0, 4.0, 16.0, 16.0), 225)
            path2.arcTo(QRectF(4.0, 4.0, 16.0, 16.0), 225, 145)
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

    def _make_button(self, text, kind="secondary"):
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(33)

        if kind == "primary":
            style = """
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
        elif kind == "danger":
            style = """
                QPushButton {
                    background-color: #48212C;
                    color: #FF9AA8;
                    border: 1px solid #65303E;
                    border-radius: 8px;
                    padding: 8px 10px;
                    font-size: 11px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    background-color: #65303E;
                    color: #FFFFFF;
                }
                QPushButton:pressed { background-color: #391A23; }
                QPushButton:disabled {
                    background-color: #26313F;
                    color: #71849A;
                    border-color: #26313F;
                }
            """
        else:
            style = """
                QPushButton {
                    background-color: #172A40;
                    color: #C8D7E8;
                    border: 1px solid #30465E;
                    border-radius: 8px;
                    padding: 8px 10px;
                    font-size: 11px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    color: #FFFFFF;
                    background-color: #203B57;
                    border-color: #47708F;
                }
                QPushButton:pressed { background-color: #14243A; }
                QPushButton:disabled {
                    background-color: #172538;
                    color: #71859C;
                    border-color: #263B53;
                }
            """

        button.setStyleSheet(style)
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

    @staticmethod
    def _make_checkbox(text=""):
        checkbox = VisibleCheckBox(text)
        checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
        checkbox.setStyleSheet(IncomingEmailsPage._checkbox_style())
        return checkbox

    # ---------------------------------------------------------
    # MAIN UI
    # ---------------------------------------------------------

    def _build_ui(self):
        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        container = QFrame()
        container.setObjectName("IncomingEmailsContainer")
        container.setStyleSheet("""
            QFrame#IncomingEmailsContainer {
                background-color: #0B1422;
                border: 1px solid #17263A;
                border-radius: 21px;
            }
        """)

        root = QVBoxLayout(container)
        root.setContentsMargins(11, 11, 11, 11)
        root.setSpacing(11)

        # SEARCH AND ACTION TOOLBAR

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("IncomingSearch")
        self.search_input.setPlaceholderText(
            "Search sender, recipient, university, subject, or message..."
        )
        self.search_input.setFixedHeight(50)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.addAction(
            self._search_icon(),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.search_input.setStyleSheet("""
            QLineEdit#IncomingSearch {
                background-color: #14243A;
                color: #EAF2FC;
                border: 1px solid transparent;
                border-radius: 12px;
                padding: 0px 12px;
                font-size: 12px;
                selection-background-color: #24618A;
            }
            QLineEdit#IncomingSearch:focus {
                border: 1px solid #3477A5;
            }
            QLineEdit#IncomingSearch::placeholder {
                color: #8FA8C4;
            }
            QLineEdit#IncomingSearch:disabled {
                color: #71849A;
            }
        """)
        self.search_input.textChanged.connect(self._populate_list)

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setObjectName("IncomingRefreshButton")
        self.refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_button.setFixedHeight(50)
        self.refresh_button.setMinimumWidth(125)
        self.refresh_button.setMaximumHeight(50)
        self.refresh_button.setIcon(self._refresh_icon())
        self.refresh_button.setIconSize(QSize(16, 16))
        self.refresh_button.setStyleSheet("""
            QPushButton#IncomingRefreshButton {
                background-color: #1769A5;
                color: #FFFFFF;
                border: none;
                border-radius: 12px;
                padding: 0px 13px;
                font-size: 12px;
                font-weight: 700;
                text-align: center;
            }
            QPushButton#IncomingRefreshButton:hover {
                background-color: #207DBE;
            }
            QPushButton#IncomingRefreshButton:pressed {
                background-color: #125685;
            }
            QPushButton#IncomingRefreshButton:disabled {
                background-color: #26364A;
                color: #71849A;
            }
        """)
        self.refresh_button.clicked.connect(self.refresh)

        self.toolbar_delete_button = QPushButton("Delete")
        self.toolbar_delete_button.setObjectName(
            "IncomingToolbarDeleteButton"
        )
        self.toolbar_delete_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.toolbar_delete_button.setFixedHeight(50)
        self.toolbar_delete_button.setMinimumWidth(105)
        self.toolbar_delete_button.setIcon(self._delete_icon())
        self.toolbar_delete_button.setIconSize(QSize(17, 17))
        self.toolbar_delete_button.setStyleSheet("""
            QPushButton#IncomingToolbarDeleteButton {
                background-color: #552B38;
                color: #FFDCE2;
                border: 1px solid #854052;
                border-radius: 12px;
                padding: 0px 15px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton#IncomingToolbarDeleteButton:hover {
                background-color: #713548;
                border-color: #B4566C;
                color: #FFFFFF;
            }
            QPushButton#IncomingToolbarDeleteButton:pressed {
                background-color: #45222D;
            }
            QPushButton#IncomingToolbarDeleteButton:disabled {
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

        # STATUS

        status_row = QHBoxLayout()
        status_row.setSpacing(7)

        self.status_dot = QLabel("●")
        self.status_dot.setFixedWidth(12)
        self.status_dot.setStyleSheet(
            "color: #91A5BD; background: transparent; border: none;"
        )

        self.status_label = QLabel("Waiting for Gmail...")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet(
            "color: #91A5BD; font-size: 11px; "
            "background: transparent; border: none;"
        )

        status_row.addWidget(self.status_dot)
        status_row.addWidget(self.status_label, 1)
        root.addLayout(status_row)

        # SPLITTER

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(7)
        splitter.setStyleSheet("""
            QSplitter::handle { background-color: #0B1422; }
            QSplitter::handle:hover { background-color: #28435E; }
        """)

        # -----------------------------------------------------
        # LEFT PANEL: MESSAGE LIST
        # -----------------------------------------------------

        list_panel = self._panel()
        list_layout = QVBoxLayout(list_panel)
        list_layout.setContentsMargins(12, 12, 12, 12)
        list_layout.setSpacing(10)

        list_header = QHBoxLayout()

        list_title = QLabel("YOUR INCOMING EMAILS")
        list_title.setStyleSheet("""
            QLabel {
                color: #EAF2FC;
                font-size: 12px;
                font-weight: 850;
                letter-spacing: 0.5px;
                background: transparent;
                border: none;
            }
        """)

        self.visible_count_label = QLabel("0 TOTAL")
        self.visible_count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.visible_count_label.setStyleSheet("""
            QLabel {
                color: #70D1FF;
                background-color: #123354;
                border: none;
                border-radius: 7px;
                padding: 4px 8px;
                font-size: 9px;
                font-weight: 800;
            }
        """)

        list_header.addWidget(list_title)
        list_header.addStretch(1)
        list_header.addWidget(self.visible_count_label)
        list_layout.addLayout(list_header)

        # SELECTION CONTROLS

        selection_row = QHBoxLayout()
        selection_row.setSpacing(8)

        self.select_all_checkbox = self._make_checkbox("Select All")
        self.select_all_checkbox.setTristate(False)
        self.select_all_checkbox.toggled.connect(
            self._on_select_all_toggled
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

        selection_row.addWidget(self.select_all_checkbox)
        selection_row.addWidget(self.selection_count_label)
        selection_row.addStretch(1)

        list_layout.addLayout(selection_row)

        self.messages_list = QListWidget()
        self.messages_list.setObjectName("IncomingCardsList")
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
        self.messages_list.setMouseTracking(True)
        self.messages_list.viewport().setMouseTracking(True)
        self.messages_list.setStyleSheet("""
            QListWidget#IncomingCardsList {
                background-color: #111F32;
                border: none;
                outline: none;
                padding: 0;
            }
            QListWidget#IncomingCardsList::viewport {
                background-color: #111F32;
                border: none;
            }
            QListWidget#IncomingCardsList::item {
                background-color: #111F32;
                border: none;
                padding: 0;
            }
            QListWidget#IncomingCardsList::item:hover,
            QListWidget#IncomingCardsList::item:selected {
                background-color: #111F32;
                border: none;
            }
        """)
        self.messages_list.currentItemChanged.connect(
            self._on_message_selected
        )

        list_layout.addWidget(self.messages_list, 1)

        self.empty_label = QLabel(
            "No incoming emails to display.\n\n"
            "Refresh to retrieve university-related messages from Gmail."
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
        preview_layout.setSpacing(10)

        preview_header = QHBoxLayout()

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

        self.preview_badge = QLabel("INCOMING EMAIL")
        self.preview_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_badge.setStyleSheet("""
            QLabel {
                color: #65C7D9;
                background-color: #12343D;
                border: none;
                border-radius: 8px;
                padding: 4px 9px;
                font-size: 10px;
                font-weight: 800;
            }
        """)

        preview_header.addWidget(preview_title)
        preview_header.addStretch(1)
        preview_header.addWidget(self.preview_badge)
        preview_layout.addLayout(preview_header)

        preview_layout.addWidget(self._field_label("FROM"))
        self.sender_label = self._value_label(
            "Select an email to view its sender."
        )
        preview_layout.addWidget(self.sender_label)

        preview_layout.addWidget(self._field_label("TO"))
        self.recipient_label = self._value_label("—")
        preview_layout.addWidget(self.recipient_label)

        preview_layout.addWidget(self._field_label("SUBJECT"))
        self.subject_label = self._value_label(
            "Select an incoming email to view its subject.",
            strong=True,
        )
        preview_layout.addWidget(self.subject_label)

        details_row = QHBoxLayout()

        details_column = QVBoxLayout()
        details_column.setSpacing(5)
        details_column.addWidget(self._field_label("RECEIVED"))

        self.date_label = self._value_label("—")
        details_column.addWidget(self.date_label)

        university_column = QVBoxLayout()
        university_column.setSpacing(5)
        university_column.addWidget(self._field_label("UNIVERSITY"))

        self.university_label = self._value_label("—")
        university_column.addWidget(self.university_label)

        details_row.addLayout(details_column, 1)
        details_row.addLayout(university_column, 1)
        preview_layout.addLayout(details_row)

        self.cc_label = self._value_label("")
        self.bcc_label = self._value_label("")

        preview_layout.addWidget(self._field_label("CC"))
        preview_layout.addWidget(self.cc_label)

        preview_layout.addWidget(self._field_label("BCC"))
        preview_layout.addWidget(self.bcc_label)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFixedHeight(1)
        separator.setStyleSheet(
            "background-color: #263B53; border: none;"
        )
        preview_layout.addWidget(separator)

        preview_layout.addWidget(self._field_label("MESSAGE BODY"))

        self.body_preview = QTextEdit()
        self.body_preview.setObjectName("IncomingMessageBody")
        self.body_preview.setReadOnly(True)
        self.body_preview.setPlaceholderText(
            "Select an incoming email to preview its contents."
        )
        self.body_preview.setStyleSheet("""
            QTextEdit#IncomingMessageBody {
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

        # PREVIEW ACTIONS

        action_row = QHBoxLayout()
        action_row.setSpacing(7)

        self.copy_body_button = self._make_button("Copy Body")
        self.copy_body_button.clicked.connect(self.copy_body)

        self.copy_details_button = self._make_button("Copy Details")
        self.copy_details_button.clicked.connect(self.copy_details)

        self.open_gmail_button = self._make_button("Open Gmail")
        self.open_gmail_button.clicked.connect(
            self.open_gmail_conversation
        )

        self.reply_button = self._make_button("Reply", "primary")
        self.reply_button.clicked.connect(self._request_reply)

        self.delete_email_button = self._make_button(
            "Delete Email",
            "danger",
        )
        self.delete_email_button.clicked.connect(
            self.delete_current_message
        )

        for button in (
            self.copy_body_button,
            self.copy_details_button,
            self.open_gmail_button,
            self.reply_button,
            self.delete_email_button,
        ):
            button.setEnabled(False)
            action_row.addWidget(button, 1)

        preview_layout.addLayout(action_row)

        splitter.addWidget(preview_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([1, 1])

        root.addWidget(splitter, 1)
        page_layout.addWidget(container)

    @staticmethod
    def _value_label(text, strong=False):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        label.setStyleSheet(f"""
            QLabel {{
                color: {"#F1F6FF" if strong else "#D5E0EE"};
                font-size: {"13px" if strong else "11px"};
                font-weight: {"700" if strong else "400"};
                background: transparent;
                border: none;
            }}
        """)
        return label

    # ---------------------------------------------------------
    # STATUS AND WORKERS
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
        self.status_label.setStyleSheet(
            f"color: {color}; font-size: 11px; "
            "background: transparent; border: none;"
        )
        self.status_dot.setStyleSheet(
            f"color: {color}; background: transparent; border: none;"
        )

    def _set_busy(self, busy: bool):
        self.refresh_button.setEnabled(not busy)
        self.search_input.setEnabled(not busy)
        self.messages_list.setEnabled(not busy)

        self.select_all_checkbox.setEnabled(not busy)

        self._update_delete_controls()

        selected = self.current_message is not None

        self.copy_body_button.setEnabled(not busy and selected)
        self.copy_details_button.setEnabled(not busy and selected)

        self.open_gmail_button.setEnabled(
            not busy
            and selected
            and bool(self.current_message.get("gmail_thread_id"))
        )

        self.reply_button.setEnabled(
            not busy and selected and self._can_reply(self.current_message)
        )

        self.delete_email_button.setEnabled(not busy and selected)

    def _run_worker(self, operation, arguments=None):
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

    def refresh(self):
        if self.workers:
            return

        self._run_worker(
            "sync_university_messages",
            {"max_results_per_query": 500},
        )

    def _on_operation_succeeded(self, operation, result):
        if operation == "sync_university_messages":
            self._handle_sync_success()
            return

        if operation == "trash_message":
            self._handle_single_delete_success(result)
            return

        if operation == "trash_messages":
            self._handle_bulk_delete_success(result)
            return

    def _handle_sync_success(self):
        try:
            self.messages = self.store.get_messages("incoming")

            valid_ids = {
                self._message_id(message)
                for message in self.messages
            }
            self.selected_message_ids.intersection_update(valid_ids)

            self._populate_list()

            self._set_status(
                f"{len(self.messages)} incoming emails loaded from Gmail.",
                "success",
            )

        except Exception as error:
            self._set_status(
                "Gmail sync completed, but incoming emails could not be "
                f"loaded: {type(error).__name__}: {error}",
                "error",
            )

        self._set_busy(bool(self.workers))

    def _on_operation_failed(self, operation, error):
        if operation == "sync_university_messages":
            self._set_status(
                f"Gmail synchronization failed: {error}",
                "error",
            )
        elif operation in ("trash_message", "trash_messages"):
            self._set_status(
                f"Gmail deletion failed: {error}",
                "error",
            )

        self._set_busy(bool(self.workers))

    # ---------------------------------------------------------
    # MESSAGE IDENTIFICATION AND FORMATTING
    # ---------------------------------------------------------

    @staticmethod
    def _message_id(message):
        return str(message.get("gmail_message_id") or "")

    @staticmethod
    def _date_value(message):
        date_header = str(message.get("date_header") or "").strip()

        if date_header:
            try:
                parsed = parsedate_to_datetime(date_header)

                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)

                return parsed.astimezone().strftime(
                    "%d %b %Y, %I:%M %p"
                )

            except (TypeError, ValueError, OverflowError):
                pass

        raw = message.get("internal_date")

        if raw not in (None, ""):
            try:
                number = float(raw)

                if number > 10_000_000_000:
                    number /= 1000

                return datetime.fromtimestamp(number).astimezone().strftime(
                    "%d %b %Y, %I:%M %p"
                )

            except (TypeError, ValueError, OSError, OverflowError):
                pass

        return "Date unavailable"

    @staticmethod
    def _clean(value):
        return str(value or "").strip()

    # ---------------------------------------------------------
    # MESSAGE CARDS
    # ---------------------------------------------------------

    def _create_message_card(self, message):
        message_id = self._message_id(message)

        card = QFrame()
        card.setObjectName("IncomingMessageCard")
        card.setProperty("selected", False)

        outer_layout = QHBoxLayout(card)
        outer_layout.setContentsMargins(10, 8, 10, 8)
        outer_layout.setSpacing(9)

        checkbox = self._make_checkbox()
        checkbox.setChecked(message_id in self.selected_message_ids)
        checkbox.setToolTip("Select this email")
        card.selection_checkbox = checkbox

        checkbox.toggled.connect(
            lambda checked, mid=message_id:
            self._on_message_checkbox_changed(mid, checked)
        )

        outer_layout.addWidget(
            checkbox,
            0,
            Qt.AlignmentFlag.AlignTop,
        )

        content = QFrame()
        content.setStyleSheet("""
            QFrame {
                background: transparent;
                border: none;
            }
        """)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        top = QHBoxLayout()

        sender = QLabel(
            self._clean(message.get("sender")) or "Unknown sender"
        )
        sender.setStyleSheet("""
            color: #EAF2FC;
            font-size: 11px;
            font-weight: 750;
            background: transparent;
            border: none;
        """)
        sender.setWordWrap(False)

        date = QLabel(self._date_value(message))
        date.setStyleSheet("""
            color: #8299B3;
            font-size: 9px;
            background: transparent;
            border: none;
        """)
        date.setAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter
        )

        top.addWidget(sender, 1)
        top.addWidget(date)
        layout.addLayout(top)

        subject = QLabel(
            self._clean(message.get("subject")) or "(No subject)"
        )
        subject.setStyleSheet("""
            color: #D5E0EE;
            font-size: 11px;
            font-weight: 650;
            background: transparent;
            border: none;
        """)
        subject.setWordWrap(False)
        layout.addWidget(subject)

        university = self._clean(message.get("university_names"))
        snippet = self._clean(message.get("snippet"))

        secondary = "  •  ".join(
            value for value in (university, snippet) if value
        )

        summary = QLabel(secondary or "Incoming message")
        summary.setStyleSheet("""
            color: #8299B3;
            font-size: 9px;
            background: transparent;
            border: none;
        """)
        summary.setWordWrap(False)
        layout.addWidget(summary)

        outer_layout.addWidget(content, 1)

        card.setStyleSheet("""
            QFrame#IncomingMessageCard {
                background-color: #14243A;
                border: 1px solid #263B53;
                border-radius: 8px;
            }
            QFrame#IncomingMessageCard[selected="true"] {
                background-color: #1B3854;
                border: 1px solid #3477A5;
            }
        """)

        return card

    def _populate_list(self, *_):
        previous_id = self._message_id(self.current_message or {})
        query = self.search_input.text().strip().casefold()

        self.messages_list.blockSignals(True)
        self.messages_list.clear()

        restored_item = None
        restored_message = None

        for message in self.messages:
            searchable = " ".join(
                self._clean(message.get(key))
                for key in (
                    "sender",
                    "to_recipients",
                    "cc_recipients",
                    "bcc_recipients",
                    "subject",
                    "body",
                    "snippet",
                    "university_names",
                )
            ).casefold()

            if query and query not in searchable:
                continue

            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, message)
            item.setSizeHint(QSize(0, 91))

            self.messages_list.addItem(item)
            self.messages_list.setItemWidget(
                item,
                self._create_message_card(message),
            )

            if previous_id and self._message_id(message) == previous_id:
                restored_item = item
                restored_message = message

        if restored_item is not None:
            self.messages_list.setCurrentItem(restored_item)
            self.current_message = restored_message
        else:
            self.current_message = None

        self.messages_list.blockSignals(False)

        self._update_card_selection()
        self._update_select_all_state()
        self._update_delete_controls()

        displayed = self.messages_list.count()

        self.visible_count_label.setText(
            f"{displayed} DISPLAYED"
            if query
            else f"{len(self.messages)} TOTAL"
        )

        self.empty_label.setVisible(displayed == 0)
        self.messages_list.setVisible(displayed > 0)

        if not self.messages:
            self.empty_label.setText(
                "No incoming emails found.\n\n"
                "Refresh to retrieve university-related messages from Gmail."
            )
        elif displayed == 0:
            self.empty_label.setText(
                "No incoming emails match your search.\n\n"
                "Try another sender, subject, recipient, or university."
            )

        if restored_message is not None:
            self._show_preview(restored_message)
        else:
            self._clear_preview()

        self._set_busy(bool(self.workers))

    def _update_card_selection(self):
        current_row = self.messages_list.currentRow()

        for row in range(self.messages_list.count()):
            item = self.messages_list.item(row)
            card = self.messages_list.itemWidget(item)

            if card is not None:
                card.setProperty("selected", row == current_row)
                card.style().unpolish(card)
                card.style().polish(card)

    def _on_message_selected(self, current, _previous):
        self._update_card_selection()

        if current is None:
            self.current_message = None
            self._clear_preview()
            self._update_delete_controls()
            return

        message = current.data(Qt.ItemDataRole.UserRole)

        if not isinstance(message, dict):
            return

        self.current_message = message
        self._show_preview(message)
        self._update_delete_controls()

    # ---------------------------------------------------------
    # CHECKBOX SELECTION
    # ---------------------------------------------------------

    def _visible_message_ids(self):
        ids = []

        for row in range(self.messages_list.count()):
            item = self.messages_list.item(row)
            message = item.data(Qt.ItemDataRole.UserRole)

            if isinstance(message, dict):
                message_id = self._message_id(message)

                if message_id:
                    ids.append(message_id)

        return ids

    def _on_message_checkbox_changed(self, message_id, checked):
        if not message_id:
            return

        if checked:
            self.selected_message_ids.add(message_id)
        else:
            self.selected_message_ids.discard(message_id)

        self._refresh_checkbox_widgets()
        self._update_delete_controls()

    def _on_select_all_toggled(self, checked):
        visible_ids = self._visible_message_ids()

        if checked:
            self.selected_message_ids.update(visible_ids)
        else:
            self.selected_message_ids.difference_update(visible_ids)

        self._refresh_checkbox_widgets()
        self._update_delete_controls()

    def _refresh_checkbox_widgets(self):
        for row in range(self.messages_list.count()):
            item = self.messages_list.item(row)
            message = item.data(Qt.ItemDataRole.UserRole)
            card = self.messages_list.itemWidget(item)

            if not isinstance(message, dict) or card is None:
                continue

            checkbox = getattr(card, "selection_checkbox", None)

            if checkbox is None:
                continue

            checkbox.blockSignals(True)
            checkbox.setChecked(
                self._message_id(message) in self.selected_message_ids
            )
            checkbox.blockSignals(False)

    def _update_select_all_state(self):
        visible_ids = self._visible_message_ids()

        all_checked = (
            bool(visible_ids)
            and all(
                message_id in self.selected_message_ids
                for message_id in visible_ids
            )
        )

        self.select_all_checkbox.blockSignals(True)
        self.select_all_checkbox.setChecked(all_checked)
        self.select_all_checkbox.blockSignals(False)

    def _update_delete_controls(self):
        self._update_select_all_state()

        self.selection_count_label.setText(
            f"{len(self.selected_message_ids)} selected"
        )

        enabled = not self.workers

        self.select_all_checkbox.setEnabled(
            bool(self._visible_message_ids()) and enabled
        )

        self.toolbar_delete_button.setEnabled(
            enabled
            and (
                bool(self.selected_message_ids)
                or self.current_message is not None
            )
        )

    # ---------------------------------------------------------
    # PREVIEW
    # ---------------------------------------------------------

    def _show_preview(self, message):
        self.sender_label.setText(
            self._clean(message.get("sender")) or "Unknown sender"
        )

        self.recipient_label.setText(
            self._clean(message.get("to_recipients")) or "—"
        )

        self.subject_label.setText(
            self._clean(message.get("subject")) or "(No subject)"
        )

        self.date_label.setText(self._date_value(message))

        self.university_label.setText(
            self._clean(message.get("university_names")) or "Unmatched"
        )

        self.cc_label.setText(
            self._clean(message.get("cc_recipients")) or "—"
        )

        self.bcc_label.setText(
            self._clean(message.get("bcc_recipients")) or "—"
        )

        self.body_preview.setPlainText(
            self._clean(message.get("body"))
            or self._clean(message.get("snippet"))
            or "(This message has no readable plain-text body.)"
        )

        busy = bool(self.workers)

        self.copy_body_button.setEnabled(not busy)
        self.copy_details_button.setEnabled(not busy)

        self.open_gmail_button.setEnabled(
            not busy and bool(message.get("gmail_thread_id"))
        )

        self.reply_button.setEnabled(
            not busy and self._can_reply(message)
        )

        self.delete_email_button.setEnabled(not busy)

    def _clear_preview(self):
        self.sender_label.setText(
            "Select an email to view its sender."
        )
        self.recipient_label.setText("—")
        self.subject_label.setText(
            "Select an incoming email to view its subject."
        )
        self.date_label.setText("—")
        self.university_label.setText("—")
        self.cc_label.setText("—")
        self.bcc_label.setText("—")
        self.body_preview.clear()

        for button in (
            self.copy_body_button,
            self.copy_details_button,
            self.open_gmail_button,
            self.reply_button,
            self.delete_email_button,
        ):
            button.setEnabled(False)

    # ---------------------------------------------------------
    # DELETE CONFIRMATION
    # ---------------------------------------------------------

    def _confirm_trash(self, message_ids, title, description):
        message_ids = list(dict.fromkeys(
            str(message_id)
            for message_id in message_ids
            if message_id
        ))

        if not message_ids:
            self._set_status(
                "No valid emails were selected.",
                "info",
            )
            return False

        count = len(message_ids)

        if count == 1:
            details = (
                "The selected email will be moved to Gmail Trash. "
                "It will not be permanently deleted and can be restored "
                "from Gmail Trash."
            )
        else:
            details = (
                f"{count} emails will be moved to Gmail Trash. "
                "They will not be permanently deleted and can be restored "
                "from Gmail Trash."
            )

        confirmation = AppConfirmationDialog(
            title=title,
            message=description,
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

    def delete_from_toolbar(self):
        if self.workers:
            return

        selected_ids = [
            self._message_id(message)
            for message in self.messages
            if (
                self._message_id(message)
                and self._message_id(message) in self.selected_message_ids
            )
        ]

        if selected_ids:
            self.delete_selected_messages(selected_ids)
        else:
            self.delete_current_message()

    def delete_current_message(self):
        if self.workers or not self.current_message:
            return

        message_id = self._message_id(self.current_message)

        if not message_id:
            self._set_status(
                "This email does not have a valid Gmail message ID.",
                "error",
            )
            return

        subject = (
            self._clean(self.current_message.get("subject"))
            or "(No subject)"
        )

        if not self._confirm_trash(
            [message_id],
            "Move Email to Trash",
            (
                "Are you sure you want to move this email to Gmail Trash?"
                f"\n\n{subject}"
            ),
        ):
            return

        self._run_worker(
            "trash_message",
            {"message_id": message_id},
        )

    def delete_selected_messages(self, message_ids=None):
        if self.workers:
            return

        if message_ids is None:
            message_ids = [
                self._message_id(message)
                for message in self.messages
                if (
                    self._message_id(message)
                    and self._message_id(message) in self.selected_message_ids
                )
            ]

        if not message_ids:
            self._set_status(
                "Select at least one email before deleting.",
                "info",
            )
            return

        if not self._confirm_trash(
            message_ids,
            "Move Selected Emails to Trash",
            (
                "Are you sure you want to move "
                f"{len(message_ids)} selected emails to Gmail Trash?"
            ),
        ):
            return

        self._run_worker(
            "trash_messages",
            {"message_ids": message_ids},
        )

    def delete_all_messages(self):
        if self.workers:
            return

        message_ids = [
            self._message_id(message)
            for message in self.messages
            if self._message_id(message)
        ]

        if not message_ids:
            self._set_status(
                "There are no incoming emails to delete.",
                "info",
            )
            return

        if not self._confirm_trash(
            message_ids,
            "Move All Incoming Emails to Trash",
            (
                "Are you sure you want to move all "
                f"{len(message_ids)} incoming emails to Gmail Trash?"
            ),
        ):
            return

        self._run_worker(
            "trash_messages",
            {"message_ids": message_ids},
        )

    # ---------------------------------------------------------
    # DELETE RESULT HANDLING
    # ---------------------------------------------------------

    def _remove_messages_from_page(self, succeeded_ids):
        succeeded_ids = {
            str(message_id)
            for message_id in succeeded_ids
            if message_id
        }

        if not succeeded_ids:
            return

        self.messages = [
            message
            for message in self.messages
            if self._message_id(message) not in succeeded_ids
        ]

        self.selected_message_ids.difference_update(succeeded_ids)

        current_id = self._message_id(self.current_message or {})

        if current_id in succeeded_ids:
            self.current_message = None

        self._populate_list()

    def _handle_single_delete_success(self, result):
        if not isinstance(result, dict):
            self._set_status(
                "Gmail reported an unexpected deletion response.",
                "error",
            )
            return

        message_id = str(result.get("message_id") or "")

        if not message_id or not result.get("trashed", True):
            self._set_status(
                "Gmail did not confirm that the email was moved to Trash.",
                "error",
            )
            return

        self._remove_messages_from_page([message_id])

        self._set_status(
            "Email successfully moved to Gmail Trash.",
            "success",
        )

    def _handle_bulk_delete_success(self, result):
        if not isinstance(result, dict):
            self._set_status(
                "Gmail returned an unexpected bulk deletion response.",
                "error",
            )
            return

        succeeded = result.get("succeeded", [])
        failed = result.get("failed", [])

        if not isinstance(succeeded, list):
            succeeded = []

        if not isinstance(failed, list):
            failed = []

        self._remove_messages_from_page(succeeded)

        # Failed messages remain in the local list and retain
        # their selection so they can be retried.
        failed_ids = {
            str(item.get("message_id"))
            for item in failed
            if isinstance(item, dict) and item.get("message_id")
        }

        self.selected_message_ids.update(failed_ids)

        if failed:
            error_details = "; ".join(
                f"{item.get('message_id', 'Unknown ID')}: "
                f"{item.get('error', 'Unknown error')}"
                for item in failed
                if isinstance(item, dict)
            )

            self._set_status(
                f"{len(succeeded)} emails moved to Trash; "
                f"{len(failed)} failed. Failed messages remain available. "
                f"{error_details}",
                "error",
            )
        elif succeeded:
            self._set_status(
                f"{len(succeeded)} emails successfully moved to Gmail Trash.",
                "success",
            )
        else:
            self._set_status(
                "No emails were moved to Gmail Trash.",
                "error",
            )

        self._populate_list()
        self._set_busy(bool(self.workers))

    # ---------------------------------------------------------
    # REPLY AND EMAIL ACTIONS
    # ---------------------------------------------------------

    @staticmethod
    def _extract_email_address(value):
        text = str(value or "").strip()

        if "<" in text and ">" in text:
            return text.rsplit("<", 1)[-1].split(">", 1)[0].strip()

        if "@" in text and " " not in text:
            return text

        return ""

    def _can_reply(self, message):
        if not isinstance(message, dict):
            return False

        return bool(
            message.get("gmail_thread_id")
            and self._extract_email_address(message.get("sender"))
        )

    def _request_reply(self):
        message = self.current_message

        if not self._can_reply(message):
            self._set_status(
                "Reply is unavailable because the original Gmail thread "
                "or sender address is missing.",
                "error",
            )
            return

        from gui.reply_composer import (
            ReplyMethodSelectionDialog,
            ReplyComposerDialog,
        )

        method_dialog = ReplyMethodSelectionDialog(self)

        if method_dialog.exec() != QDialog.DialogCode.Accepted:
            return

        composer = ReplyComposerDialog(
            original_message=dict(message),
            database=self.database,
            method=method_dialog.selected_method,
            parent=self,
        )

        composer.draft_created.connect(self._on_reply_draft_created)
        composer.exec()

    def open_gmail_conversation(self):
        message = self.current_message

        if not message:
            return

        thread_id = self._clean(message.get("gmail_thread_id"))

        if not thread_id:
            self._set_status(
                "This email does not have a Gmail thread ID.",
                "error",
            )
            return

        url = QUrl(
            f"https://mail.google.com/mail/u/0/#all/{thread_id}"
        )

        if not QDesktopServices.openUrl(url):
            self._set_status(
                "Could not open the Gmail conversation in your browser.",
                "error",
            )

    def copy_body(self):
        if not self.current_message:
            return

        QApplication.clipboard().setText(
            self._clean(self.current_message.get("body"))
            or self._clean(self.current_message.get("snippet"))
        )

        self._set_status(
            "Email body copied to clipboard.",
            "success",
        )

    def copy_details(self):
        message = self.current_message

        if not message:
            return

        details = (
            f"From: {self._clean(message.get('sender'))}\n"
            f"To: {self._clean(message.get('to_recipients'))}\n"
            f"CC: {self._clean(message.get('cc_recipients'))}\n"
            f"BCC: {self._clean(message.get('bcc_recipients'))}\n"
            f"Received: {self._date_value(message)}\n"
            f"University: {self._clean(message.get('university_names'))}\n"
            f"Subject: {self._clean(message.get('subject'))}\n"
            f"Gmail Message ID: "
            f"{self._clean(message.get('gmail_message_id'))}\n"
            f"Gmail Thread ID: "
            f"{self._clean(message.get('gmail_thread_id'))}\n\n"
            f"{self._clean(message.get('body'))}"
        )

        QApplication.clipboard().setText(details)

        self._set_status(
            "Email details copied to clipboard.",
            "success",
        )

    def _on_reply_draft_created(self, draft):
        draft_id = draft.get("id", "unknown")

        self._set_status(
            f"Reply saved successfully in Gmail Drafts. Draft ID: {draft_id}",
            "success",
        )