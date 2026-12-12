
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
)


class AppDialogBase(QDialog):
    """Frameless, application-owned dialog base."""

    def __init__(self, parent=None, width=460):
        super().__init__(parent)

        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )
        self.setModal(True)
        self.setMinimumWidth(width)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        self.panel = QFrame()
        self.panel.setObjectName("AppDialogPanel")
        self.panel.setStyleSheet("""
            QFrame#AppDialogPanel {
                background-color: #101E30;
                border: 1px solid #34516F;
                border-radius: 16px;
            }
        """)

        outer.addWidget(self.panel)

        self.content = QVBoxLayout(self.panel)
        self.content.setContentsMargins(24, 22, 24, 22)
        self.content.setSpacing(14)

    def add_heading(self, title, message):
        heading = QLabel(title)
        heading.setWordWrap(True)
        heading.setStyleSheet("""
            color: #F1F6FF;
            font-size: 17px;
            font-weight: 900;
            background: transparent;
        """)

        description = QLabel(message)
        description.setWordWrap(True)
        description.setStyleSheet("""
            color: #C5D3E4;
            font-size: 12px;
            background: transparent;
        """)

        self.content.addWidget(heading)
        self.content.addWidget(description)

    def showEvent(self, event):
        super().showEvent(event)
        self.adjustSize()

        parent = self.parentWidget()

        if parent is not None:
            geometry = parent.frameGeometry()
            self.move(
                geometry.center() - self.rect().center()
            )
            return

        screen = self.screen()

        if screen is not None:
            geometry = screen.availableGeometry()
            self.move(
                geometry.center() - self.rect().center()
            )


class AppNotificationDialog(AppDialogBase):
    """Application-owned success, error, warning and info dialog."""

    def __init__(
        self,
        title,
        message,
        notification_type="success",
        parent=None,
    ):
        # Backward compatibility with BulkNotification's old
        # error=True / error=False argument.
        if isinstance(notification_type, bool):
            notification_type = (
                "error" if notification_type else "success"
            )

        super().__init__(parent, 460)

        colors = {
            "success": "#63D7A7",
            "error": "#FF8999",
            "warning": "#F4BD65",
            "info": "#55C8FF",
        }

        color = colors.get(
            str(notification_type).lower(),
            colors["info"],
        )

        self.add_heading(title, message)

        indicator = QFrame()
        indicator.setFixedHeight(4)
        indicator.setStyleSheet(
            f"background-color: {color}; border-radius: 2px;"
        )
        self.content.addWidget(indicator)

        buttons = QHBoxLayout()
        buttons.addStretch()

        close_button = QPushButton("OK")
        close_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        close_button.setStyleSheet("""
            QPushButton {
                background-color: #147FC0;
                border: 1px solid #2498D7;
                border-radius: 7px;
                padding: 9px 22px;
                color: white;
                font-weight: 800;
            }
            QPushButton:hover {
                background-color: #198FD2;
            }
        """)
        close_button.clicked.connect(self.accept)

        buttons.addWidget(close_button)
        self.content.addLayout(buttons)


class AppConfirmationDialog(AppDialogBase):
    """Application-owned confirmation dialog."""

    def __init__(
        self,
        title,
        message,
        confirm_text="Confirm",
        danger=False,
        parent=None,
        *,
        cancel_text="Cancel",
        yes_text=None,
        no_text=None,
        details=None,
    ):
        super().__init__(parent, 470)

        # Compatibility with the old DecisionDialog interface.
        if yes_text is not None:
            confirm_text = yes_text

        if no_text is not None:
            cancel_text = no_text

        self.confirmed = False

        self.add_heading(title, message)

        if details:
            detail_label = QLabel(str(details))
            detail_label.setWordWrap(True)
            detail_label.setStyleSheet("""
                QLabel {
                    background-color: #192A40;
                    border: 1px solid #29415D;
                    border-radius: 8px;
                    padding: 12px;
                    color: #EAF2FF;
                    font-weight: 700;
                }
            """)
            self.content.addWidget(detail_label)

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel_button = QPushButton(cancel_text)
        cancel_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        cancel_button.setStyleSheet("""
            QPushButton {
                background-color: #192A40;
                border: 1px solid #29415D;
                border-radius: 7px;
                padding: 9px 16px;
                color: #EAF2FF;
                font-weight: 800;
            }
            QPushButton:hover {
                background-color: #243B56;
            }
        """)
        cancel_button.clicked.connect(self.reject)

        confirm_button = QPushButton(confirm_text)
        confirm_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        if danger:
            confirm_color = "#B83D55"
            confirm_hover = "#D34A64"
        else:
            confirm_color = "#147FC0"
            confirm_hover = "#198FD2"

        confirm_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {confirm_color};
                border: 1px solid {confirm_color};
                border-radius: 7px;
                padding: 9px 16px;
                color: white;
                font-weight: 800;
            }}
            QPushButton:hover {{
                background-color: {confirm_hover};
            }}
        """)

        confirm_button.clicked.connect(self._confirm)

        buttons.addWidget(cancel_button)
        buttons.addWidget(confirm_button)

        self.content.addLayout(buttons)

    def _confirm(self):
        self.confirmed = True
        self.accept()
