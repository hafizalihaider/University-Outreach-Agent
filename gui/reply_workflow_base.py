
"""Shared infrastructure for the three reply-composition screens."""

from __future__ import annotations

from email.utils import parseaddr

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QWidget,
)

from services.gmail_client import GmailClient
from services.ollama_client import OllamaClient


STYLE = """
QDialog { background: #0B1422; color: #EAF2FC; }
QFrame#TitleBar {
    background: #101D2E;
    border-bottom: 1px solid #263B53;
}
QLabel { color: #DCE7F5; background: transparent; }
QLabel#WindowTitle {
    color: #F1F6FF;
    font-size: 12px;
    font-weight: 800;
}
QLabel#Field {
    color: #8299B3;
    font-size: 10px;
    font-weight: 800;
}
QLabel#Status { color: #91A8C2; font-size: 10px; }
QLineEdit, QPlainTextEdit {
    background: #14243A;
    color: #EAF2FC;
    border: 1px solid #29415D;
    border-radius: 7px;
    padding: 9px;
    selection-background-color: #23618B;
}
QLineEdit:focus, QPlainTextEdit:focus {
    border: 1px solid #45B9F2;
}
QPushButton {
    background: #172A40;
    color: #C8D7E8;
    border: 1px solid #30465E;
    border-radius: 7px;
    padding: 9px 14px;
    font-size: 11px;
    font-weight: 700;
}
QPushButton:hover {
    background: #203B57;
    border-color: #47708F;
    color: white;
}
QPushButton:disabled {
    color: #71859C;
    background: #172538;
}
QPushButton#Primary {
    background: #1769A5;
    color: white;
    border-color: #2B83C0;
}
QPushButton#Primary:hover { background: #207DBE; }
QPushButton#Enhance {
    background: #343052;
    color: #DDD6FE;
    border-color: #514878;
}
QPushButton#Close {
    background: transparent;
    border: none;
    font-size: 20px;
    padding: 0;
}
QPushButton#Close:hover {
    background: #A83245;
    color: white;
}
QComboBox {
    background: #14243A;
    color: #EAF2FC;
    border: 1px solid #29415D;
    border-radius: 7px;
    padding: 8px;
}
QProgressBar {
    background: #14243A;
    border: 1px solid #29415D;
    border-radius: 4px;
    height: 6px;
}
QProgressBar::chunk {
    background: #45B9F2;
    border-radius: 4px;
}
"""


def reply_subject(subject: str) -> str:
    value = str(subject or "").strip()

    if not value:
        return "Re:"

    return (
        value
        if value.lower().startswith("re:")
        else f"Re: {value}"
    )


def sender_address(message: dict) -> str:
    sender = str(message.get("sender") or "")
    return parseaddr(sender)[1].strip()


class _TaskWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, operation, arguments, parent=None):
        super().__init__(parent)
        self.operation = operation
        self.arguments = arguments

    def run(self):
        try:
            if self.operation == "save":
                result = GmailClient().create_reply_draft(
                    **self.arguments
                )

            elif self.operation == "improve":
                client = OllamaClient()
                client.ensure_model_loaded()

                result = client.improve_email(
                    self.arguments["subject"],
                    self.arguments["body"],
                )

            elif self.operation == "generate":
                client = OllamaClient()
                client.ensure_model_loaded()

                result = client.write_email(
                    self.arguments["instructions"]
                )

            else:
                raise ValueError(
                    f"Unknown reply operation: {self.operation}"
                )

            self.completed.emit(result)

        except Exception as error:
            self.failed.emit(str(error))


class _ReplyNoticeDialog(QDialog):
    """Custom application-styled confirmation and error dialog."""

    def __init__(
        self,
        title,
        message,
        button_text="Okay",
        parent=None,
    ):
        super().__init__(parent)

        self.setWindowTitle(title)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
        )
        self.setModal(True)
        self.setFixedWidth(440)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)
        outer.setSpacing(0)

        title_bar = QFrame()
        title_bar.setObjectName("NoticeTitleBar")

        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(17, 12, 17, 12)

        title_label = QLabel(title)
        title_label.setObjectName("NoticeTitle")
        title_layout.addWidget(title_label)

        outer.addWidget(title_bar)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(16)

        message_label = QLabel(message)
        message_label.setObjectName("NoticeMessage")
        message_label.setWordWrap(True)
        layout.addWidget(message_label)

        buttons = QHBoxLayout()
        buttons.addStretch()

        okay = QPushButton(button_text)
        okay.setObjectName("Primary")
        okay.setMinimumWidth(95)
        okay.clicked.connect(self.accept)

        buttons.addWidget(okay)
        layout.addLayout(buttons)

        outer.addWidget(content)

        self.setStyleSheet("""
            QDialog {
                background: #0B1422;
                border: 1px solid #30445D;
                border-radius: 9px;
            }
            QFrame#NoticeTitleBar {
                background: #111D2C;
                border-bottom: 1px solid #26384D;
            }
            QLabel#NoticeTitle {
                color: #F1F6FF;
                font-size: 13px;
                font-weight: 800;
            }
            QLabel#NoticeMessage {
                color: #C8D7E8;
                font-size: 11px;
            }
            QPushButton {
                background: #172A40;
                color: #C8D7E8;
                border: 1px solid #30465E;
                border-radius: 7px;
                padding: 9px 14px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton#Primary {
                background: #1769A5;
                color: white;
                border-color: #2B83C0;
            }
            QPushButton#Primary:hover {
                background: #207DBE;
            }
        """)


