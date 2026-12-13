
"""In-app reply composer for university-related Gmail messages."""

from __future__ import annotations

from email.utils import parseaddr
from typing import Any

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QLabel,
    QPushButton,
    QComboBox,
    QLineEdit,
    QTextEdit,
    QVBoxLayout,
    QHBoxLayout,
)

from services.gmail_worker import GmailWorker
from services.ollama_client import OllamaClient


BACKGROUND = "#0B1422"
PANEL = "#111F32"
INPUT = "#14243A"
BORDER = "#263B53"
TEXT = "#EAF2FC"
MUTED = "#91A5BD"
BLUE = "#1769A5"


def _header_value(headers: Any, name: str) -> str:
    """Retrieve an email header without depending on key casing."""
    if not isinstance(headers, dict):
        return ""

    target = name.casefold()

    for key, value in headers.items():
        if str(key).casefold() == target:
            if isinstance(value, (list, tuple)):
                return " ".join(str(item) for item in value if item)
            return str(value or "").strip()

    return ""


def _reply_subject(subject: str) -> str:
    subject = str(subject or "").strip()

    if not subject:
        return "Re:"

    if subject.casefold().startswith("re:"):
        return subject

    return f"Re: {subject}"


def _email_address(sender: str) -> str:
    return parseaddr(str(sender or ""))[1].strip()


def _build_reply_headers(headers: Any) -> dict[str, str]:
    """Build RFC reply headers from the original message."""
    message_id = _header_value(headers, "Message-ID")
    original_references = _header_value(headers, "References")

    if not message_id:
        return {}

    # Avoid adding the original Message-ID twice.
    references = [
        item for item in original_references.split()
        if item
    ]

    if message_id not in references:
        references.append(message_id)

    return {
        "In-Reply-To": message_id,
        "References": " ".join(references),
    }


class ModelDiscoveryWorker(QThread):
    completed = Signal(list)
    failed = Signal(str)

    def run(self):
        try:
            client = OllamaClient()
            models = client.get_available_generation_models()
            self.completed.emit(models or [])
        except Exception as error:
            self.failed.emit(str(error))


class ReplyGenerationWorker(QThread):
    completed = Signal(dict)
    failed = Signal(str)

    def __init__(
        self,
        instructions: str,
        model_name: str,
        parent=None,
    ):
        super().__init__(parent)
        self.instructions = instructions
        self.model_name = model_name

    def run(self):
        try:
            client = OllamaClient(model=self.model_name)

            # Ensure the selected local model is available before generation.
            client.ensure_model_loaded()

            result = client.write_email(self.instructions)

            if not isinstance(result, dict):
                raise RuntimeError(
                    "Ollama returned an invalid response."
                )

            body = str(result.get("body") or "").strip()

            if not body:
                raise RuntimeError(
                    "Ollama returned an empty reply body."
                )

            self.completed.emit({
                "subject": str(result.get("subject") or "").strip(),
                "body": body,
            })

        except Exception as error:
            self.failed.emit(str(error))


