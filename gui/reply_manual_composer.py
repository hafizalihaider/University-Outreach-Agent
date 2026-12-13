
"""Manual reply composition screen."""

from PySide6.QtWidgets import QLabel

from gui.reply_workflow_base import ReplyWorkflowBase


class ReplyManualComposer(ReplyWorkflowBase):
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
            title="Write Reply Manually",
        )

        heading = QLabel("Write Reply Manually")
        heading.setStyleSheet(
            "font-size:19px;font-weight:800;color:#EAF2FC;"
        )
        self.content_layout.addWidget(heading)

        self.add_subject_and_message()
        self.add_status_and_progress()
        self.add_footer(include_improve=True)

        self.status_label.setText(
            "Write your reply. You can improve it with AI before saving."
        )
