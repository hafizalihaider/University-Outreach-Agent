
"""Incoming Emails page for the University Outreach Agent."""

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QTextEdit, QSplitter, QMessageBox,
    QFrame,
)

from services.university_message_store import UniversityMessageStore


class IncomingEmailsPage(QWidget):
    """Displays incoming university emails and requests threaded replies."""

    reply_requested = Signal(object)

    def __init__(self, database, parent=None):
        super().__init__(parent)

        self.database = database
        self.store = UniversityMessageStore(database)
        self.messages = []
        self.current_message = None

        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        toolbar = QHBoxLayout()

        heading_layout = QVBoxLayout()
        heading_layout.setSpacing(4)

        title = QLabel("Incoming Emails")
        title.setStyleSheet(
            "color:#EAF3FC;font-size:20px;font-weight:700;"
        )

        subtitle = QLabel(
            "Read incoming messages and replies from universities."
        )
        subtitle.setStyleSheet(
            "color:#91A6BD;font-size:12px;"
        )

        heading_layout.addWidget(title)
        heading_layout.addWidget(subtitle)

        toolbar.addLayout(heading_layout)
        toolbar.addStretch()

        refresh_button = QPushButton("Refresh")
        refresh_button.setMinimumHeight(36)
        refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh_button.setStyleSheet(self._button_style())
        refresh_button.clicked.connect(self.refresh)

        toolbar.addWidget(refresh_button)
        root.addLayout(toolbar)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search university, sender, subject, or message..."
        )
        self.search_input.setMinimumHeight(39)
        self.search_input.setStyleSheet(self._input_style())
        self.search_input.textChanged.connect(self._populate_table)

        root.addWidget(self.search_input)

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([
            "Received Date", "University", "Sender", "Subject"
        ])

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(44)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.Stretch
        )

        self.table.setStyleSheet("""
            QTableWidget {
                background:#101C2A;
                color:#DCE8F5;
                border:1px solid #293B50;
                border-radius:7px;
                selection-background-color:#214B6D;
                selection-color:white;
                font-size:12px;
            }
            QTableWidget::item {
                padding:8px;
                border:none;
            }
            QHeaderView::section {
                background:#192B3E;
                color:#9EB5CE;
                padding:11px 8px;
                border:none;
                border-bottom:1px solid #344B63;
                font-size:11px;
                font-weight:700;
            }
        """)

        self.table.itemSelectionChanged.connect(
            self._on_selection_changed
        )

        splitter.addWidget(self.table)
        splitter.addWidget(self._build_detail_panel())
        splitter.setSizes([320, 300])

        root.addWidget(splitter, 1)

    def _build_detail_panel(self):
        panel = QFrame()
        panel.setObjectName("IncomingEmailDetails")
        panel.setStyleSheet("""
            QFrame#IncomingEmailDetails {
                background:#142234;
                border:1px solid #293B50;
                border-radius:8px;
            }
        """)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 13, 15, 13)
        layout.setSpacing(8)

        heading = QLabel("MESSAGE DETAILS")
        heading.setStyleSheet(
            "color:#70D1FF;font-size:11px;font-weight:700;"
        )
        layout.addWidget(heading)

        self.detail_labels = {}

        for key, caption in (
            ("sender", "From"),
            ("recipient", "To"),
            ("cc", "CC"),
            ("date", "Received"),
            ("university", "University"),
            ("subject", "Subject"),
        ):
            row = QHBoxLayout()

            label = QLabel(f"{caption}:")
            label.setFixedWidth(85)
            label.setStyleSheet(
                "color:#91A6BD;font-size:11px;font-weight:600;"
            )

            value = QLabel("—")
            value.setWordWrap(True)
            value.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            value.setStyleSheet(
                "color:#DCE8F5;font-size:11px;"
            )

            row.addWidget(label)
            row.addWidget(value, 1)
            layout.addLayout(row)

            self.detail_labels[key] = value

        body_heading = QLabel("MESSAGE BODY")
        body_heading.setStyleSheet(
            "color:#91A6BD;font-size:11px;font-weight:700;"
        )
        layout.addWidget(body_heading)

        self.body_view = QTextEdit()
        self.body_view.setReadOnly(True)
        self.body_view.setPlaceholderText(
            "Select an incoming email to read its complete content."
        )
        self.body_view.setMinimumHeight(110)
        self.body_view.setStyleSheet("""
            QTextEdit {
                background:#0D1723;
                color:#DCE8F5;
                border:1px solid #293B50;
                border-radius:6px;
                padding:9px;
                font-size:12px;
            }
        """)
        layout.addWidget(self.body_view, 1)

        actions = QHBoxLayout()

        self.open_gmail_button = QPushButton(
            "Open Gmail Conversation"
        )
        self.open_gmail_button.setMinimumHeight(36)
        self.open_gmail_button.setStyleSheet(self._button_style())
        self.open_gmail_button.setEnabled(False)
        self.open_gmail_button.clicked.connect(
            self.open_gmail_conversation
        )

        self.reply_button = QPushButton("Reply")
        self.reply_button.setMinimumHeight(36)
        self.reply_button.setStyleSheet(self._primary_button_style())
        self.reply_button.setEnabled(False)
        self.reply_button.clicked.connect(self._request_reply)

        actions.addWidget(self.open_gmail_button)
        actions.addStretch()
        actions.addWidget(self.reply_button)

        layout.addLayout(actions)
        return panel

    @staticmethod
    def _input_style():
        return """
            QLineEdit {
                background:#0D1926;
                color:#DCE8F5;
                border:1px solid #344B63;
                border-radius:6px;
                padding:8px 11px;
                font-size:12px;
            }
            QLineEdit:focus {
                border:1px solid #4C9BC8;
            }
        """

    @staticmethod
    def _button_style():
        return """
            QPushButton {
                background:#173653;
                color:#70D1FF;
                border:1px solid #285B80;
                border-radius:6px;
                padding:8px 13px;
                font-size:11px;
                font-weight:700;
            }
            QPushButton:hover {
                background:#214B6D;
                border-color:#4385B0;
            }
            QPushButton:disabled {
                color:#607187;
                background:#192536;
                border-color:#293B50;
            }
        """

    @staticmethod
    def _primary_button_style():
        return """
            QPushButton {
                background:#15533F;
                color:#8BE0B8;
                border:1px solid #287A5C;
                border-radius:6px;
                padding:8px 17px;
                font-size:11px;
                font-weight:700;
            }
            QPushButton:hover {
                background:#1C694E;
                border-color:#3A9B75;
            }
            QPushButton:disabled {
                color:#607187;
                background:#192536;
                border-color:#293B50;
            }
        """

    def refresh(self):
        selected_id = (
            self.current_message.get("gmail_message_id")
            if self.current_message else None
        )

        try:
            self.messages = self.store.get_messages("incoming")
            self._populate_table()

            if selected_id:
                self._restore_selection(selected_id)

        except Exception as error:
            QMessageBox.critical(
                self,
                "Incoming Emails Error",
                f"Could not load incoming emails:\n\n{error}",
            )

    def _populate_table(self):
        search = self.search_input.text().strip().lower()

        self.table.setRowCount(0)
        self.current_message = None
        self._clear_details()

        for message in self.messages:
            searchable = " ".join(str(value or "") for value in (
                message.get("sender"),
                message.get("to_recipients"),
                message.get("cc_recipients"),
                message.get("bcc_recipients"),
                message.get("subject"),
                message.get("body"),
                message.get("snippet"),
                message.get("university_names"),
            )).lower()

            if search and search not in searchable:
                continue

            row = self.table.rowCount()
            self.table.insertRow(row)

            values = (
                self._format_date(message),
                message.get("university_names") or "Unmatched",
                message.get("sender") or "—",
                message.get("subject") or "(No subject)",
            )

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(
                    Qt.ItemDataRole.UserRole,
                    message.get("gmail_message_id"),
                )
                self.table.setItem(row, column, item)

    @staticmethod
    def _format_date(message):
        date_header = message.get("date_header")

        if date_header:
            try:
                parsed = parsedate_to_datetime(str(date_header))
                return parsed.astimezone().strftime(
                    "%d %b %Y, %I:%M %p"
                )
            except (TypeError, ValueError, OverflowError):
                pass

        internal_date = message.get("internal_date")

        if internal_date:
            try:
                timestamp = float(internal_date) / 1000
                return datetime.fromtimestamp(
                    timestamp, tz=timezone.utc
                ).astimezone().strftime("%d %b %Y, %I:%M %p")
            except (TypeError, ValueError, OverflowError, OSError):
                return str(internal_date)

        return "—"

    @staticmethod
    def _extract_email(value):
        value = str(value or "").strip()

        if "<" in value and ">" in value:
            value = value.split("<", 1)[1].split(">", 1)[0]

        value = value.strip()

        if "@" not in value or " " in value:
            return ""

        return value

    def _on_selection_changed(self):
        selected = self.table.selectionModel().selectedRows()

        if not selected:
            self._clear_details()
            return

        item = self.table.item(selected[0].row(), 0)
        if item is None:
            return

        message_id = item.data(Qt.ItemDataRole.UserRole)

        try:
            message = self.store.get_message(message_id)
        except Exception as error:
            QMessageBox.warning(
                self, "Email Error", str(error)
            )
            return

        if message is None:
            self._clear_details()
            return

        self.current_message = message

        self.detail_labels["sender"].setText(
            message.get("sender") or "—"
        )
        self.detail_labels["recipient"].setText(
            message.get("to_recipients") or "—"
        )
        self.detail_labels["cc"].setText(
            message.get("cc_recipients") or "—"
        )
        self.detail_labels["date"].setText(
            self._format_date(message)
        )
        self.detail_labels["university"].setText(
            message.get("university_names") or "Unmatched"
        )
        self.detail_labels["subject"].setText(
            message.get("subject") or "(No subject)"
        )

        self.body_view.setPlainText(
            message.get("body")
            or message.get("snippet")
            or "No message body was stored."
        )

        thread_id = message.get("gmail_thread_id")
        sender = self._extract_email(message.get("sender"))

        self.open_gmail_button.setEnabled(bool(thread_id))
        self.reply_button.setEnabled(bool(thread_id and sender))

    def _clear_details(self):
        for label in getattr(self, "detail_labels", {}).values():
            label.setText("—")

        if hasattr(self, "body_view"):
            self.body_view.clear()

        if hasattr(self, "open_gmail_button"):
            self.open_gmail_button.setEnabled(False)

        if hasattr(self, "reply_button"):
            self.reply_button.setEnabled(False)

    def _restore_selection(self, message_id):
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if (
                item is not None
                and item.data(Qt.ItemDataRole.UserRole) == message_id
            ):
                self.table.selectRow(row)
                self.table.scrollToItem(item)
                break

    def open_gmail_conversation(self):
        if not self.current_message:
            return

        thread_id = self.current_message.get("gmail_thread_id")
        if not thread_id:
            return

        url = QUrl(
            f"https://mail.google.com/mail/u/0/#all/{thread_id}"
        )

        if not QDesktopServices.openUrl(url):
            QMessageBox.warning(
                self,
                "Gmail",
                "Could not open the Gmail conversation.",
            )

    def _request_reply(self):
        if not self.current_message:
            return

        sender = self._extract_email(
            self.current_message.get("sender")
        )

        if not sender or not self.current_message.get(
            "gmail_thread_id"
        ):
            QMessageBox.warning(
                self,
                "Reply Unavailable",
                "The sender address or Gmail thread ID is missing.",
            )
            return

        self.reply_requested.emit(dict(self.current_message))