class ReplyWorkflowBase(QDialog):
    """Base dialog shared by Template, Manual and AI reply workflows."""

    draft_created = Signal(dict)

    def __init__(
        self,
        original_message: dict,
        database=None,
        parent=None,
        title="Compose Reply",
    ):
        super().__init__(parent)

        self.original_message = dict(original_message or {})
        self.database = database
        self.workers = []
        self.busy = False
        self._drag_offset = None

        self.setWindowTitle(title)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
        )
        self.setModal(True)
        self.setMinimumSize(680, 610)
        self.resize(760, 690)
        self.setStyleSheet(STYLE)

        self._build_shell(title)

    def _build_shell(self, title):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)
        outer.setSpacing(0)

        self.title_bar = QFrame()
        self.title_bar.setObjectName("TitleBar")

        title_layout = QHBoxLayout(self.title_bar)
        title_layout.setContentsMargins(17, 7, 9, 7)

        heading = QLabel(title)
        heading.setObjectName("WindowTitle")
        title_layout.addWidget(heading)
        title_layout.addStretch()

        self.close_button = QPushButton("×")
        self.close_button.setObjectName("Close")
        self.close_button.setFixedSize(32, 30)
        self.close_button.clicked.connect(
            self.cancel_workflow
        )
        title_layout.addWidget(self.close_button)

        outer.addWidget(self.title_bar)

        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(24, 21, 24, 20)
        self.content_layout.setSpacing(12)

        outer.addWidget(self.content, 1)

    def field_label(self, text):
        label = QLabel(text)
        label.setObjectName("Field")
        return label

    def add_subject_and_message(self, subject=None, body=None):
        self.content_layout.addWidget(
            self.field_label("EMAIL SUBJECT")
        )

        self.subject_input = QLineEdit()
        self.subject_input.setPlaceholderText(
            "Enter email subject..."
        )

        self.subject_input.setText(
            subject
            if subject is not None
            else reply_subject(
                self.original_message.get("subject", "")
            )
        )

        self.content_layout.addWidget(self.subject_input)

        self.content_layout.addWidget(
            self.field_label("EMAIL MESSAGE")
        )

        self.body_input = QPlainTextEdit()
        self.body_input.setPlaceholderText(
            "Write your email message here..."
        )
        self.body_input.setPlainText(body or "")
        self.body_input.setMinimumHeight(230)

        self.content_layout.addWidget(
            self.body_input,
            1,
        )

    def add_status_and_progress(self):
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()

        self.content_layout.addWidget(self.progress)

        self.status_label = QLabel("Ready.")
        self.status_label.setObjectName("Status")
        self.status_label.setWordWrap(True)

        self.content_layout.addWidget(self.status_label)

    def add_footer(self, include_improve=False):
        row = QHBoxLayout()

        if include_improve:
            self.improve_button = QPushButton(
                "✧  Improve with AI"
            )
            self.improve_button.setObjectName("Enhance")
            self.improve_button.clicked.connect(
                self.improve_with_ai
            )
            row.addWidget(self.improve_button)

        row.addStretch()

        self.save_button = QPushButton("Save to Draft")
        self.save_button.setObjectName("Primary")
        self.save_button.clicked.connect(
            self.save_to_draft
        )
        row.addWidget(self.save_button)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(
            self.cancel_workflow
        )
        row.addWidget(self.cancel_button)

        self.content_layout.addLayout(row)

    def cancel_workflow(self):
        # Never close while a worker could still be creating a Gmail draft.
        if (
            self.busy
            or any(worker.isRunning() for worker in self.workers)
        ):
            self.status_label.setText(
                "The current operation is still running. "
                "Wait for it to finish before closing this screen."
            )
            return

        self.reject()

    def start_worker(self, operation, arguments, status):
        if self.busy:
            return

        worker = _TaskWorker(
            operation,
            arguments,
            self,
        )

        worker.completed.connect(
            lambda result, action=operation:
                self._worker_completed(action, result)
        )

        worker.failed.connect(
            lambda message, action=operation:
                self._worker_failed(action, message)
        )

        worker.finished.connect(
            lambda current=worker:
                self._release_worker(current)
        )

        self.workers.append(worker)
        self.busy = True

        self.progress.setVisible(True)
        self.status_label.setText(status)

        self._set_controls_enabled(False)
        worker.start()

    def _set_controls_enabled(self, enabled):
        self.close_button.setEnabled(enabled)
        self.save_button.setEnabled(enabled)

        if hasattr(self, "cancel_button"):
            self.cancel_button.setEnabled(enabled)

        if hasattr(self, "improve_button"):
            self.improve_button.setEnabled(enabled)

        if hasattr(self, "generate_button"):
            self.generate_button.setEnabled(enabled)

        if hasattr(self, "refresh_button"):
            self.refresh_button.setEnabled(enabled)

    def _release_worker(self, worker):
        if worker in self.workers:
            self.workers.remove(worker)

        worker.deleteLater()

    def _show_error(self, message):
        dialog = _ReplyNoticeDialog(
            "Could Not Complete Operation",
            str(message),
            parent=self,
        )
        dialog.exec()

    def _worker_failed(self, operation, message):
        self.busy = False
        self.progress.hide()
        self._set_controls_enabled(True)

        self.status_label.setText(
            f"Operation failed: {message}"
        )

        if operation == "save":
            self._show_error(
                "Gmail could not save this reply draft.\n\n"
                f"Details: {message}\n\n"
                "No success has been reported. Check the connection "
                "and try again."
            )

    def _worker_completed(self, operation, result):
        self.busy = False
        self.progress.hide()
        self._set_controls_enabled(True)

        if operation == "save":
            if (
                not isinstance(result, dict)
                or not result.get("id")
            ):
                self.status_label.setText(
                    "Gmail did not confirm draft creation."
                )

                self._show_error(
                    "Gmail did not return a confirmed draft ID. "
                    "The reply has not been marked as saved. "
                    "Check Gmail Drafts before retrying to avoid "
                    "creating a duplicate."
                )
                return

            # Notify Incoming Emails only after Gmail confirms creation.
            self.draft_created.emit(result)

            self.status_label.setText(
                "Reply saved in Gmail Drafts."
            )

            confirmation = _ReplyNoticeDialog(
                "Draft Saved",
                "Your reply has been saved to Gmail Drafts in the "
                "original conversation. It has not been sent.",
                button_text="Okay",
                parent=self,
            )

            confirmation.exec()
            self.accept()
            return

        if not isinstance(result, dict):
            self.status_label.setText(
                "The AI returned an invalid response."
            )
            self._show_error(
                "The AI returned an invalid response. Try again."
            )
            return

        subject = str(
            result.get("subject") or ""
        ).strip()

        body = str(
            result.get("body") or ""
        ).strip()

        if operation == "generate":
            if subject:
                self.subject_input.setText(subject)

            if body:
                self.body_input.setPlainText(body)

            if not subject and not body:
                self.status_label.setText(
                    "The AI did not return a usable subject or message."
                )
                self._show_error(
                    "The AI did not return a usable subject or message. "
                    "Revise your instructions and try again."
                )
            else:
                self.status_label.setText(
                    "Email generated. Review and edit it before saving."
                )

        elif operation == "improve":
            if body:
                self.body_input.setPlainText(body)

            if subject:
                self.subject_input.setText(subject)

            self.status_label.setText(
                "Email improved. Review it before saving."
            )

    def improve_with_ai(self):
        subject = self.subject_input.text().strip()
        body = self.body_input.toPlainText().strip()

        if not body:
            self.status_label.setText(
                "Write an email message before using Improve with AI."
            )
            return

        self.start_worker(
            "improve",
            {
                "subject": subject or "Reply",
                "body": body,
            },
            "Ollama is improving your email...",
        )

    def save_to_draft(self):
        if self.busy:
            return

        recipient = sender_address(
            self.original_message
        )

        subject = self.subject_input.text().strip()
        body = self.body_input.toPlainText().strip()

        thread_id = str(
            self.original_message.get("gmail_thread_id") or ""
        ).strip()

        message_id = str(
            self.original_message.get("gmail_message_id") or ""
        ).strip()

        headers = self.original_message.get("headers")

        if not isinstance(headers, dict):
            headers = {}

        missing = []

        if not recipient:
            missing.append("sender email address")

        if not subject:
            missing.append("email subject")

        if not body:
            missing.append("email message")

        if not thread_id:
            missing.append("Gmail thread ID")

        if not message_id:
            missing.append("original Gmail message ID")

        if missing:
            message = (
                "Cannot save draft. Missing: "
                + ", ".join(missing)
                + "."
            )

            self.status_label.setText(message)
            self._show_error(message)
            return

        arguments = {
            "to": recipient,
            "subject": subject,
            "body": body,
            "thread_id": thread_id,
            "original_message_id": message_id,
            "original_headers": headers,
        }

        self.start_worker(
            "save",
            arguments,
            "Saving reply to the original Gmail conversation...",
        )

    def mousePressEvent(self, event):
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.title_bar.geometry().contains(
                event.position().toPoint()
            )
        ):
            self._drag_offset = (
                event.globalPosition().toPoint()
                - self.frameGeometry().topLeft()
            )
            event.accept()
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (
            self._drag_offset is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            self.move(
                event.globalPosition().toPoint()
                - self._drag_offset
            )
            event.accept()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def closeEvent(self, event):
        if (
            self.busy
            or any(worker.isRunning() for worker in self.workers)
        ):
            event.ignore()

            if hasattr(self, "status_label"):
                self.status_label.setText(
                    "Wait for the current operation to finish."
                )

            return

        event.accept()
