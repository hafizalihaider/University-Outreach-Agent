"""Thread-aware, draft-only reply workflow for University Outreach Agent."""
from __future__ import annotations

from email.utils import parseaddr
from typing import Any

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QDialog, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QPlainTextEdit, QComboBox, QProgressBar, QSizePolicy,
)

from services.gmail_client import GmailClient
from services.ollama_client import OllamaClient
from services.university_message_store import UniversityMessageStore


STYLE = """
QDialog { background: #0B1422; color: #EAF2FC; }
QFrame#Panel { background: #111F32; border: 1px solid #263B53; border-radius: 10px; }
QFrame#TitleBar { background: #101D2E; border: none; border-top-left-radius: 10px; border-top-right-radius: 10px; }
QLabel { color: #DCE7F5; background: transparent; }
QLabel#Brand { color: #8299B3; font-size: 9px; font-weight: 800; letter-spacing: 1px; }
QLabel#WindowTitle { color: #F1F6FF; font-size: 11px; font-weight: 800; }
QLabel#Muted { color: #91A8C2; font-size: 10px; }
QLabel#Field { color: #8299B3; font-size: 9px; font-weight: 800; letter-spacing: .6px; }
QLineEdit, QPlainTextEdit, QComboBox { background: #14243A; color: #EAF2FC; border: 1px solid #29415D; border-radius: 7px; padding: 8px; selection-background-color: #23618B; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus { border: 1px solid #45B9F2; }
QPushButton { background: #172A40; color: #C8D7E8; border: 1px solid #30465E; border-radius: 7px; padding: 8px 13px; font-size: 11px; font-weight: 700; }
QPushButton:hover { background: #203B57; border-color: #47708F; color: #FFFFFF; }
QPushButton:disabled { background: #172538; color: #71859C; border-color: #263B53; }
QPushButton#Primary { background: #1769A5; color: #FFFFFF; border: 1px solid #2B83C0; }
QPushButton#Primary:hover { background: #207DBE; }
QPushButton#Enhance { background: #343052; color: #DDD6FE; border: 1px solid #514878; padding: 5px 10px; font-size: 10px; }
QPushButton#Enhance:hover { background: #443D68; border-color: #8B7BC4; }
QPushButton#Close { background: transparent; border: none; color: #9CB0C6; font-size: 18px; padding: 0; }
QPushButton#Close:hover { background: #A83245; color: white; }
QProgressBar { background: #14243A; border: 1px solid #29415D; border-radius: 4px; height: 6px; }
QProgressBar::chunk { background: #45B9F2; border-radius: 4px; }
"""


def _header(headers: dict[str, Any], name: str) -> str:
    if not isinstance(headers, dict):
        return ""
    for key, value in headers.items():
        if str(key).lower() == name.lower():
            return str(value or "").strip()
    return ""


def _reply_subject(subject: str) -> str:
    value = str(subject or "").strip()
    return value if value.lower().startswith("re:") else (f"Re: {value}" if value else "Re:")


class AppDialog(QDialog):
    """Small frameless application-styled dialog shell."""
    def __init__(self, title: str, parent=None, width=560):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setModal(True)
        self.setFixedWidth(width)
        self.setStyleSheet(STYLE + "QDialog { border: 1px solid #29415D; border-radius: 11px; }")
        self._drag_offset = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        title_bar = QFrame()
        title_bar.setObjectName("TitleBar")
        title_row = QHBoxLayout(title_bar)
        title_row.setContentsMargins(17, 10, 10, 10)
        brand = QLabel("UNIVERSITY OUTREACH AGENT")
        brand.setObjectName("Brand")
        caption = QLabel(title.upper())
        caption.setObjectName("WindowTitle")
        close = QPushButton("×")
        close.setObjectName("Close")
        close.setFixedSize(28, 26)
        close.clicked.connect(self.reject)
        title_row.addWidget(brand)
        title_row.addStretch(1)
        title_row.addWidget(caption)
        title_row.addSpacing(8)
        title_row.addWidget(close)
        outer.addWidget(title_bar)
        self.content = QFrame()
        self.content.setStyleSheet("QFrame { background: transparent; border: none; }")
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(20, 18, 20, 18)
        self.content_layout.setSpacing(10)
        outer.addWidget(self.content, 1)
        self._title_bar = title_bar

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._title_bar.geometry().contains(event.position().toPoint()):
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)


