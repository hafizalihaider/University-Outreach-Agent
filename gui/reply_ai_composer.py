
"""AI-assisted reply composition screen."""

from PySide6.QtWidgets import (
    QLabel, QPushButton, QPlainTextEdit,
)

from gui.reply_workflow_base import ReplyWorkflowBase
from services.university_message_store import UniversityMessageStore


class ReplyAIComposer(ReplyWorkflowBase):
    def __init__(
        self,
        original_message,
        database=None,
        parent=None,
    ):
        super().__init__(
            original_message,
            database,
            parent,
            title="Write Reply with AI",
        )

        heading = QLabel("Write Reply with AI")
        heading.setStyleSheet(
            "font-size:19px;font-weight:800;color:#EAF2FC;"
        )
        self.content_layout.addWidget(heading)

        self.content_layout.addWidget(
            self.field_label("EMAIL INSTRUCTIONS")
        )

        self.instructions_input = QPlainTextEdit()
        self.instructions_input.setPlaceholderText(
            "Describe what you want the AI to write in your reply..."
        )
        self.instructions_input.setFixedHeight(115)
        self.content_layout.addWidget(self.instructions_input)

        self.generate_button = QPushButton("✧  Generate Email")
        self.generate_button.setObjectName("Primary")
        self.generate_button.clicked.connect(self.generate_email)
        self.content_layout.addWidget(self.generate_button)

        self.content_layout.addSpacing(3)

        self.content_layout.addWidget(
            self.field_label("GENERATED EMAIL")
        )

        self.add_subject_and_message(subject="", body="")
        self.add_status_and_progress()
        self.add_footer(include_improve=False)

        self.status_label.setText(
            "Enter your instructions and generate a reply."
        )

    def _conversation_context(self):
        thread_id = str(
            self.original_message.get("gmail_thread_id") or ""
        ).strip()

        messages = []

        if self.database and thread_id:
            try:
                store = UniversityMessageStore(self.database)
                messages = [
                    message
                    for message in store.get_messages()
                    if str(
                        message.get("gmail_thread_id") or ""
                    ) == thread_id
                ]
            except Exception:
                messages = []

        if not messages:
            messages = [self.original_message]

        parts = []

        for message in messages:
            sender = str(message.get("sender") or "Unknown sender")
            subject = str(message.get("subject") or "")
            body = str(
                message.get("body")
                or message.get("snippet")
                or ""
            )

            parts.append(
                f"FROM: {sender}\n"
                f"SUBJECT: {subject}\n"
                f"MESSAGE:\n{body}"
            )

        return "\n\n--- ORIGINAL CONVERSATION MESSAGE ---\n\n".join(
            parts
        )

    def generate_email(self):
        if self.busy:
            return

        user_instructions = (
            self.instructions_input.toPlainText().strip()
        )

        if not user_instructions:
            self.status_label.setText(
                "Enter instructions before generating an email."
            )
            return

        context = self._conversation_context()

        instructions = (
            "Write a professional, clear and contextually accurate "
            "email reply to the conversation below.\n\n"
            "Follow the user's instructions carefully.\n"
            "Do not invent names, dates, facts, university policies, "
            "agreements, attachments or commitments.\n"
            "Do not claim that an attachment is included unless the "
            "conversation or user explicitly says so.\n"
            "Return a dictionary containing a suitable email subject "
            "and the complete email body.\n\n"
            f"USER INSTRUCTIONS:\n{user_instructions}\n\n"
            f"ORIGINAL EMAIL CONVERSATION:\n{context}"
        )

        self.start_worker(
            "generate",
            {"instructions": instructions},
            "Ollama is generating your reply...",
        )
