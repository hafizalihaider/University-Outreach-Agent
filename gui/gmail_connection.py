
from services.gmail_client import GmailClient, GmailConnectionError

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QPointF
from PySide6.QtGui import (
    QPainter,
    QColor,
    QPolygonF,
    QPainterPath,
)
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


# =========================================================
# GMAIL LOGO
# =========================================================

class GmailLogo(QWidget):
    """Draw a recognizable multicolour Gmail envelope."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(58, 58)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # White rounded background.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawRoundedRect(2, 2, 54, 54, 12, 12)

        # Envelope geometry.
        left = 11
        right = 47
        top = 15
        bottom = 43

        # White envelope body.
        body = QPainterPath()
        body.addRoundedRect(11, 15, 36, 28, 2, 2)

        painter.setBrush(QColor("#FFFFFF"))
        painter.drawPath(body)

        # Green left edge.
        painter.setBrush(QColor("#34A853"))
        painter.drawPolygon(QPolygonF([
            QPointF(left, 19),
            QPointF(16, 19),
            QPointF(16, bottom),
            QPointF(left, bottom),
        ]))

        # Yellow bottom edge.
        painter.setBrush(QColor("#FBBC04"))
        painter.drawPolygon(QPolygonF([
            QPointF(16, 38),
            QPointF(42, 38),
            QPointF(42, bottom),
            QPointF(16, bottom),
        ]))

        # Blue right edge.
        painter.setBrush(QColor("#4285F4"))
        painter.drawPolygon(QPolygonF([
            QPointF(42, 19),
            QPointF(right, 19),
            QPointF(right, bottom),
            QPointF(42, bottom),
        ]))

        # Red Gmail M-shaped flap.
        painter.setBrush(QColor("#EA4335"))
        painter.drawPolygon(QPolygonF([
            QPointF(left, 19),
            QPointF(left + 5, 15),
            QPointF(29, 27),
            QPointF(42, 15),
            QPointF(right, 19),
            QPointF(29, 34),
        ]))

        # White inner envelope folds.
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawPolygon(QPolygonF([
            QPointF(16, 25),
            QPointF(29, 35),
            QPointF(42, 25),
            QPointF(42, 30),
            QPointF(29, 40),
            QPointF(16, 30),
        ]))

        painter.end()


# =========================================================
# GMAIL WORKER
# =========================================================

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
                self.completed.emit(
                    self.operation,
                    {"email": email},
                )

            elif self.operation == "status":
                result = self.client.get_connection_status()
                self.completed.emit(self.operation, result)

            elif self.operation == "disconnect":
                self.client.disconnect()
                self.completed.emit(self.operation, {})

            else:
                raise ValueError(
                    f"Unknown Gmail operation: {self.operation}"
                )

        except Exception as error:
            self.failed.emit(str(error))


# =========================================================
# GMAIL CONNECTION PAGE
# =========================================================

class GmailConnectionPage(QWidget):
    status_changed = Signal(bool, str)

    def __init__(self, database, parent=None):
        super().__init__(parent)

        self.database = database
        self.client = GmailClient()
        self.worker = None

        self.connected = False
        self.account_email = ""

        self._build_ui()
        QTimer.singleShot(0, self.refresh)

    # -----------------------------------------------------
    # UI
    # -----------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(15)

        # -------------------------------------------------
        # ACCOUNT PANEL
        # -------------------------------------------------

        self.account_card = self._create_card("AccountCard")

        account_layout = QVBoxLayout(self.account_card)
        account_layout.setContentsMargins(25, 23, 25, 23)
        account_layout.setSpacing(17)

        top_row = QHBoxLayout()
        top_row.setSpacing(17)

        self.gmail_logo = GmailLogo()

        account_info = QVBoxLayout()
        account_info.setSpacing(6)

        self.account_title = QLabel(
            "Connect your Google account"
        )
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

        top_row.addWidget(
            self.gmail_logo,
            0,
            Qt.AlignmentFlag.AlignVCenter,
        )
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

        # Actions.
        action_row = QHBoxLayout()
        action_row.setSpacing(11)

        self.connect_button = QPushButton("CONNECT GMAIL")
        self.connect_button.setObjectName("PrimaryButton")
        self.connect_button.setMinimumHeight(46)
        self.connect_button.setMinimumWidth(185)
        self.connect_button.clicked.connect(self.connect_gmail)

        self.disconnect_button = QPushButton("DISCONNECT ACCOUNT")
        self.disconnect_button.setMinimumHeight(46)
        self.disconnect_button.clicked.connect(
            self.disconnect_gmail
        )

        self.refresh_button = QPushButton("REFRESH STATUS")
        self.refresh_button.setMinimumHeight(46)
        self.refresh_button.clicked.connect(self.refresh)

        for button in (
            self.connect_button,
            self.disconnect_button,
            self.refresh_button,
        ):
            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )

        action_row.addWidget(self.connect_button)
        action_row.addWidget(self.disconnect_button)
        action_row.addWidget(self.refresh_button)
        action_row.addStretch()

        account_layout.addLayout(action_row)
        root.addWidget(self.account_card)

        # -------------------------------------------------
        # CONNECTION OVERVIEW
        # -------------------------------------------------

        root.addWidget(
            self._section_heading("CONNECTION OVERVIEW")
        )

        status_grid = QGridLayout()
        status_grid.setHorizontalSpacing(14)
        status_grid.setVerticalSpacing(12)

        self.authentication_card, self.authentication_value = (
            self._create_status_card(
                "AUTHENTICATION",
                "Not authenticated",
                "Google OAuth authorization status",
                "#60A5FA",
            )
        )

        self.sync_card, self.sync_value = (
            self._create_status_card(
                "CREDENTIAL STATUS",
                "Unavailable",
                "Availability of stored Google credentials",
                "#63D7A7",
            )
        )

        status_grid.addWidget(
            self.authentication_card, 0, 0
        )
        status_grid.addWidget(
            self.sync_card, 0, 1
        )

        root.addLayout(status_grid)

        # -------------------------------------------------
        # CONNECTION DETAILS
        # -------------------------------------------------

        details_card = self._create_card()

        details_layout = QVBoxLayout(details_card)
        details_layout.setContentsMargins(23, 20, 23, 20)
        details_layout.setSpacing(17)

        details_layout.addWidget(
            self._section_heading("CONNECTION DETAILS")
        )

        details_grid = QGridLayout()
        details_grid.setContentsMargins(0, 0, 0, 0)
        details_grid.setHorizontalSpacing(35)
        details_grid.setVerticalSpacing(20)

        details_grid.setColumnStretch(0, 1)
        details_grid.setColumnStretch(1, 1)

        self.detail_account = self._detail_item(
            details_grid, 0, 0,
            "GOOGLE ACCOUNT", "Not connected"
        )

        self.detail_status = self._detail_item(
            details_grid, 0, 1,
            "CONNECTION STATUS", "Disconnected"
        )

        self.detail_api = self._detail_item(
            details_grid, 1, 0,
            "GMAIL API STATUS", "Not tested"
        )

        self.detail_sync = self._detail_item(
            details_grid, 1, 1,
            "LAST SUCCESSFUL SYNC", "Never"
        )

        details_layout.addLayout(details_grid)
        root.addWidget(details_card)

        # -------------------------------------------------
        # DIAGNOSTICS
        # -------------------------------------------------

        diagnostics_card = self._create_card()

        diagnostics_layout = QVBoxLayout(diagnostics_card)
        diagnostics_layout.setContentsMargins(23, 20, 23, 20)
        diagnostics_layout.setSpacing(13)

        diagnostics_layout.addWidget(
            self._section_heading("CONNECTION DIAGNOSTICS")
        )

        diagnostics_row = QHBoxLayout()
        diagnostics_row.setSpacing(15)

        diagnostic_info = QVBoxLayout()
        diagnostic_info.setSpacing(5)

        diagnostic_title = QLabel(
            "Verify your Gmail connection"
        )
        diagnostic_title.setStyleSheet("""
            color: #EAF2FF;
            font-size: 14px;
            font-weight: 800;
            background: transparent;
        """)

        self.diagnostic_label = QLabel(
            "Check whether your Google account is authorized."
        )
        self.diagnostic_label.setWordWrap(True)
        self.diagnostic_label.setStyleSheet("""
            color: #91A8C3;
            font-size: 11px;
            background: transparent;
        """)

        diagnostic_info.addWidget(diagnostic_title)
        diagnostic_info.addWidget(self.diagnostic_label)

        self.test_button = QPushButton("CHECK CONNECTION")
        self.test_button.setMinimumHeight(42)
        self.test_button.setMinimumWidth(175)
        self.test_button.clicked.connect(self.test_connection)

        diagnostics_row.addLayout(diagnostic_info, 1)
        diagnostics_row.addWidget(self.test_button)

        diagnostics_layout.addLayout(diagnostics_row)
        root.addWidget(diagnostics_card)

        root.addStretch(1)

        self._apply_styles()

    # -----------------------------------------------------
    # REUSABLE COMPONENTS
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
        self, title, value, description, accent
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
        """Create transparent text-only details without nested cards."""

        container = QWidget()
        container.setObjectName("DetailItem")
        container.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )
        container.setStyleSheet(
            "QWidget#DetailItem { background: transparent; border: none; }"
        )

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
        value_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        value_label.setWordWrap(True)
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

    # -----------------------------------------------------
    # STYLES
    # -----------------------------------------------------

    def _apply_styles(self):
        self.setStyleSheet("""
            QFrame#AccountCard {
                background-color: #162B44;
                border: 1px solid #315273;
                border-radius: 14px;
            }

            QFrame#ConnectionCard {
                background-color: #14243A;
                border: 1px solid #29415D;
                border-radius: 12px;
            }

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
    # STATUS BADGE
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

    # -----------------------------------------------------
    # ACTIONS
    # -----------------------------------------------------

    def refresh(self):
        self._start_worker("status")

    def connect_gmail(self):
        self._start_worker("connect")

    def disconnect_gmail(self):
        self._start_worker("disconnect")

    def test_connection(self):
        self._start_worker("status")

    # -----------------------------------------------------
    # WORKER MANAGEMENT
    # -----------------------------------------------------

    def _start_worker(self, operation):
        if self.worker is not None and self.worker.isRunning():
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
        self.connect_button.setEnabled(not busy)
        self.disconnect_button.setEnabled(
            not busy and self.connected
        )
        self.refresh_button.setEnabled(not busy)
        self.test_button.setEnabled(not busy)

        if busy:
            messages = {
                "status": "Checking Google authorization...",
                "connect": "Waiting for Google authorization...",
                "disconnect": "Disconnecting account...",
            }

            self.account_title.setText(
                messages.get(operation, "Working...")
            )

            self.diagnostic_label.setText(
                messages.get(operation, "Working...")
            )

    # -----------------------------------------------------
    # WORKER RESULTS
    # -----------------------------------------------------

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

                self._show_disconnected(
                    result.get("message", "Not connected")
                )

                self.status_changed.emit(False, "")

            self.diagnostic_label.setText(
                result.get(
                    "message",
                    "Connection status checked.",
                )
            )

        elif operation == "disconnect":
            self.database.update_gmail_sync(None)

            self._show_disconnected(
                "Gmail authorization removed."
            )

            self.status_changed.emit(False, "")

    def _on_worker_failed(self, message):
        self.connected = False

        self._set_badge(
            "CONNECTION FAILED",
            "#FF8999",
            "#402735",
        )

        self.account_title.setText("Connection failed")
        self.authentication_value.setText("Failed")
        self.sync_value.setText("Unavailable")

        self.detail_status.setText("Connection failed")
        self.detail_api.setText("Not verified")

        self.diagnostic_label.setText(message)
        self.account_email_label.setText(
            "Google authorization could not be completed."
        )

        self.status_changed.emit(False, "")

    def _on_worker_finished(self):
        self.connect_button.setEnabled(True)
        self.refresh_button.setEnabled(True)
        self.test_button.setEnabled(True)

        self.disconnect_button.setEnabled(self.connected)

        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None

    # -----------------------------------------------------
    # CONNECTED STATE
    # -----------------------------------------------------

    def _show_connected(self, email):
        self.connected = True
        self.account_email = email

        self._set_badge(
            "CONNECTED",
            "#63D7A7",
            "#183D36",
        )

        self.account_title.setText(
            "Google account connected"
        )

        self.account_email_label.setText(email)

        self.authentication_value.setText("Authenticated")
        self.sync_value.setText("Available")

        self.detail_account.setText(email)
        self.detail_status.setText("Connected")
        self.detail_api.setText("Not independently tested")

        self.description.setText(
            "Your Google account is authorized for Gmail draft "
            "management. The application does not automatically "
            "send messages."
        )

        self.diagnostic_label.setText(
            "Google account authorization is active."
        )

        self.disconnect_button.setEnabled(True)

    # -----------------------------------------------------
    # DISCONNECTED STATE
    # -----------------------------------------------------

    def _show_disconnected(self, message):
        self.connected = False
        self.account_email = ""

        self._set_badge(
            "DISCONNECTED",
            "#FFB45B",
            "#403426",
        )

        self.account_title.setText(
            "Connect your Google account"
        )

        self.account_email_label.setText(
            "No Gmail account is currently connected."
        )

        self.authentication_value.setText("Not authenticated")
        self.sync_value.setText("Unavailable")

        self.detail_account.setText("Not connected")
        self.detail_status.setText("Disconnected")
        self.detail_api.setText("Not tested")

        self.description.setText(
            "Connect your Google account to create and manage Gmail "
            "drafts directly from the University Outreach Agent. "
            "Messages will not be sent automatically."
        )

        self.diagnostic_label.setText(
            message or "Connect a Google account."
        )

        self.disconnect_button.setEnabled(False)