class ReplyConfirmationDialog(QDialog):
    """Application-styled confirmation before sending a reply."""

    def __init__(self, recipient: str, subject: str, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Confirm Reply")
        self.setModal(True)
        self.setFixedWidth(440)

        self.setStyleSheet(f"""
            QDialog {{
                background-color: {BACKGROUND};
                color: {TEXT};
            }}
            QLabel {{
                color: {TEXT};
                background: transparent;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)

        title = QLabel("SEND REPLY?")
        title.setStyleSheet(
            "font-size: 15px; font-weight: 850; color: #EAF2FC;"
        )
        layout.addWidget(title)

        message = QLabel(
            "You are about to send this reply from your connected Gmail "
            "account. This action cannot be automatically undone."
        )
        message.setWordWrap(True)
        message.setStyleSheet(
            f"font-size: 11px; color: {MUTED};"
        )
        layout.addWidget(message)

        details = QFrame()
        details.setStyleSheet(f"""
            QFrame {{
                background-color: {PANEL};
                border: 1px solid {BORDER};
                border-radius: 8px;
            }}
        """)

        details_layout = QVBoxLayout(details)
        details_layout.setContentsMargins(12, 10, 12, 10)
        details_layout.setSpacing(6)

        recipient_label = QLabel(f"Recipient: {recipient}")
        recipient_label.setWordWrap(True)
        recipient_label.setStyleSheet("font-size: 10px;")
        details_layout.addWidget(recipient_label)

        subject_label = QLabel(f"Subject: {subject}")
        subject_label.setWordWrap(True)
        subject_label.setStyleSheet(
            "font-size: 10px; font-weight: 700;"
        )
        details_layout.addWidget(subject_label)

        layout.addWidget(details)

        buttons = QHBoxLayout()
        buttons.addStretch(1)

        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        self._style_button(cancel)
        buttons.addWidget(cancel)

        send = QPushButton("Send Reply")
        send.clicked.connect(self.accept)
        self._style_button(send, primary=True)
        buttons.addWidget(send)

        layout.addLayout(buttons)

    @staticmethod
    def _style_button(button, primary=False):
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(36)

        if primary:
            button.setStyleSheet("""
                QPushButton {
                    background-color: #1769A5;
                    color: white;
                    border: none;
                    border-radius: 8px;
                    padding: 8px 15px;
                    font-size: 10px;
                    font-weight: 750;
                }
                QPushButton:hover { background-color: #207DBE; }
            """)
        else:
            button.setStyleSheet("""
                QPushButton {
                    background-color: #172A40;
                    color: #C8D7E8;
                    border: 1px solid #30465E;
                    border-radius: 8px;
                    padding: 8px 15px;
                    font-size: 10px;
                    font-weight: 700;
                }
                QPushButton:hover { background-color: #203B57; }
            """)


class ReplyComposerDialog(QDialog):
    """Compose, save, or send a reply in the original Gmail thread."""

    draft_created = Signal(dict)
    reply_sent = Signal(dict)

    def __init__(
        self,
        original_message: dict,
        database=None,
        parent=None,
    ):
        super().__init__(parent)

        self.original_message = dict(original_message or {})
        self.database = database

        self.ai_worker = None
        self.model_worker = None
        self.gmail_worker = None

        self._gmail_pending_action = None
        self._created_draft = None
        self._send_requested = False
        self._closing_when_idle = False

        self.recipient = _email_address(
            self.original_message.get("sender", "")
        )

        self.thread_id = str(
            self.original_message.get("gmail_thread_id") or ""
        ).strip()

        self.original_subject = str(
            self.original_message.get("subject") or ""
        ).strip()

        self.reply_headers = _build_reply_headers(
            self.original_message.get("headers")
        )

        self._build_ui()
        self._load_templates()
        self._refresh_models()

    # ---------------------------------------------------------
    # UI
    # ---------------------------------------------------------

    def _build_ui(self):
        self.setWindowTitle("Reply to University Email")
        self.setMinimumSize(760, 700)
        self.resize(860, 790)
        self.setModal(True)

        self.setStyleSheet(f"""
            QDialog {{
                background-color: {BACKGROUND};
                color: {TEXT};
            }}
            QLabel {{
                color: {TEXT};
                background: transparent;
            }}
            QLineEdit, QTextEdit, QComboBox {{
                background-color: {INPUT};
                color: {TEXT};
                border: 1px solid {BORDER};
                border-radius: 8px;
                padding: 9px;
                selection-background-color: #24618A;
                font-size: 11px;
            }}
            QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{
                border: 1px solid #3477A5;
            }}
            QComboBox QAbstractItemView {{
                background-color: {PANEL};
                color: {TEXT};
                selection-background-color: #1B3854;
                border: 1px solid {BORDER};
            }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(11)

        heading = QLabel("REPLY COMPOSER")
        heading.setStyleSheet(
            "font-size: 16px; font-weight: 850; color: #EAF2FC;"
        )
        root.addWidget(heading)

        subtitle = QLabel(
            "Compose a response to the selected university email. "
            "Saving creates a Gmail draft; sending requires confirmation."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(
            f"font-size: 10px; color: {MUTED};"
        )
        root.addWidget(subtitle)

        # Original email context.
        original_panel = QFrame()
        original_panel.setStyleSheet(f"""
            QFrame {{
                background-color: {PANEL};
                border: 1px solid {BORDER};
                border-radius: 10px;
            }}
        """)

        original_layout = QVBoxLayout(original_panel)
        original_layout.setContentsMargins(13, 11, 13, 11)
        original_layout.setSpacing(5)

        original_heading = QLabel("ORIGINAL EMAIL")
        original_heading.setStyleSheet(
            "font-size: 9px; font-weight: 850; color: #70D1FF;"
        )
        original_layout.addWidget(original_heading)

        sender = str(
            self.original_message.get("sender") or "Unknown sender"
        )

        body = (
            self.original_message.get("body")
            or self.original_message.get("snippet")
            or "(No readable message body.)"
        )

        sender_label = QLabel(f"From: {sender}")
        sender_label.setWordWrap(True)
        sender_label.setStyleSheet(
            "font-size: 10px; color: #D5E0EE;"
        )
        original_layout.addWidget(sender_label)

        subject_label = QLabel(
            f"Subject: {self.original_subject or '(No subject)'}"
        )
        subject_label.setWordWrap(True)
        subject_label.setStyleSheet(
            "font-size: 10px; font-weight: 700;"
        )
        original_layout.addWidget(subject_label)

        self.original_body = QTextEdit()
        self.original_body.setReadOnly(True)
        self.original_body.setPlainText(str(body))
        self.original_body.setMaximumHeight(115)
        self.original_body.setStyleSheet("""
            QTextEdit {
                background-color: #0B1829;
                border: 1px solid #263B53;
                border-radius: 7px;
                color: #BFCFE0;
                font-size: 10px;
                padding: 7px;
            }
        """)
        original_layout.addWidget(self.original_body)

        root.addWidget(original_panel)

        self._add_field_label(root, "TO")

        self.recipient_input = QLineEdit()
        self.recipient_input.setReadOnly(True)
        self.recipient_input.setText(self.recipient)
        root.addWidget(self.recipient_input)

        self._add_field_label(root, "SUBJECT")

        self.subject_input = QLineEdit()
        self.subject_input.setText(
            _reply_subject(self.original_subject)
        )
        root.addWidget(self.subject_input)

        # Composition method.
        self._add_field_label(root, "COMPOSITION METHOD")

        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Write Myself", "manual")
        self.mode_combo.addItem("Use Saved Template", "template")
        self.mode_combo.addItem("Write with AI", "ai")
        self.mode_combo.currentIndexChanged.connect(
            self._on_mode_changed
        )
        mode_row.addWidget(self.mode_combo, 1)

        self.template_combo = QComboBox()
        self.template_combo.setMinimumWidth(190)
        self.template_combo.addItem(
            "Choose a saved template...",
            None,
        )
        self.template_combo.currentIndexChanged.connect(
            self._on_template_selected
        )
        mode_row.addWidget(self.template_combo, 1)

        root.addLayout(mode_row)

        # AI panel.
        self.ai_panel = QFrame()
        self.ai_panel.setStyleSheet(f"""
            QFrame {{
                background-color: {PANEL};
                border: 1px solid {BORDER};
                border-radius: 9px;
            }}
        """)

        ai_layout = QVBoxLayout(self.ai_panel)
        ai_layout.setContentsMargins(11, 9, 11, 9)
        ai_layout.setSpacing(7)

        model_row = QHBoxLayout()

        model_label = QLabel("OLLAMA MODEL")
        model_label.setStyleSheet(
            "font-size: 9px; font-weight: 800; color: #91A5BD;"
        )
        model_row.addWidget(model_label)

        self.model_combo = QComboBox()
        self.model_combo.setMinimumWidth(180)
        model_row.addWidget(self.model_combo, 1)

        self.refresh_models_button = QPushButton("Refresh Models")
        self.refresh_models_button.clicked.connect(
            self._refresh_models
        )
        self._style_button(self.refresh_models_button)
        model_row.addWidget(self.refresh_models_button)

        ai_layout.addLayout(model_row)

        self.ai_instructions = QLineEdit()
        self.ai_instructions.setPlaceholderText(
            "Instructions: Thank them, ask about application deadlines..."
        )
        ai_layout.addWidget(self.ai_instructions)

        self.generate_button = QPushButton("Generate Reply with AI")
        self.generate_button.clicked.connect(
            self._generate_reply
        )
        self._style_button(self.generate_button, primary=True)
        ai_layout.addWidget(self.generate_button)

        self.ai_status_label = QLabel(
            "AI uses the original email as context."
        )
        self.ai_status_label.setWordWrap(True)
        self.ai_status_label.setStyleSheet(
            f"font-size: 9px; color: {MUTED};"
        )
        ai_layout.addWidget(self.ai_status_label)

        root.addWidget(self.ai_panel)
        self.ai_panel.hide()

        self._add_field_label(root, "REPLY BODY")

        self.reply_body = QTextEdit()
        self.reply_body.setPlaceholderText(
            "Write your reply here..."
        )
        self.reply_body.setMinimumHeight(180)
        self.reply_body.setStyleSheet("""
            QTextEdit {
                background-color: #0B1829;
                color: #EAF2FC;
                border: 1px solid #263B53;
                border-radius: 9px;
                padding: 10px;
                font-size: 11px;
                selection-background-color: #24618A;
            }
            QTextEdit:focus {
                border: 1px solid #3477A5;
            }
        """)
        root.addWidget(self.reply_body, 1)

        self.status_label = QLabel(
            "Review the recipient, subject, and reply before proceeding."
        )
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet(
            f"font-size: 10px; color: {MUTED};"
        )
        root.addWidget(self.status_label)

        # Footer actions.
        button_row = QHBoxLayout()
        button_row.addStretch(1)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.reject)
        self._style_button(self.cancel_button)
        button_row.addWidget(self.cancel_button)

        self.save_button = QPushButton("Save to Gmail Drafts")
        self.save_button.clicked.connect(
            self._save_draft
        )
        self._style_button(self.save_button, primary=True)
        button_row.addWidget(self.save_button)

        self.send_button = QPushButton("Send Reply")
        self.send_button.clicked.connect(
            self._confirm_and_send
        )
        self._style_button(self.send_button, primary=True)
        button_row.addWidget(self.send_button)

        root.addLayout(button_row)

    @staticmethod
    def _add_field_label(layout, text):
        label = QLabel(text)
        label.setStyleSheet(
            "font-size: 9px; font-weight: 850; "
            "letter-spacing: 1px; color: #8299B3;"
        )
        layout.addWidget(label)

    @staticmethod
    def _style_button(button, primary=False):
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(36)

        if primary:
            button.setStyleSheet("""
                QPushButton {
                    background-color: #1769A5;
                    color: white;
                    border: none;
                    border-radius: 8px;
                    padding: 8px 14px;
                    font-size: 10px;
                    font-weight: 750;
                }
                QPushButton:hover { background-color: #207DBE; }
                QPushButton:disabled {
                    background-color: #26364A;
                    color: #71849A;
                }
            """)
        else:
            button.setStyleSheet("""
                QPushButton {
                    background-color: #172A40;
                    color: #C8D7E8;
                    border: 1px solid #30465E;
                    border-radius: 8px;
                    padding: 8px 14px;
                    font-size: 10px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    background-color: #203B57;
                    color: white;
                }
                QPushButton:disabled {
                    color: #71849A;
                    background-color: #172538;
                }
            """)

    # ---------------------------------------------------------
    # TEMPLATES
    # ---------------------------------------------------------

    def _load_templates(self):
        self.template_combo.blockSignals(True)
        self.template_combo.clear()
        self.template_combo.addItem(
            "Choose a saved template...",
            None,
        )

        try:
            templates = (
                self.database.get_email_templates()
                if self.database is not None
                else []
            )

            for template in templates:
                self.template_combo.addItem(
                    str(
                        template.get("template_name")
                        or "Untitled template"
                    ),
                    template,
                )

            if not templates:
                self.template_combo.setToolTip(
                    "No saved email templates are available."
                )

        except Exception as error:
            self.status_label.setText(
                f"Could not load saved templates: {error}"
            )

        self.template_combo.blockSignals(False)

    def _on_template_selected(self, index):
        template = self.template_combo.itemData(index)

        if not isinstance(template, dict):
            return

        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentIndex(
            self.mode_combo.findData("template")
        )
        self.mode_combo.blockSignals(False)

        self.ai_panel.hide()

        template_body = str(
            template.get("body") or ""
        ).strip()

        if not template_body:
            self.status_label.setText(
                "The selected template has no body."
            )
            return

        # Preserve the original conversation subject.
        self.subject_input.setText(
            _reply_subject(self.original_subject)
        )

        self.reply_body.setPlainText(template_body)

        self.status_label.setText(
            "Template loaded. Adapt its content to the original conversation."
        )

    def _on_mode_changed(self, _index):
        mode = self.mode_combo.currentData()
        self.ai_panel.setVisible(mode == "ai")

        if mode == "manual":
            self.status_label.setText(
                "Manual composition selected."
            )

        elif mode == "template":
            self.status_label.setText(
                "Choose a saved template from the template selector."
            )

        elif mode == "ai":
            self.status_label.setText(
                "Provide instructions and generate a context-aware reply."
            )

    # ---------------------------------------------------------
    # OLLAMA
    # ---------------------------------------------------------

    def _refresh_models(self):
        if (
            self.model_worker is not None
            and self.model_worker.isRunning()
        ):
            return

        self.refresh_models_button.setEnabled(False)
        self.model_combo.clear()
        self.model_combo.addItem("Discovering models...")

        worker = ModelDiscoveryWorker(self)
        self.model_worker = worker

        worker.completed.connect(self._on_models_loaded)
        worker.failed.connect(self._on_models_failed)
        worker.finished.connect(
            self._on_model_worker_finished
        )

        worker.start()

    def _on_models_loaded(self, models):
        self.model_combo.clear()

        if models:
            self.model_combo.addItems(models)

            if "qwen3:4b" in models:
                self.model_combo.setCurrentText("qwen3:4b")

            self.ai_status_label.setText(
                f"{len(models)} local generation model(s) available."
            )
        else:
            self.model_combo.addItem(
                "No generation models found"
            )
            self.ai_status_label.setText(
                "No Ollama generation models are installed."
            )

    def _on_models_failed(self, error):
        self.model_combo.clear()
        self.model_combo.addItem("Ollama unavailable")

        self.ai_status_label.setText(
            f"Could not retrieve Ollama models: {error}"
        )

    def _on_model_worker_finished(self):
        self.refresh_models_button.setEnabled(True)

        worker = self.model_worker
        self.model_worker = None

        if worker is not None:
            worker.deleteLater()

        self._finish_deferred_close_if_idle()

    def _generate_reply(self):
        if self._has_running_worker():
            return

        model_name = self.model_combo.currentText().strip()

        if not model_name or model_name in {
            "Ollama unavailable",
            "No generation models found",
            "Discovering models...",
        }:
            self.ai_status_label.setText(
                "Select an installed Ollama generation model."
            )
            return

        instructions = self.ai_instructions.text().strip()

        if not instructions:
            instructions = (
                "Write a professional, concise, context-aware reply. "
                "Respond directly to the sender's message. "
                "Do not invent facts or commitments."
            )

        original_sender = self.original_message.get(
            "sender", ""
        )

        original_body = (
            self.original_message.get("body")
            or self.original_message.get("snippet")
            or ""
        )

        full_instructions = f"""
Write a reply to this original university email.

ORIGINAL SENDER:
{original_sender}

ORIGINAL SUBJECT:
{self.original_subject}

ORIGINAL MESSAGE:
{original_body}

USER'S REPLY INSTRUCTIONS:
{instructions}

Requirements:
- Write as the recipient of the original email.
- Be professional, concise, and specific.
- Respond to the sender's actual questions where possible.
- Do not invent facts, dates, promises, or commitments.
- If information is missing, do not guess.
- Return a suitable email subject and complete reply body.
"""

        self.generate_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.send_button.setEnabled(False)

        self.ai_status_label.setText(
            f"Generating reply with {model_name}..."
        )

        worker = ReplyGenerationWorker(
            full_instructions,
            model_name,
            self,
        )

        self.ai_worker = worker

        worker.completed.connect(
            self._on_reply_generated
        )
        worker.failed.connect(
            self._on_reply_generation_failed
        )
        worker.finished.connect(
            self._on_ai_worker_finished
        )

        worker.start()

    def _on_reply_generated(self, result):
        generated_body = str(
            result.get("body") or ""
        ).strip()

        if not generated_body:
            self.ai_status_label.setText(
                "Generation returned an empty reply."
            )
            return

        # Never replace the original thread subject with an AI subject.
        self.subject_input.setText(
            _reply_subject(self.original_subject)
        )

        self.reply_body.setPlainText(generated_body)

        self.ai_status_label.setText(
            "Reply generated. Review and edit it before proceeding."
        )

        self.status_label.setText(
            "AI reply generated. No email has been sent."
        )

    def _on_reply_generation_failed(self, error):
        self.ai_status_label.setText(
            f"AI generation failed: {error}"
        )

    def _on_ai_worker_finished(self):
        worker = self.ai_worker
        self.ai_worker = None

        self.generate_button.setEnabled(True)
        self.save_button.setEnabled(True)
        self.send_button.setEnabled(True)

        if worker is not None:
            worker.deleteLater()

        self._finish_deferred_close_if_idle()

    # ---------------------------------------------------------
    # GMAIL VALIDATION
    # ---------------------------------------------------------

    def _collect_reply_arguments(self):
        recipient = self.recipient_input.text().strip()
        subject = self.subject_input.text().strip()
        body = self.reply_body.toPlainText().strip()

        if not recipient or "@" not in recipient:
            raise ValueError(
                "The original sender does not contain a valid email address."
            )

        if not self.thread_id:
            raise ValueError(
                "The original Gmail thread ID is missing. "
                "A threaded reply cannot be created."
            )

        if not body:
            raise ValueError(
                "Write a reply before proceeding."
            )

        if not subject:
            raise ValueError(
                "The reply subject cannot be empty."
            )

        return {
            "to": recipient,
            "subject": _reply_subject(subject),
            "body": body,
            "thread_id": self.thread_id,
            "headers": self.reply_headers,
        }

    # ---------------------------------------------------------
    # SAVE DRAFT
    # ---------------------------------------------------------

    def _save_draft(self):
        if self._has_running_worker():
            return

        try:
            arguments = self._collect_reply_arguments()
        except ValueError as error:
            self.status_label.setText(str(error))
            return

        self._send_requested = False
        self._start_create_draft(arguments)

    # ---------------------------------------------------------
    # SEND REPLY
    # ---------------------------------------------------------

    def _confirm_and_send(self):
        if self._has_running_worker():
            return

        try:
            arguments = self._collect_reply_arguments()
        except ValueError as error:
            self.status_label.setText(str(error))
            return

        confirmation = ReplyConfirmationDialog(
            recipient=arguments["to"],
            subject=arguments["subject"],
            parent=self,
        )

        if confirmation.exec() != QDialog.DialogCode.Accepted:
            return

        self._send_requested = True
        self._start_create_draft(arguments)

    # ---------------------------------------------------------
    # GMAIL WORKER LIFECYCLE
    # ---------------------------------------------------------

    def _start_create_draft(self, arguments):
        self._gmail_pending_action = None
        self._created_draft = None

        self._set_busy(True)

        self.status_label.setText(
            "Creating the reply in Gmail Drafts..."
        )

        worker = GmailWorker(
            "create_draft",
            arguments,
            self,
        )

        self.gmail_worker = worker

        worker.operation_succeeded.connect(
            self._on_gmail_operation_succeeded
        )
        worker.operation_failed.connect(
            self._on_gmail_operation_failed
        )
        worker.finished.connect(
            self._on_gmail_worker_finished
        )

        worker.start()

    def _start_send_draft(self, draft_id):
        self._gmail_pending_action = None

        self.status_label.setText(
            "Sending the confirmed reply through Gmail..."
        )

        worker = GmailWorker(
            "send_draft",
            {"draft_id": draft_id},
            self,
        )

        self.gmail_worker = worker

        worker.operation_succeeded.connect(
            self._on_gmail_operation_succeeded
        )
        worker.operation_failed.connect(
            self._on_gmail_operation_failed
        )
        worker.finished.connect(
            self._on_gmail_worker_finished
        )

        worker.start()

    def _on_gmail_operation_succeeded(self, operation, result):
        if operation == "create_draft":
            if not isinstance(result, dict) or not result.get("id"):
                self._gmail_pending_action = None
                self.status_label.setText(
                    "Gmail did not return a valid draft ID."
                )
                return

            self._created_draft = result

            # Notify the parent page so it can update its status.
            self.draft_created.emit(result)

            if self._send_requested:
                # Wait for the create worker to finish before starting
                # another QThread.
                self._gmail_pending_action = "send_created_draft"
                self.status_label.setText(
                    "Reply draft created. Preparing the confirmed send..."
                )
            else:
                self._gmail_pending_action = "close_after_save"
                self.status_label.setText(
                    "Reply successfully saved to Gmail Drafts."
                )

        elif operation == "send_draft":
            if not isinstance(result, dict) or not result.get("success"):
                self._gmail_pending_action = None
                self.status_label.setText(
                    "Gmail did not confirm that the reply was sent. "
                    "The saved draft should remain available in Gmail."
                )
                return

            self.reply_sent.emit(result)

            self._gmail_pending_action = "close_after_send"
            self.status_label.setText(
                "Reply successfully sent."
            )

    def _on_gmail_operation_failed(self, operation, error):
        self._gmail_pending_action = None

        if operation == "create_draft":
            self.status_label.setText(
                f"Could not create the Gmail reply draft: {error}"
            )

        elif operation == "send_draft":
            self.status_label.setText(
                "The reply draft was created, but Gmail could not "
                f"confirm sending it: {error}. The draft remains available."
            )

    def _on_gmail_worker_finished(self):
        worker = self.gmail_worker
        self.gmail_worker = None

        if worker is not None:
            worker.deleteLater()

        pending_action = self._gmail_pending_action
        self._gmail_pending_action = None

        if pending_action == "send_created_draft":
            draft = self._created_draft or {}
            draft_id = str(draft.get("id") or "").strip()

            if draft_id:
                self._start_send_draft(draft_id)
                return

            self._set_busy(False)
            self.status_label.setText(
                "The reply draft was created, but its ID is missing. "
                "It was not sent."
            )
            return

        if pending_action in {
            "close_after_save",
            "close_after_send",
        }:
            self._set_busy(False)
            self.accept()
            return

        self._set_busy(False)
        self._finish_deferred_close_if_idle()

    def _set_busy(self, busy):
        self.save_button.setEnabled(not busy)
        self.send_button.setEnabled(not busy)
        self.cancel_button.setEnabled(not busy)
        self.generate_button.setEnabled(not busy)
        self.refresh_models_button.setEnabled(not busy)

        self.mode_combo.setEnabled(not busy)
        self.template_combo.setEnabled(not busy)
        self.model_combo.setEnabled(not busy)

        self.reply_body.setReadOnly(busy)
        self.subject_input.setReadOnly(busy)

    # ---------------------------------------------------------
    # SAFE DIALOG CLOSING
    # ---------------------------------------------------------

    def _has_running_worker(self):
        workers = (
            self.ai_worker,
            self.model_worker,
            self.gmail_worker,
        )

        return any(
            worker is not None and worker.isRunning()
            for worker in workers
        )

    def _finish_deferred_close_if_idle(self):
        if self._closing_when_idle and not self._has_running_worker():
            self._closing_when_idle = False
            self.reject()

    def closeEvent(self, event):
        if self._has_running_worker():
            self._closing_when_idle = True
            self.status_label.setText(
                "A background operation is still running. "
                "The composer will close when it finishes."
            )
            event.ignore()
            return

        event.accept()