class ReplyMethodSelectionDialog(AppDialog):
    """Three-option method picker. This dialog only selects the reply method."""

    def __init__(self, parent=None):
        super().__init__("Choose Reply Method", parent, 540)
        self.selected_method = None
        root = self.content_layout
        root.setSpacing(12)

        heading = QLabel("How would you like to reply?")
        heading.setStyleSheet("font-size:18px; font-weight:800; color:#F1F6FF;")
        note = QLabel("Select a method to continue.")
        note.setObjectName("Muted")
        root.addWidget(heading)
        root.addWidget(note)
        root.addSpacing(3)

        options = [
            ("✉", "template", "Use Template", "Load a previously saved email template."),
            ("✦", "ai", "Write with AI", "Generate a reply using the university's incoming email as context."),
            ("✎", "manual", "Write Manually", "Start with a blank reply and write it yourself."),
        ]
        for symbol, method, title, description in options:
            card = QPushButton()
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setMinimumHeight(82)
            card.setText(f"{symbol}     {title}\n          {description}")
            card.setStyleSheet("""
                QPushButton {
                    text-align: left;
                    white-space: pre-wrap;
                    background: #13243A;
                    color: #F1F6FF;
                    border: 1px solid #29415D;
                    border-radius: 9px;
                    padding: 13px 16px;
                    font-size: 12px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    background: #1A304A;
                    border: 1px solid #45B9F2;
                }
                QPushButton:pressed { background: #203B57; }
            """)
            card.clicked.connect(lambda checked=False, value=method: self._choose(value))
            root.addWidget(card)

        root.addSpacing(2)
        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        root.addLayout(footer)

    def _choose(self, method):
        self.selected_method = method
        self.accept()


class AIReviewDialog(AppDialog):
    """Explicitly asks before replacing the text with an AI result."""
    def __init__(self, original: str, revised: str, title="Review AI Enhancement", parent=None):
        super().__init__(title, parent, 720)
        self.setMinimumHeight(500)
        root = self.content_layout
        heading = QLabel("Review the suggested changes")
        heading.setStyleSheet("font-size:16px; font-weight:800; color:#F1F6FF;")
        note = QLabel("The original text remains unchanged unless you choose Use Enhanced Version.")
        note.setObjectName("Muted")
        note.setWordWrap(True)
        root.addWidget(heading)
        root.addWidget(note)
        columns = QHBoxLayout()
        self.original_view = QPlainTextEdit()
        self.original_view.setReadOnly(True)
        self.original_view.setPlainText(original)
        self.revised_view = QPlainTextEdit()
        self.revised_view.setReadOnly(True)
        self.revised_view.setPlainText(revised)
        for label_text, editor, color in (("CURRENT TEXT", self.original_view, "#8299B3"), ("AI SUGGESTION", self.revised_view, "#B9A8FF")):
            column = QVBoxLayout()
            label = QLabel(label_text)
            label.setObjectName("Field")
            label.setStyleSheet(f"color:{color};")
            column.addWidget(label)
            column.addWidget(editor, 1)
            columns.addLayout(column, 1)
        root.addLayout(columns, 1)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        reject = QPushButton("Keep Original")
        accept = QPushButton("Use Enhanced Version")
        accept.setObjectName("Primary")
        reject.clicked.connect(self.reject)
        accept.clicked.connect(self.accept)
        buttons.addWidget(reject)
        buttons.addWidget(accept)
        root.addLayout(buttons)


class AppNotification(AppDialog):
    def __init__(self, title, message, error=False, parent=None):
        super().__init__(title, parent, 430)
        heading = QLabel(title)
        heading.setStyleSheet(f"font-size:15px; font-weight:800; color:{'#FF8999' if error else '#63D7A7'};")
        body = QLabel(message)
        body.setWordWrap(True)
        body.setObjectName("Muted")
        self.content_layout.addWidget(heading)
        self.content_layout.addWidget(body)
        row = QHBoxLayout()
        row.addStretch(1)
        ok = QPushButton("OK")
        ok.setObjectName("Primary")
        ok.clicked.connect(self.accept)
        row.addWidget(ok)
        self.content_layout.addLayout(row)


class _ModelWorker(QThread):
    completed = Signal(list)
    failed = Signal(str)
    def run(self):
        try:
            self.completed.emit(OllamaClient().get_available_generation_models())
        except Exception as error:
            self.failed.emit(str(error))


class _AIWorker(QThread):
    completed = Signal(dict)
    failed = Signal(str)
    def __init__(self, model, mode, instructions="", subject="", body="", parent=None):
        super().__init__(parent)
        self.model, self.mode = model, mode
        self.instructions, self.subject, self.body = instructions, subject, body
    def run(self):
        try:
            client = OllamaClient(model=self.model)
            client.ensure_model_loaded()
            if self.mode == "enhance":
                result = client.improve_email(self.subject or "Reply", self.body)
            else:
                result = client.write_email(self.instructions)
            self.completed.emit(result)
        except Exception as error:
            self.failed.emit(str(error))


