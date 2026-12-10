from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
)

from services.gmail_client import GmailClient, GmailConnectionError


class GmailConnectionWorker(QThread):
    completed = Signal(str, object)
    failed = Signal(str)

    def __init__(self, client, operation, parent=None):
        super().__init__(parent)
        self.client = client
        self.operation = operation

    def run(self):
        try:
            if self.operation == "connect":
                email = self.client.connect()
                self.completed.emit(self.operation, {"email": email})
            elif self.operation == "status":
                status = self.client.get_connection_status()
                self.completed.emit(self.operation, status)
            elif self.operation == "disconnect":
                self.client.disconnect()
                self.completed.emit(self.operation, {})
            else:
                raise ValueError(f"Unknown Gmail operation: {self.operation}")
        except Exception as error:
            self.failed.emit(str(error))


class GmailConnectionPage(QWidget):
    status_changed = Signal(bool, str)

    def __init__(self, database, parent=None):
        super().__init__(parent)
        self.database = database
        self.client = GmailClient()
        self.worker = None
        self._build_ui()
        QTimer.singleShot(0, self.refresh)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 24)
        root.setSpacing(16)

        intro = QLabel("GMAIL ACCOUNT CONNECTION")
        intro.setStyleSheet("""
            color: #F5F8FF;
            font-size: 22px;
            font-weight: 800;
            background: transparent;
        """)
        description = QLabel(
            "Authorize this application to manage Gmail drafts. "
            "The application workflow will not include an email-send action."
        )
        description.setWordWrap(True)
        description.setStyleSheet(
            "color: #9FB1C9; font-size: 12px; background: transparent;"
        )
        root.addWidget(intro)
        root.addWidget(description)

        self.panel = QFrame()
        self.panel.setObjectName("Panel")
        self.panel.setMaximumWidth(760)
        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(24, 23, 24, 23)
        panel_layout.setSpacing(14)

        heading = QLabel("ACCOUNT STATUS")
        heading.setStyleSheet("""
            color: #70D1FF;
            font-size: 11px;
            font-weight: 900;
            letter-spacing: 1px;
            background: transparent;
        """)

        self.status_label = QLabel("Checking Gmail authorization...")
        self.status_label.setStyleSheet("""
            color: #F1F6FF;
            font-size: 18px;
            font-weight: 800;
            background: transparent;
        """)

        self.email_label = QLabel("No Gmail account verified")
        self.email_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.email_label.setStyleSheet(
            "color: #A5B8CF; font-size: 12px; background: transparent;"
        )

        self.detail_label = QLabel(
            "Connect a Google account to enable real Gmail draft creation."
        )
        self.detail_label.setWordWrap(True)
        self.detail_label.setStyleSheet(
            "color: #8299B5; font-size: 11px; background: transparent;"
        )

        buttons = QHBoxLayout()
        buttons.setSpacing(9)

        self.connect_button = QPushButton("CONNECT GMAIL")
        self.connect_button.setObjectName("PrimaryButton")
        self.connect_button.setMinimumHeight(42)
        self.connect_button.clicked.connect(self.connect_gmail)

        self.disconnect_button = QPushButton("DISCONNECT")
        self.disconnect_button.setMinimumHeight(42)
        self.disconnect_button.setEnabled(False)
        self.disconnect_button.clicked.connect(self.disconnect_gmail)

        self.refresh_button = QPushButton("CHECK CONNECTION")
        self.refresh_button.setMinimumHeight(42)
        self.refresh_button.clicked.connect(self.refresh)

        buttons.addWidget(self.connect_button)
        buttons.addWidget(self.disconnect_button)
        buttons.addWidget(self.refresh_button)

        panel_layout.addWidget(heading)
        panel_layout.addWidget(self.status_label)
        panel_layout.addWidget(self.email_label)
        panel_layout.addWidget(self.detail_label)
        panel_layout.addSpacing(5)
        panel_layout.addLayout(buttons)

        root.addWidget(self.panel)
        root.addStretch()

        self.setStyleSheet("""
            QPushButton {
                background-color: #192A40;
                border: 1px solid #29415D;
                border-radius: 8px;
                padding: 9px 14px;
                color: #EAF2FF;
                font-size: 10px;
                font-weight: 800;
            }
            QPushButton:hover { background-color: #243D5B; }
            QPushButton:disabled {
                color: #61758D;
                background-color: #152235;
                border-color: #26384D;
            }
            QPushButton#PrimaryButton {
                background-color: #147FC0;
                border: 1px solid #2498D7;
                color: white;
            }
            QPushButton#PrimaryButton:hover { background-color: #2299DE; }
        """)

    def refresh(self):
        self._start_worker("status")

    def connect_gmail(self):
        self._start_worker("connect")

    def disconnect_gmail(self):
        self._start_worker("disconnect")

    def _start_worker(self, operation):
        if self.worker is not None and self.worker.isRunning():
            return

        self._set_busy(True, operation)
        self.worker = GmailConnectionWorker(
            self.client,
            operation,
            self,
        )
        self.worker.completed.connect(self._on_worker_completed)
        self.worker.failed.connect(self._on_worker_failed)
        self.worker.finished.connect(self._on_worker_finished)
        self.worker.start()

    def _set_busy(self, busy, operation=None):
        self.connect_button.setEnabled(not busy)
        self.disconnect_button.setEnabled(
            not busy and self.status_label.text() == "CONNECTED"
        )
        self.refresh_button.setEnabled(not busy)

        if busy:
            messages = {
                "status": "Verifying Gmail authorization...",
                "connect": "Waiting for Google authorization...",
                "disconnect": "Disconnecting Gmail account...",
            }
            self.status_label.setText(messages.get(operation, "Working..."))

    def _on_worker_completed(self, operation, result):
        if operation == "connect":
            email = result["email"]
            self.database.update_gmail_sync(email)
            self._show_connected(email)
            self.status_changed.emit(True, email)

        elif operation == "status":
            if result.get("connected"):
                email = result.get("email", "")
                self.database.update_gmail_sync(email)
                self._show_connected(email)
                self.status_changed.emit(True, email)
            else:
                self.database.update_gmail_sync(None)
                self._show_disconnected(result.get("message", "Not connected"))
                self.status_changed.emit(False, "")

        elif operation == "disconnect":
            self.database.update_gmail_sync(None)
            self._show_disconnected("Gmail authorization removed.")
            self.status_changed.emit(False, "")

    def _on_worker_failed(self, message):
        self.status_label.setText("CONNECTION ERROR")
        self.status_label.setStyleSheet(
            "color: #FF8999; font-size: 18px; font-weight: 800; background: transparent;"
        )
        self.detail_label.setText(message)
        self.connect_button.setEnabled(True)
        self.disconnect_button.setEnabled(False)
        self.status_changed.emit(False, "")

    def _on_worker_finished(self):
        self.connect_button.setEnabled(True)
        self.refresh_button.setEnabled(True)
        self.disconnect_button.setEnabled(
            self.status_label.text() == "CONNECTED"
        )
        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None

    def _show_connected(self, email):
        self.status_label.setText("CONNECTED")
        self.status_label.setStyleSheet(
            "color: #63D7A7; font-size: 18px; font-weight: 800; background: transparent;"
        )
        self.email_label.setText(email)
        self.detail_label.setText(
            "Gmail draft access is verified. The application will use this "
            "connection for draft management only; it will not expose a send action."
        )
        self.disconnect_button.setEnabled(True)

    def _show_disconnected(self, message):
        self.status_label.setText("NOT CONNECTED")
        self.status_label.setStyleSheet(
            "color: #FFB45B; font-size: 18px; font-weight: 800; background: transparent;"
        )
        self.email_label.setText("No Gmail account verified")
        self.detail_label.setText(message or "Connect a Google account.")
        self.disconnect_button.setEnabled(False)
