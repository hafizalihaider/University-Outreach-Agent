
"""Saved-template reply composition screen."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QPushButton, QLabel,
)

from gui.reply_workflow_base import ReplyWorkflowBase


class ReplyTemplateSelector(ReplyWorkflowBase):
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
            title="Use Email Template",
        )

        self.templates = []

        heading = QLabel("Use Email Template")
        heading.setStyleSheet(
            "font-size:19px;font-weight:800;color:#EAF2FC;"
        )
        self.content_layout.addWidget(heading)

        self.content_layout.addWidget(
            self.field_label("SELECT TEMPLATE")
        )

        template_row = QHBoxLayout()

        self.template_combo = QComboBox()
        self.template_combo.setMinimumHeight(39)
        self.template_combo.currentIndexChanged.connect(
            self._template_selected
        )
        template_row.addWidget(self.template_combo, 1)

        self.refresh_button = QPushButton("↻  Refresh Templates")
        self.refresh_button.clicked.connect(self.refresh_templates)
        template_row.addWidget(self.refresh_button)

        self.content_layout.addLayout(template_row)

        self.add_subject_and_message(subject="", body="")
        self.add_status_and_progress()
        self.add_footer(include_improve=True)

        self.refresh_templates()

    def refresh_templates(self):
        if self.busy:
            return

        previous_id = self.template_combo.currentData()

        self.template_combo.blockSignals(True)
        self.template_combo.clear()
        self.template_combo.addItem(
            "Select a saved template...",
            None,
        )

        try:
            self.templates = (
                self.database.get_email_templates()
                if self.database else []
            )
        except Exception as error:
            self.templates = []
            self.status_label.setText(
                f"Could not load templates: {error}"
            )

        for template in self.templates:
            self.template_combo.addItem(
                str(
                    template.get("template_name")
                    or "Untitled Template"
                ),
                template.get("id"),
            )

        if previous_id is not None:
            index = self.template_combo.findData(previous_id)
            if index >= 0:
                self.template_combo.setCurrentIndex(index)

        self.template_combo.blockSignals(False)

        if not self.templates:
            self.status_label.setText(
                "No saved email templates were found."
            )
        else:
            self.status_label.setText(
                f"{len(self.templates)} template(s) loaded."
            )

    def _template_selected(self, index):
        if index < 0:
            return

        template_id = self.template_combo.itemData(index)
        if template_id is None:
            return

        template = next(
            (
                item for item in self.templates
                if str(item.get("id")) == str(template_id)
            ),
            None,
        )

        if template is None:
            return

        self.subject_input.setText(
            str(template.get("subject") or "")
        )
        self.body_input.setPlainText(
            str(template.get("body") or "")
        )

        self.status_label.setText(
            f"Loaded: {template.get('template_name', 'Template')}. "
            "You can edit the subject and message."
        )