class _SaveWorker(QThread):
    completed = Signal(dict)
    failed = Signal(str)
    def __init__(self, arguments, parent=None):
        super().__init__(parent)
        self.arguments = arguments
    def run(self):
        try:
            self.completed.emit(GmailClient().create_reply_draft(**self.arguments))
        except Exception as error:
            self.failed.emit(str(error))


class ReplyComposerDialog(AppDialog):
    draft_created = Signal(dict)

    def __init__(self, original_message, database, method="manual", parent=None):
        super().__init__("Compose Reply", parent, 760)
        self.setMinimumHeight(650)
        self.resize(760, 700)
        self.original_message = dict(original_message or {})
        self.database = database
        self.method = method if method in {"template", "ai", "manual"} else "manual"
        self.templates = []
        self.thread_messages = []
        self.workers = []
        self.busy = False
        self.pending_ai_body = None
        self.pending_ai_result = None
        self._build_ui()
        self._load_templates()
        self._load_thread_context()
        self._discover_models()
        self._apply_method()

    @staticmethod
    def _field(text):
        label = QLabel(text)
        label.setObjectName("Field")
        return label

    def _build_ui(self):
        root = self.content_layout
        heading = QLabel("Prepare your response")
        heading.setStyleSheet("font-size:16px; font-weight:800; color:#F1F6FF;")
        sub = QLabel("Your reply will be saved in the original Gmail conversation. It will not be sent.")
        sub.setObjectName("Muted")
        sub.setWordWrap(True)
        root.addWidget(heading)
        root.addWidget(sub)

        original_panel = QFrame()
        original_panel.setObjectName("Panel")
        original_layout = QVBoxLayout(original_panel)
        original_layout.setContentsMargins(12, 10, 12, 10)
        original_layout.setSpacing(5)
        sender = str(self.original_message.get("sender") or "Unknown sender")
        original_layout.addWidget(self._field(f"ORIGINAL MESSAGE  ·  {sender}"))
        original_subject = QLabel(str(self.original_message.get("subject") or "(No subject)"))
        original_subject.setStyleSheet("font-weight:700;")
        original_layout.addWidget(original_subject)
        self.context_view = QPlainTextEdit()
        self.context_view.setReadOnly(True)
        self.context_view.setMaximumHeight(92)
        self.context_view.setPlainText(str(self.original_message.get("body") or self.original_message.get("snippet") or "No readable message body was stored."))
        original_layout.addWidget(self.context_view)
        root.addWidget(original_panel)

        editor_panel = QFrame()
        editor_panel.setObjectName("Panel")
        editor_layout = QVBoxLayout(editor_panel)
        editor_layout.setContentsMargins(13, 12, 13, 12)
        editor_layout.setSpacing(7)
        editor_layout.addWidget(self._field("TO"))
        self.to_input = QLineEdit(parseaddr(str(self.original_message.get("sender") or ""))[1])
        self.to_input.setReadOnly(True)
        editor_layout.addWidget(self.to_input)
        editor_layout.addWidget(self._field("SUBJECT"))
        self.subject_input = QLineEdit(_reply_subject(self.original_message.get("subject", "")))
        editor_layout.addWidget(self.subject_input)

        self.template_label = self._field("SAVED TEMPLATE")
        self.template_combo = QComboBox()
        self.template_combo.currentIndexChanged.connect(self._template_selected)
        editor_layout.addWidget(self.template_label)
        editor_layout.addWidget(self.template_combo)

        model_row = QHBoxLayout()
        self.model_label = self._field("AI MODEL")
        self.model_combo = QComboBox()
        self.model_combo.setMinimumWidth(180)
        self.model_combo.addItem("qwen3.5:0.8b")
        self.model_combo.setCurrentText("qwen3.5:0.8b")
        self.refresh_models_button = QPushButton("↻")
        self.refresh_models_button.setFixedWidth(34)
        self.refresh_models_button.setToolTip("Refresh installed Ollama models")
        self.refresh_models_button.clicked.connect(self._discover_models)
        model_row.addWidget(self.model_label)
        model_row.addWidget(self.model_combo, 1)
        model_row.addWidget(self.refresh_models_button)
        editor_layout.addLayout(model_row)

        body_toolbar = QHBoxLayout()
        body_toolbar.addWidget(self._field("MESSAGE"))
        body_toolbar.addStretch(1)
        self.enhance_button = QPushButton("✧ Enhance")
        self.enhance_button.setObjectName("Enhance")
        self.enhance_button.setToolTip("Correct grammar and improve clarity without changing meaning")
        self.enhance_button.clicked.connect(self._enhance)
        body_toolbar.addWidget(self.enhance_button)
        editor_layout.addLayout(body_toolbar)
        self.body_input = QPlainTextEdit()
        self.body_input.setPlaceholderText("Write your reply here...")
        self.body_input.setMinimumHeight(165)
        editor_layout.addWidget(self.body_input, 1)
        root.addWidget(editor_panel, 1)

        self.generate_button = QPushButton("✧ Generate Reply")
        self.generate_button.setObjectName("Primary")
        self.generate_button.clicked.connect(self._generate_reply)
        root.addWidget(self.generate_button, alignment=Qt.AlignmentFlag.AlignLeft)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.hide()
        self.status = QLabel("Ready.")
        self.status.setObjectName("Muted")
        self.status.setWordWrap(True)
        root.addWidget(self.progress)
        root.addWidget(self.status)

        footer = QHBoxLayout()
        footer.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        self.cancel_button = cancel
        save = QPushButton("Save to Gmail Drafts")
        save.setObjectName("Primary")
        save.clicked.connect(self._save_draft)
        self.save_button = save
        footer.addWidget(cancel)
        footer.addWidget(save)
        root.addLayout(footer)

    def _load_templates(self):
        self.templates = []
        self.template_combo.clear()
        self.template_combo.addItem("Choose a saved template...", None)
        try:
            self.templates = self.database.get_email_templates() if self.database else []
        except Exception as error:
            self.status.setText(f"Could not load saved templates: {error}")
        for item in self.templates:
            self.template_combo.addItem(str(item.get("template_name") or "Untitled Template"), item.get("id"))

    def _load_thread_context(self):
        thread_id = str(self.original_message.get("gmail_thread_id") or "")
        try:
            store = UniversityMessageStore(self.database)
            self.thread_messages = [m for m in store.get_messages() if str(m.get("gmail_thread_id") or "") == thread_id]
        except Exception:
            self.thread_messages = []
        if not self.thread_messages:
            self.thread_messages = [self.original_message]

    def _discover_models(self):
        if self.busy or any(w.isRunning() for w in self.workers):
            return
        worker = _ModelWorker(self)
        worker.completed.connect(self._models_loaded)
        worker.failed.connect(lambda error: self.status.setText(f"Model discovery failed: {error}"))
        worker.finished.connect(lambda current=worker: self._release_worker(current))
        self.workers.append(worker)
        self.refresh_models_button.setEnabled(False)
        worker.start()

    def _models_loaded(self, models):
        current = self.model_combo.currentText().strip()
        self.model_combo.clear()
        self.model_combo.addItems(models or [])
        preferred = "qwen3.5:0.8b"
        target = preferred if preferred in (models or []) else current
        index = self.model_combo.findText(target) if target else -1
        if index < 0 and models:
            index = 0
        if index >= 0:
            self.model_combo.setCurrentIndex(index)
        if not models:
            self.status.setText("No installed Ollama generation models found. AI actions are unavailable.")
        elif preferred not in models:
            self.status.setText(f"{preferred} is not installed; selected {self.model_combo.currentText()} instead.")

    def _release_worker(self, worker):
        if worker in self.workers:
            self.workers.remove(worker)
        worker.deleteLater()
        self.refresh_models_button.setEnabled(not self.busy)

    def _apply_method(self):
        self.template_label.setVisible(self.method == "template")
        self.template_combo.setVisible(self.method == "template")
        self.model_label.setVisible(self.method == "ai")
        self.model_combo.setVisible(self.method == "ai")
        self.refresh_models_button.setVisible(self.method == "ai")
        self.generate_button.setVisible(self.method == "ai")
        if self.method == "manual":
            self.status.setText("Write your reply. Use Enhance for optional AI proofreading.")
        elif self.method == "template":
            self.status.setText("Choose a saved template. You can edit it and use Enhance.")
        else:
            self.status.setText("Generate a contextual reply, then review and edit it before saving.")

    def _template_selected(self, index):
        if self.method != "template" or index < 0:
            return
        template_id = self.template_combo.itemData(index)
        if template_id is None:
            return
        template = next((t for t in self.templates if str(t.get("id")) == str(template_id)), None)
        if template:
            self.body_input.setPlainText(str(template.get("body") or ""))
            self.status.setText(f"Loaded template: {template.get('template_name', 'Untitled')}. Edit before saving.")

    def _thread_prompt(self):
        parts = []
        for item in self.thread_messages:
            parts.append(
                f"FROM: {item.get('sender', '')}\nSUBJECT: {item.get('subject', '')}\nMESSAGE:\n{item.get('body') or item.get('snippet') or ''}"
            )
        return "\n\n--- CONVERSATION MESSAGE ---\n\n".join(parts)

    def _start_ai(self, mode):
        if self.busy:
            return
        model = self.model_combo.currentText().strip()
        if not model:
            self.status.setText("No Ollama model is selected. Refresh installed models.")
            return
        subject = self.subject_input.text().strip()
        body = self.body_input.toPlainText().strip()
        if mode == "enhance" and not body:
            self.status.setText("Write a reply before using Enhance.")
            return
        instructions = (
            "Write a professional, concise reply to the incoming university email below. "
            "Use only facts in the thread. Do not invent names, dates, programs, agreements, or commitments. "
            "If information is missing, ask a question or use a clear placeholder. Keep the subject as a reply.\n\n"
            + self._thread_prompt()
        )
        worker = _AIWorker(model, mode, instructions, subject, body, self)
        worker.completed.connect(lambda result, action=mode, old=body: self._ai_completed(result, action, old))
        worker.failed.connect(lambda error: self._finish_busy(f"AI operation failed: {error}"))
        worker.finished.connect(lambda current=worker: self._release_worker(current))
        self.workers.append(worker)
        self._set_busy(True, "Ollama is preparing your reply..." if mode == "write" else "Checking grammar and improving clarity...")
        worker.start()

    def _generate_reply(self):
        self._start_ai("write")

    def _enhance(self):
        self._start_ai("enhance")

    def _ai_completed(self, result, mode, original_body):
        revised = str(result.get("body") or "").strip() if isinstance(result, dict) else ""
        self._set_busy(False)
        if not revised:
            self.status.setText("AI returned no usable message. Your original text is unchanged.")
            return
        if revised == original_body.strip():
            self.status.setText("No changes were needed. Your reply is already clear.")
            return
        title = "Review AI Enhancement" if mode == "enhance" else "Review Generated Reply"
        review = AIReviewDialog(original_body, revised, title, self)
        if review.exec() == QDialog.DialogCode.Accepted:
            self.body_input.setPlainText(revised)
            self.status.setText("AI suggestion accepted. You can continue editing before saving.")
        else:
            self.status.setText("Original message retained. No AI changes were applied.")

    def _set_busy(self, value, message=""):
        self.busy = value
        self.progress.setVisible(value)
        self.save_button.setEnabled(not value)
        self.cancel_button.setEnabled(not value)
        self.enhance_button.setEnabled(not value)
        self.generate_button.setEnabled(not value)
        self.refresh_models_button.setEnabled(not value)
        if message:
            self.status.setText(message)

    def _finish_busy(self, message):
        self._set_busy(False)
        self.status.setText(message)

    def _save_draft(self):
        if self.busy:
            return
        to_address = self.to_input.text().strip()
        subject = self.subject_input.text().strip()
        body = self.body_input.toPlainText().strip()
        msg = self.original_message
        thread_id = str(msg.get("gmail_thread_id") or "").strip()
        message_id = str(msg.get("gmail_message_id") or "").strip()
        headers = msg.get("headers") if isinstance(msg.get("headers"), dict) else {}
        if not all((to_address, subject, body, thread_id, message_id)):
            self.status.setText("Recipient, subject, message body, and original Gmail IDs are required.")
            return
        args = {
            "to": to_address,
            "subject": subject,
            "body": body,
            "thread_id": thread_id,
            "original_message_id": message_id,
            "original_headers": headers,
        }
        worker = _SaveWorker(args, self)
        worker.completed.connect(self._draft_saved)
        worker.failed.connect(lambda error: self._finish_busy(f"Could not create Gmail draft: {error}"))
        worker.finished.connect(lambda current=worker: self._release_worker(current))
        self.workers.append(worker)
        self._set_busy(True, "Saving reply in the original Gmail conversation...")
        worker.start()

    def _draft_saved(self, result):
        if not isinstance(result, dict) or not result.get("id"):
            self._finish_busy("Gmail did not confirm that the draft was created.")
            return
        self.draft_created.emit(result)
        self._finish_busy("Reply saved successfully in the original Gmail conversation. It has not been sent.")
        AppNotification("Reply Saved Successfully", "Your reply is saved in the original Gmail conversation as a draft. It has not been sent.", parent=self).exec()
        self.accept()

    def closeEvent(self, event):
        if any(worker.isRunning() for worker in self.workers):
            event.ignore()
            self.status.setText("Wait for the current operation to finish before closing.")
            return
        event.accept()
