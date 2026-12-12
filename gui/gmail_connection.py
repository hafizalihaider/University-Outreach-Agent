
import traceback
from datetime import datetime

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QByteArray
from PySide6.QtGui import QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFrame,
    QLabel,
    QPushButton,
    QSizePolicy,
)

from services.gmail_client import GmailClient


class GmailLogo(QWidget):
    """Vector Gmail envelope artwork."""

    SVG = b"""
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
      <rect width="256" height="256" rx="60" fill="#f4f2ed"/>
      <path fill="#4285f4" d="M41.636 203.039h31.818v-77.273L28 91.676v97.727c0 7.545 6.114 13.636 13.636 13.636"/>
      <path fill="#34a853" d="M182.545 203.039h31.819c7.545 0 13.636-6.114 13.636-13.636V91.675l-45.455 34.091"/>
      <path fill="#fbbc04" d="M182.545 66.675v59.091L228 91.676V73.492c0-16.863-19.25-26.477-32.727-16.363"/>
      <path fill="#ea4335" d="M73.455 125.766v-59.09L128 107.583l54.545-40.909v59.091L128 166.675"/>
      <path fill="#c5221f" d="M28 73.493v18.182l45.454 34.091v-59.09L60.727 57.13C47.227 47.016 28 56.63 28 73.493"/>
    </svg>
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(58, 58)
        self.renderer = QSvgRenderer(QByteArray(self.SVG))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.renderer.render(painter)
        painter.end()


class GmailConnectionWorker(QThread):
    completed = Signal(str, object)
    failed = Signal(str)

    def __init__(self, client, operation, parent=None):
        super().__init__(parent)
        self.client = client
        self.operation = operation

    def run(self):
        try:
            print(f"\n[GMAIL WORKER] Operation: {self.operation}")

            if self.operation == "connect":
                email = self.client.connect()
                self.completed.emit(
                    self.operation,
                    {"email": email},
                )

            elif self.operation == "status":
                result = self.client.get_connection_status()
                self.completed.emit(
                    self.operation,
                    result,
                )

            elif self.operation == "disconnect":
                self.client.disconnect()
                self.completed.emit(
                    self.operation,
                    {},
                )

            else:
                raise ValueError(
                    f"Unknown Gmail operation: {self.operation}"
                )

        except Exception as error:
            details = (
                f"Operation: {self.operation}\n"
                f"Exception: {type(error).__name__}\n"
                f"Message: {error}\n\n"
                f"{traceback.format_exc()}"
            )

            print("\n========== GMAIL ERROR ==========")
            print(details)
            print("=================================\n")

            self.failed.emit(details)


class GmailConnectionPage(QWidget):
    status_changed = Signal(bool, str)

    def __init__(self, database, parent=None):
        super().__init__(parent)

        self.database = database
        self.client = GmailClient()
        self.worker = None

        self.connected = False
        self.account_email = ""
        self.last_verified_time = None

        self._build_ui()

        QTimer.singleShot(0, self.refresh)

    # -----------------------------------------------------
    # UI
    # -----------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(15)

        self.account_card = self._create_card("AccountCard")
        account_layout = QVBoxLayout(self.account_card)
        account_layout.setContentsMargins(25, 23, 25, 23)
        account_layout.setSpacing(17)

        top_row = QHBoxLayout()
        top_row.setSpacing(17)

        self.gmail_logo = GmailLogo()

        account_info = QVBoxLayout()
        account_info.setSpacing(6)

        self.account_title = QLabel("Connect your Google account")
        self.account_title.setStyleSheet("""
            color: #F2F7FF;
            font-size: 21px;
            font-weight: 800;
            background: transparent;
        """)

        self.account_email_label = QLabel(
            "No Gmail account is currently connected."
        )
        self.account_email_label.setWordWrap(True)
        self.account_email_label.setStyleSheet("""
            color: #A3B6CE;
            font-size: 12px;
            background: transparent;
        """)

        account_info.addWidget(self.account_title)
        account_info.addWidget(self.account_email_label)

        top_row.addWidget(self.gmail_logo)
        top_row.addLayout(account_info, 1)

        self.status_badge = QLabel("DISCONNECTED")
        self.status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_badge.setMinimumWidth(130)
        self.status_badge.setFixedHeight(32)

        top_row.addWidget(
            self.status_badge,
            0,
            Qt.AlignmentFlag.AlignTop,
        )

        account_layout.addLayout(top_row)

        self.description = QLabel(
            "Connect your Google account to create and manage Gmail "
            "drafts directly from the University Outreach Agent. "
            "Messages will not be sent automatically."
        )
        self.description.setWordWrap(True)
        self.description.setStyleSheet("""
            color: #91A8C3;
            font-size: 12px;
            background: transparent;
        """)

        account_layout.addWidget(self.description)
        account_layout.addWidget(self._create_separator())

        action_row = QHBoxLayout()
        action_row.setSpacing(11)

        self.connect_button = QPushButton("CONNECT GMAIL")
        self.connect_button.setObjectName("PrimaryButton")
        self.connect_button.setMinimumHeight(46)
        self.connect_button.clicked.connect(self.connect_gmail)

        self.disconnect_button = QPushButton("DISCONNECT ACCOUNT")
        self.disconnect_button.setMinimumHeight(46)
        self.disconnect_button.clicked.connect(self.disconnect_gmail)

        self.refresh_button = QPushButton("REFRESH CONNECTION")
        self.refresh_button.setMinimumHeight(46)
        self.refresh_button.clicked.connect(self.refresh)

        self.cancel_button = QPushButton("CANCEL AUTHORIZATION")
        self.cancel_button.setMinimumHeight(46)
        self.cancel_button.setVisible(False)
        self.cancel_button.clicked.connect(
            self.cancel_gmail_authorization
        )

        for button in (
            self.connect_button,
            self.disconnect_button,
            self.refresh_button,
            self.cancel_button,
        ):
            button.setCursor(Qt.CursorShape.PointingHandCursor)

        action_row.addWidget(self.connect_button)
        action_row.addWidget(self.disconnect_button)
        action_row.addWidget(self.refresh_button)
        action_row.addWidget(self.cancel_button)
        action_row.addStretch()

        account_layout.addLayout(action_row)
        root.addWidget(self.account_card)

        root.addWidget(
            self._section_heading("CONNECTION OVERVIEW")
        )

        status_grid = QGridLayout()
        status_grid.setHorizontalSpacing(14)
        status_grid.setVerticalSpacing(12)

        self.authentication_card, self.authentication_value = (
            self._create_status_card(
                "GOOGLE AUTHENTICATION",
                "Not authenticated",
                "OAuth authorization state",
                "#60A5FA",
            )
        )

        self.api_card, self.api_value = (
            self._create_status_card(
                "GMAIL API ACCESS",
                "Not verified",
                "Actual Gmail API request result",
                "#63D7A7",
            )
        )

        status_grid.addWidget(self.authentication_card, 0, 0)
        status_grid.addWidget(self.api_card, 0, 1)
        root.addLayout(status_grid)

        details_card = self._create_card()

        details_layout = QVBoxLayout(details_card)
        details_layout.setContentsMargins(23, 20, 23, 20)
        details_layout.setSpacing(17)

        details_layout.addWidget(
            self._section_heading("CONNECTION DETAILS")
        )

        details_grid = QGridLayout()
        details_grid.setHorizontalSpacing(35)
        details_grid.setVerticalSpacing(20)
        details_grid.setColumnStretch(0, 1)
        details_grid.setColumnStretch(1, 1)

        self.detail_account = self._detail_item(
            details_grid, 0, 0, "GOOGLE ACCOUNT", "Not connected"
        )
        self.detail_status = self._detail_item(
            details_grid, 0, 1, "CONNECTION STATUS", "Disconnected"
        )
        self.detail_api = self._detail_item(
            details_grid, 1, 0, "GMAIL API VERIFICATION", "Not verified"
        )
        self.detail_verified = self._detail_item(
            details_grid, 1, 1, "LAST VERIFIED CHECK", "Never"
        )

        details_layout.addLayout(details_grid)
        root.addWidget(details_card)

        diagnostics_card = self._create_card()

        diagnostics_layout = QVBoxLayout(diagnostics_card)
        diagnostics_layout.setContentsMargins(23, 20, 23, 20)
        diagnostics_layout.setSpacing(13)

        diagnostics_layout.addWidget(
            self._section_heading("CONNECTION DIAGNOSTICS")
        )

        diagnostic_title = QLabel("Latest connection check")
        diagnostic_title.setStyleSheet("""
            color: #EAF2FF;
            font-size: 14px;
            font-weight: 800;
            background: transparent;
        """)

        self.diagnostic_label = QLabel(
            "Connection status has not yet been checked."
        )
        self.diagnostic_label.setWordWrap(True)
        self.diagnostic_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.diagnostic_label.setStyleSheet("""
            color: #91A8C3;
            font-size: 11px;
            background: transparent;
        """)

        diagnostics_layout.addWidget(diagnostic_title)
        diagnostics_layout.addWidget(self.diagnostic_label)

        root.addWidget(diagnostics_card)
        root.addStretch(1)

        self._apply_styles()
        self._set_badge(
            "DISCONNECTED",
            "#FFB45B",
            "#403426",
        )

    # -----------------------------------------------------
    # COMPONENTS
    # -----------------------------------------------------

    def _create_card(self, object_name="ConnectionCard"):
        card = QFrame()
        card.setObjectName(object_name)
        card.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        return card

    def _create_separator(self):
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet(
            "background-color: #29415D; border: none;"
        )
        return line

    def _section_heading(self, text):
        label = QLabel(text)
        label.setStyleSheet("""
            color: #70D1FF;
            font-size: 10px;
            font-weight: 900;
            letter-spacing: 1.2px;
            background: transparent;
        """)
        return label

    def _create_status_card(
        self,
        title,
        value,
        description,
        accent,
    ):
        card = self._create_card("StatusCard")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(21, 18, 21, 18)
        layout.setSpacing(9)

        accent_line = QFrame()
        accent_line.setFixedSize(34, 3)
        accent_line.setStyleSheet(
            f"background-color: {accent}; border: none;"
        )

        heading = QLabel(title)
        heading.setStyleSheet("""
            color: #8FA8C4;
            font-size: 10px;
            font-weight: 900;
            letter-spacing: 0.8px;
            background: transparent;
        """)

        value_label = QLabel(value)
        value_label.setStyleSheet("""
            color: #EAF2FF;
            font-size: 18px;
            font-weight: 800;
            background: transparent;
        """)

        description_label = QLabel(description)
        description_label.setWordWrap(True)
        description_label.setStyleSheet("""
            color: #8198B4;
            font-size: 10px;
            background: transparent;
        """)

        layout.addWidget(accent_line)
        layout.addWidget(heading)
        layout.addWidget(value_label)
        layout.addWidget(description_label)

        return card, value_label

    def _detail_item(self, grid, row, column, title, value):
        container = QWidget()
        container.setObjectName("DetailItem")

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        heading = QLabel(title)
        heading.setStyleSheet("""
            color: #8199B6;
            font-size: 9px;
            font-weight: 900;
            letter-spacing: 0.7px;
            background: transparent;
            border: none;
        """)

        value_label = QLabel(value)
        value_label.setWordWrap(True)
        value_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        value_label.setStyleSheet("""
            color: #EAF2FF;
            font-size: 12px;
            font-weight: 700;
            background: transparent;
            border: none;
        """)

        layout.addWidget(heading)
        layout.addWidget(value_label)

        grid.addWidget(container, row, column)
        return value_label

    def _apply_styles(self):
        self.setStyleSheet("""
            QFrame#AccountCard {
                background-color: #162B44;
                border: 1px solid #315273;
                border-radius: 14px;
            }

            QFrame#ConnectionCard,
            QFrame#StatusCard {
                background-color: #14243A;
                border: 1px solid #29415D;
                border-radius: 12px;
            }

            QWidget#DetailItem {
                background: transparent;
                border: none;
            }

            QPushButton {
                background-color: #1A2D45;
                border: 1px solid #304B69;
                border-radius: 8px;
                padding: 10px 15px;
                color: #EAF2FF;
                font-size: 10px;
                font-weight: 800;
            }

            QPushButton:hover {
                background-color: #25415F;
                border-color: #4385B5;
            }

            QPushButton:disabled {
                color: #61758D;
                background-color: #152235;
                border-color: #26384D;
            }

            QPushButton#PrimaryButton {
                background-color: #147FC0;
                border: 1px solid #2498D7;
                color: #FFFFFF;
            }

            QPushButton#PrimaryButton:hover {
                background-color: #2299DE;
            }
        """)

    # -----------------------------------------------------
    # DISPLAY HELPERS
    # -----------------------------------------------------

    def _set_badge(self, text, color, background):
        self.status_badge.setText(text)
        self.status_badge.setStyleSheet(f"""
            QLabel {{
                color: {color};
                background-color: {background};
                border: 1px solid {color};
                border-radius: 8px;
                padding: 6px 10px;
                font-size: 9px;
                font-weight: 900;
            }}
        """)

    def _set_verified_time(self):
        self.last_verified_time = datetime.now().astimezone()

        self.detail_verified.setText(
            self.last_verified_time.strftime(
                "%d %b %Y, %I:%M:%S %p"
            )
        )

    # -----------------------------------------------------
    # ACTIONS
    # -----------------------------------------------------

    def refresh(self):
        self._start_worker("status")

    def connect_gmail(self):
        self._start_worker("connect")

    def disconnect_gmail(self):
        self._start_worker("disconnect")

    def cancel_gmail_authorization(self):
        if self.worker is None or not self.worker.isRunning():
            return

        if self.worker.operation != "connect":
            return

        self.cancel_button.setEnabled(False)

        self.account_title.setText("Cancelling authorization...")
        self.diagnostic_label.setText(
            "Cancellation requested. Waiting for the OAuth worker "
            "to close its local callback server."
        )

        self.client.cancel_connect()

    # -----------------------------------------------------
    # WORKER MANAGEMENT
    # -----------------------------------------------------

    def _start_worker(self, operation):
        if self.worker is not None and self.worker.isRunning():
            return

        if operation == "connect" and self.connected:
            self.diagnostic_label.setText(
                "This Google account is already connected. "
                "Use Refresh Connection to verify it."
            )
            return

        self._set_busy(True, operation)

        self.worker = GmailConnectionWorker(
            self.client,
            operation,
            self,
        )

        self.worker.completed.connect(
            self._on_worker_completed
        )

        self.worker.failed.connect(
            self._on_worker_failed
        )

        self.worker.finished.connect(
            self._on_worker_finished
        )

        self.worker.start()

    def _set_busy(self, busy, operation=None):
        self.connect_button.setEnabled(
            not busy and not self.connected
        )

        self.disconnect_button.setEnabled(
            not busy and self.connected
        )

        self.refresh_button.setEnabled(not busy)

        connecting = busy and operation == "connect"

        self.cancel_button.setVisible(connecting)
        self.cancel_button.setEnabled(connecting)

        if busy:
            messages = {
                "status": "Checking Google authorization and Gmail API...",
                "connect": "Waiting for Google authorization...",
                "disconnect": "Removing saved Gmail authorization...",
            }

            message = messages.get(operation, "Working...")
            self.account_title.setText(message)
            self.diagnostic_label.setText(message)

    # -----------------------------------------------------
    # WORKER RESULTS
    # -----------------------------------------------------

    def _on_worker_completed(self, operation, result):
        try:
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

                    message = result.get(
                        "message",
                        "Gmail connection could not be verified.",
                    )

                    self._show_disconnected(message)
                    self.status_changed.emit(False, "")

                self.diagnostic_label.setText(
                    result.get(
                        "message",
                        "Connection status check completed.",
                    )
                )

            elif operation == "disconnect":
                self.database.update_gmail_sync(None)

                self._show_disconnected(
                    "Saved Gmail authorization was removed "
                    "from this application."
                )

                self.status_changed.emit(False, "")

        except Exception as error:
            details = (
                f"GUI/database update failed: "
                f"{type(error).__name__}: {error}"
            )

            print("\n========== GMAIL GUI ERROR ==========")
            traceback.print_exc()
            print("=====================================\n")

            self.diagnostic_label.setText(details)

    def _on_worker_failed(self, message):
        if "Authorization cancelled by user" in message:
            self._show_disconnected(
                "Authorization cancelled. You can try connecting again."
            )
            self.status_changed.emit(False, "")
            return

        self.connected = False
        self.account_email = ""

        self._set_badge(
            "CONNECTION FAILED",
            "#FF8999",
            "#402735",
        )

        self.account_title.setText("Connection failed")
        self.account_email_label.setText(message)

        self.authentication_value.setText("Failed")
        self.api_value.setText("Not verified")

        self.detail_status.setText("Connection failed")
        self.detail_api.setText("Not verified")

        self.diagnostic_label.setText(message)

        self.connect_button.setEnabled(True)
        self.disconnect_button.setEnabled(False)

        self.status_changed.emit(False, "")

    def _on_worker_finished(self):
        self.cancel_button.hide()
        self.cancel_button.setEnabled(True)

        self.refresh_button.setEnabled(True)
        self.connect_button.setEnabled(not self.connected)
        self.disconnect_button.setEnabled(self.connected)

        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None

    # -----------------------------------------------------
    # CONNECTED / DISCONNECTED
    # -----------------------------------------------------

    def _show_connected(self, email):
        self.connected = True
        self.account_email = email

        self._set_badge(
            "CONNECTED",
            "#63D7A7",
            "#183D36",
        )

        self.account_title.setText("Google account connected")
        self.account_email_label.setText(email)

        self.authentication_value.setText("Authenticated")
        self.api_value.setText("Verified")

        self.detail_account.setText(email)
        self.detail_status.setText("Connected")
        self.detail_api.setText("Gmail API request successful")

        self._set_verified_time()

        self.description.setText(
            "Google authorization is active and a real Gmail API "
            "request succeeded. The application creates drafts "
            "without automatically sending messages."
        )

        self.diagnostic_label.setText(
            "Google account identity and Gmail API access "
            "were successfully verified."
        )

        self.connect_button.setEnabled(False)
        self.disconnect_button.setEnabled(True)

    def _show_disconnected(self, message):
        self.connected = False
        self.account_email = ""

        self._set_badge(
            "DISCONNECTED",
            "#FFB45B",
            "#403426",
        )

        self.account_title.setText("Connect your Google account")

        self.account_email_label.setText(
            "No verified Gmail connection is currently available."
        )

        self.authentication_value.setText("Not authenticated")
        self.api_value.setText("Not verified")

        self.detail_account.setText("Not connected")
        self.detail_status.setText("Disconnected")
        self.detail_api.setText("Not verified")

        self.description.setText(
            "Connect your Google account to create and manage Gmail "
            "drafts directly from the University Outreach Agent. "
            "Messages will not be sent automatically."
        )

        self.diagnostic_label.setText(
            message or "Connect a Google account."
        )

        self.connect_button.setEnabled(True)
        self.disconnect_button.setEnabled(False)
