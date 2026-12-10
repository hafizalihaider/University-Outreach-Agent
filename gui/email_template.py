
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QLineEdit,
    QDialog,
    QPlainTextEdit,
    QFormLayout,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QCheckBox,
)

TABLE_ROW_HEIGHT = 38


# =============================================================
# CUSTOM APPLICATION DIALOGS
# =============================================================

class GlassDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setModal(True)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )

    def build_shell(self, width=450):
        self.setFixedWidth(width)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)

        self.panel = QFrame()
        self.panel.setObjectName("GlassDialogPanel")
        self.panel.setStyleSheet("""
            QFrame#GlassDialogPanel {
                background-color: #101E30;
                border: 1px solid #34516F;
                border-radius: 17px;
            }
        """)

        outer.addWidget(self.panel)

        self.panel_layout = QVBoxLayout(self.panel)
        self.panel_layout.setContentsMargins(23, 21, 23, 21)
        self.panel_layout.setSpacing(13)

        return self.panel_layout

    def add_heading(self, heading, subtitle):
        title = QLabel(heading)
        title.setStyleSheet("""
            color: #F1F6FF;
            font-size: 19px;
            font-weight: 800;
            background: transparent;
        """)

        description = QLabel(subtitle)
        description.setWordWrap(True)
        description.setStyleSheet("""
            color: #9FB3CB;
            font-size: 12px;
            background: transparent;
        """)

        self.panel_layout.addWidget(title)
        self.panel_layout.addWidget(description)

    @staticmethod
    def style_button(button, primary=False, danger=False):
        if danger:
            background = "#963B50"
            hover = "#B84960"
            border = "#C35B70"
            foreground = "#FFFFFF"
        elif primary:
            background = "#147FC0"
            hover = "#2299DE"
            border = "#2498D7"
            foreground = "#FFFFFF"
        else:
            background = "#1A2B40"
            hover = "#263E58"
            border = "#304A67"
            foreground = "#E5EDF8"

        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(39)
        button.setStyleSheet(f"""
            QPushButton {{
                background-color: {background};
                border: 1px solid {border};
                border-radius: 8px;
                padding: 8px 15px;
                color: {foreground};
                font-size: 11px;
                font-weight: 800;
            }}
            QPushButton:hover {{
                background-color: {hover};
            }}
            QPushButton:disabled {{
                background-color: #172538;
                border: 1px solid #29394D;
                color: #62758B;
            }}
        """)


class DeleteOptionsDialog(GlassDialog):
    """First-stage choice: selected templates or all templates."""

    def __init__(self, selected_count, parent=None):
        super().__init__(parent)

        self.choice = None
        layout = self.build_shell(450)

        self.add_heading(
            "DELETE EMAIL TEMPLATES",
            "Choose which saved email templates you want to delete."
        )

        self.selected_button = QPushButton(
            f"DELETE SELECTED TEMPLATES ({selected_count})"
        )
        GlassDialog.style_button(
            self.selected_button,
            danger=True
        )
        self.selected_button.setEnabled(selected_count > 0)
        self.selected_button.clicked.connect(
            self._select_records
        )

        self.all_button = QPushButton(
            "DELETE ALL TEMPLATES"
        )
        GlassDialog.style_button(
            self.all_button,
            danger=True
        )
        self.all_button.clicked.connect(self._delete_all)

        layout.addWidget(self.selected_button)
        layout.addWidget(self.all_button)

        note = QLabel(
            "Deleted templates cannot be restored. "
            "This operation does not affect university records."
        )
        note.setWordWrap(True)
        note.setStyleSheet("""
            color: #8FA6C0;
            font-size: 11px;
            background: transparent;
        """)
        layout.addWidget(note)

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("Cancel")
        GlassDialog.style_button(cancel)
        cancel.clicked.connect(self.reject)

        buttons.addWidget(cancel)
        layout.addLayout(buttons)

    def _select_records(self):
        self.choice = "selected"
        self.accept()

    def _delete_all(self):
        self.choice = "all"
        self.accept()


class DeleteConfirmationDialog(GlassDialog):
    """Second-stage confirmation showing the exact target records."""

    def __init__(self, templates, delete_all=False, parent=None):
        super().__init__(parent)

        self.confirmed = False
        layout = self.build_shell(470)

        count = len(templates)

        if delete_all:
            heading = "CONFIRM DELETE ALL TEMPLATES"
            subtitle = (
                "You chose to permanently delete every saved email "
                "template. Review the records before continuing."
            )
        else:
            heading = "CONFIRM SELECTED TEMPLATES"
            subtitle = (
                "Only the selected templates listed below "
                "will be permanently deleted."
            )

        self.add_heading(heading, subtitle)

        count_label = QLabel(f"{count} TEMPLATE(S)")
        count_label.setStyleSheet("""
            color: #FF9CAB;
            font-size: 15px;
            font-weight: 900;
            background: transparent;
        """)
        layout.addWidget(count_label)

        names = [
            str(item.get("template_name", "Unnamed Template"))
            for item in templates[:12]
        ]

        names_label = QLabel(
            "\n".join(f"• {name}" for name in names)
        )

        if count > 12:
            names_label.setText(
                names_label.text() + f"\n... and {count - 12} more"
            )

        names_label.setWordWrap(True)
        names_label.setStyleSheet("""
            color: #DCE7F5;
            font-size: 11px;
            background: transparent;
        """)
        layout.addWidget(names_label)

        note = QLabel(
            "This action permanently removes the listed templates "
            "from the email template database."
        )
        note.setWordWrap(True)
        note.setStyleSheet("""
            color: #A9BCD2;
            font-size: 11px;
            background: transparent;
        """)
        layout.addWidget(note)

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("Cancel")
        GlassDialog.style_button(cancel)
        cancel.clicked.connect(self.reject)

        confirm = QPushButton("Confirm Delete")
        GlassDialog.style_button(confirm, danger=True)
        confirm.clicked.connect(self._confirm)

        buttons.addWidget(cancel)
        buttons.addWidget(confirm)
        layout.addLayout(buttons)

    def _confirm(self):
        self.confirmed = True
        self.accept()


class GlassNotificationDialog(GlassDialog):
    """Application-designed success/error notification."""

    def __init__(
        self,
        title,
        message,
        notification_type="success",
        parent=None
    ):
        super().__init__(parent)

        layout = self.build_shell(420)

        color = (
            "#63D7A7"
            if notification_type == "success"
            else "#FF8999"
        )

        self.add_heading(title, message)

        indicator = QFrame()
        indicator.setFixedHeight(3)
        indicator.setStyleSheet(
            f"background-color: {color}; border-radius: 1px;"
        )
        layout.addWidget(indicator)

        buttons = QHBoxLayout()
        buttons.addStretch()

        ok = QPushButton("OK")
        GlassDialog.style_button(ok, primary=True)
        ok.clicked.connect(self.accept)

        buttons.addWidget(ok)
        layout.addLayout(buttons)


# =============================================================
# CREATE / EDIT EMAIL TEMPLATE DIALOG
# =============================================================

class EmailTemplateDialog(QDialog):

    def __init__(self, parent=None, template=None):
        super().__init__(parent)

        self.template = template

        self.setWindowTitle(
            "Edit Email Template"
            if template
            else "Create Email Template"
        )
        self.setMinimumSize(650, 570)
        self.setModal(True)

        self.setStyleSheet("""
            QDialog {
                background-color: #0E1929;
                color: #E5EDF8;
            }
            QLabel {
                color: #C5D3E4;
                font-size: 12px;
                font-weight: 600;
            }
            QLineEdit, QPlainTextEdit {
                background-color: #14243A;
                border: 1px solid #2B4563;
                border-radius: 8px;
                padding: 10px 11px;
                color: #F2F7FF;
                font-size: 12px;
                selection-background-color: #23618B;
            }
            QLineEdit:focus, QPlainTextEdit:focus {
                border: 1px solid #45B9F2;
            }
            QPushButton {
                background-color: #192A40;
                border: 1px solid #29415D;
                border-radius: 8px;
                padding: 10px 17px;
                color: #EAF2FF;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #243D5B;
            }
            QPushButton#SaveButton {
                background-color: #147FC0;
                border: 1px solid #2498D7;
                color: white;
            }
            QPushButton#SaveButton:hover {
                background-color: #2299DE;
            }
        """)

        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(25, 23, 25, 23)
        root.setSpacing(15)

        title = QLabel(
            "Edit Email Template"
            if self.template
            else "Create New Email Template"
        )
        title.setStyleSheet("""
            color: #F4F8FF;
            font-size: 22px;
            font-weight: 800;
        """)

        subtitle = QLabel(
            "Update the saved template used for university outreach."
            if self.template
            else "Create a reusable email template for university outreach."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(
            "color: #91A6C0; font-size: 12px; font-weight: 400;"
        )

        root.addWidget(title)
        root.addWidget(subtitle)

        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow
        )

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText(
            "e.g. Semester Exchange Inquiry"
        )

        self.subject_input = QLineEdit()
        self.subject_input.setPlaceholderText(
            "e.g. Inquiry Regarding Semester Exchange Opportunities"
        )

        self.body_input = QPlainTextEdit()
        self.body_input.setPlaceholderText(
            "Write your email message here..."
        )
        self.body_input.setMinimumHeight(245)

        form.addRow("Template Name", self.name_input)
        form.addRow("Email Subject", self.subject_input)
        form.addRow("Email Message", self.body_input)

        root.addLayout(form, 1)

        placeholder_note = QLabel(
            "Personalization placeholder: {{university_name}}\n"
            "Use this exact placeholder wherever the university name "
            "should appear in the email."
        )
        placeholder_note.setWordWrap(True)
        placeholder_note.setStyleSheet("""
            color: #70C8F2;
            background-color: #12263B;
            border: 1px solid #29445F;
            border-radius: 7px;
            padding: 9px 11px;
            font-size: 11px;
        """)
        root.addWidget(placeholder_note)

        if self.template:
            self.name_input.setText(
                str(self.template.get("template_name", ""))
            )
            self.subject_input.setText(
                str(self.template.get("subject", ""))
            )
            self.body_input.setPlainText(
                str(self.template.get("body", ""))
            )

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)

        self.save_button = QPushButton(
            "SAVE CHANGES"
            if self.template
            else "SAVE TEMPLATE"
        )
        self.save_button.setObjectName("SaveButton")
        self.save_button.clicked.connect(
            self._validate_and_accept
        )

        buttons.addWidget(cancel)
        buttons.addWidget(self.save_button)
        root.addLayout(buttons)

    def _validate_and_accept(self):
        if not self.name_input.text().strip():
            self._show_error(
                "Missing Template Name",
                "Enter a name for this email template."
            )
            self.name_input.setFocus()
            return

        if not self.subject_input.text().strip():
            self._show_error(
                "Missing Email Subject",
                "Enter an email subject before saving."
            )
            self.subject_input.setFocus()
            return

        if not self.body_input.toPlainText().strip():
            self._show_error(
                "Missing Email Message",
                "Enter the email message before saving."
            )
            self.body_input.setFocus()
            return

        self.accept()

    def _show_error(self, title, message):
        dialog = GlassNotificationDialog(
            title,
            message,
            "error",
            self
        )
        dialog.exec()

    def get_data(self):
        return {
            "template_name": self.name_input.text().strip(),
            "subject": self.subject_input.text().strip(),
            "body": self.body_input.toPlainText().strip(),
        }


# =============================================================
# EMAIL TEMPLATE PAGE
# =============================================================

class EmailTemplatePage(QWidget):

    templates_changed = Signal()

    def __init__(self, database):
        super().__init__()

        self.database = database

        self.templates = []
        self.filtered_templates = []
        self.selected_ids = set()

        self.current_page = 0
        self.page_size = 8

        self.sort_column = 1
        self.sort_ascending = True

        self._build_ui()
        self.refresh()

        QTimer.singleShot(0, self._update_page_capacity)

    # ---------------------------------------------------------
    # MAIN UI
    # ---------------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 7, 0, 0)
        root.setSpacing(9)

        # SEARCH FIELD
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search templates by name or email subject..."
        )
        self.search_input.setMinimumHeight(39)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.returnPressed.connect(
            self._apply_search
        )

        root.addWidget(self.search_input)

        # SEARCH CONTROLS
        search_toolbar = QHBoxLayout()
        search_toolbar.setSpacing(8)

        self.apply_search_button = QPushButton("Apply")
        self.apply_search_button.setMinimumHeight(36)
        self.apply_search_button.clicked.connect(
            self._apply_search
        )

        self.reset_search_button = QPushButton("Reset")
        self.reset_search_button.setMinimumHeight(36)
        self.reset_search_button.clicked.connect(
            self._reset_search
        )

        search_toolbar.addWidget(self.apply_search_button)
        search_toolbar.addWidget(self.reset_search_button)
        search_toolbar.addStretch()

        root.addLayout(search_toolbar)

        # ACTION BUTTONS
        action_toolbar = QHBoxLayout()
        action_toolbar.setSpacing(8)

        self.edit_button = QPushButton("Edit Selected")
        self.edit_button.setMinimumHeight(35)
        self.edit_button.setEnabled(False)
        self.edit_button.clicked.connect(self.edit_selected)

        self.new_button = QPushButton("+  New Template")
        self.new_button.setObjectName("PrimaryButton")
        self.new_button.setMinimumHeight(35)
        self.new_button.clicked.connect(self.create_template)

        self.delete_button = QPushButton("Delete")
        self.delete_button.setMinimumHeight(35)
        self.delete_button.setStyleSheet("""
            QPushButton {
                background: #713342;
                border: 1px solid #A34C60;
                border-radius: 8px;
                padding: 7px 15px;
                color: #FFFFFF;
                font-size: 11px;
                font-weight: 800;
            }
            QPushButton:hover {
                background: #8B3D51;
                border-color: #C45D73;
            }
        """)
        self.delete_button.clicked.connect(self.delete_templates)

        action_toolbar.addWidget(self.edit_button)
        action_toolbar.addStretch()
        action_toolbar.addWidget(self.new_button)
        action_toolbar.addWidget(self.delete_button)

        root.addLayout(action_toolbar)

        # SAVED EMAIL TEMPLATES PANEL
        self.panel = QFrame()
        self.panel.setObjectName("TemplateDirectoryPanel")
        self.panel.setStyleSheet("""
            QFrame#TemplateDirectoryPanel {
                background-color: #121F32;
                border: 1px solid #263B53;
                border-radius: 11px;
            }
        """)

        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(13, 10, 13, 9)
        panel_layout.setSpacing(6)

        # PANEL HEADING
        heading = QHBoxLayout()
        heading.setSpacing(8)

        self.table_title = QLabel("SAVED EMAIL TEMPLATES")
        self.table_title.setStyleSheet("""
            color: #E5EDF8;
            font-size: 12px;
            font-weight: 900;
            background: transparent;
        """)

        self.total_label = QLabel("TOTAL: 0")
        self.total_label.setStyleSheet("""
            color: #69CEFF;
            font-size: 10px;
            font-weight: 800;
            background: transparent;
        """)

        heading.addWidget(self.table_title)
        heading.addWidget(self.total_label)
        heading.addStretch()

        panel_layout.addLayout(heading)

        # SELECTION TOOLBAR
        selection_toolbar = QHBoxLayout()
        selection_toolbar.setSpacing(8)

        self.select_all_checkbox = QCheckBox("Select Page")
        self.select_all_checkbox.setTristate(True)
        self.select_all_checkbox.setStyleSheet("""
            QCheckBox {
                color: #B7C9DE;
                font-size: 10px;
                font-weight: 700;
                spacing: 6px;
                background: transparent;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
                border: 1px solid #496783;
                border-radius: 3px;
                background: #102137;
            }
            QCheckBox::indicator:checked {
                background: #39A9E8;
                border: 1px solid #68C9FF;
            }
            QCheckBox::indicator:indeterminate {
                background: #247BAA;
                border: 1px solid #68C9FF;
            }
        """)
        self.select_all_checkbox.toggled.connect(
            self._toggle_select_page
        )

        self.selected_count_label = QLabel("0 selected")
        self.selected_count_label.setStyleSheet(
            "color: #91A8C2; font-size: 10px;"
        )

        selection_toolbar.addWidget(self.select_all_checkbox)
        selection_toolbar.addWidget(self.selected_count_label)
        selection_toolbar.addStretch()

        self.visible_label = QLabel("Showing 0 records")
        self.visible_label.setStyleSheet(
            "color: #8FA5BF; font-size: 10px;"
        )
        selection_toolbar.addWidget(self.visible_label)

        panel_layout.addLayout(selection_toolbar)

        # TEMPLATE TABLE
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([
            "",
            "TEMPLATE NAME",
            "EMAIL SUBJECT",
            "DATE ADDED",
            "LAST UPDATED",
        ])

        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setSectionsMovable(False)
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(80)

        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.Fixed
        )
        header.resizeSection(0, 37)

        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            4, QHeaderView.ResizeMode.ResizeToContents
        )

        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(
            TABLE_ROW_HEIGHT
        )

        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(False)
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setFrameShape(QFrame.Shape.NoFrame)

        self.table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.table.setSortingEnabled(False)

        header.sectionClicked.connect(self._on_header_clicked)
        self.table.itemChanged.connect(self._on_table_item_changed)
        self.table.itemSelectionChanged.connect(
            self._update_selection_controls
        )
        self.table.cellDoubleClicked.connect(
            self._on_row_double_clicked
        )

        panel_layout.addWidget(self.table, 1)

        # PAGINATION
        pagination = QHBoxLayout()
        pagination.setSpacing(8)

        self.page_info_label = QLabel("Page 1 of 1")
        self.page_info_label.setStyleSheet("""
            color: #91A7C0;
            font-size: 10px;
            background: transparent;
        """)
        pagination.addWidget(self.page_info_label)
        pagination.addStretch()

        self.previous_button = QPushButton("Previous")
        self.previous_button.setMinimumHeight(28)
        self.previous_button.setEnabled(False)
        self.previous_button.clicked.connect(self.previous_page)

        self.page_number_label = QLabel("1")
        self.page_number_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.page_number_label.setMinimumWidth(28)
        self.page_number_label.setStyleSheet("""
            color: #69CEFF;
            background: transparent;
            font-size: 10px;
            font-weight: 800;
        """)

        self.next_button = QPushButton("Next")
        self.next_button.setMinimumHeight(28)
        self.next_button.setEnabled(False)
        self.next_button.clicked.connect(self.next_page)

        pagination.addWidget(self.previous_button)
        pagination.addWidget(self.page_number_label)
        pagination.addWidget(self.next_button)

        panel_layout.addLayout(pagination)
        root.addWidget(self.panel, 1)

        # GLOBAL STYLING
        self.setStyleSheet("""
            QLineEdit {
                background-color: #14243A;
                border: 1px solid #29415D;
                border-radius: 8px;
                padding: 8px 11px;
                color: #E5EDF8;
                font-size: 11px;
            }
            QLineEdit:focus {
                border: 1px solid #45B9F2;
            }
            QPushButton {
                background-color: #192A40;
                border: 1px solid #29415D;
                border-radius: 7px;
                padding: 7px 12px;
                color: #EAF2FF;
                font-size: 10px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #243D5B;
            }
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
            QPushButton#PrimaryButton:hover {
                background-color: #2299DE;
            }
            QTableWidget {
                background-color: transparent;
                alternate-background-color: transparent;
                color: #DCE7F5;
                border: none;
                gridline-color: transparent;
                selection-background-color: #244663;
                selection-color: #FFFFFF;
                font-size: 10px;
            }
            QTableWidget::item {
                background-color: transparent;
                border: none;
                border-bottom: 1px solid #20344B;
                padding: 3px;
            }
            QTableWidget::item:selected {
                background-color: #244663;
                border: none;
            }
            QHeaderView::section {
                background-color: #172A40;
                color: #AFC2D8;
                border: none;
                border-bottom: 1px solid #304A67;
                padding: 7px 4px;
                font-size: 9px;
                font-weight: 800;
            }
        """)

    # ---------------------------------------------------------
    # RESPONSIVE PAGINATION
    # ---------------------------------------------------------

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self._update_page_capacity)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._update_page_capacity)

    def _update_page_capacity(self):
        if not hasattr(self, "table"):
            return

        available_height = self.table.viewport().height()
        if available_height <= 0:
            return

        new_page_size = max(
            1,
            available_height // TABLE_ROW_HEIGHT
        )

        if new_page_size != self.page_size:
            self.page_size = new_page_size
            self._render_current_page()

    def _get_page_count(self):
        total = len(self.filtered_templates)
        if total == 0:
            return 1

        return (
            total + self.page_size - 1
        ) // self.page_size

    def _render_current_page(self):
        page_count = self._get_page_count()

        self.current_page = max(
            0,
            min(self.current_page, page_count - 1)
        )

        start = self.current_page * self.page_size
        end = start + self.page_size
        page_records = self.filtered_templates[start:end]

        self.table.blockSignals(True)
        self.table.clearSelection()
        self.table.setRowCount(0)

        for template in page_records:
            row = self.table.rowCount()
            self.table.insertRow(row)

            template_id = int(template["id"])

            checkbox_item = QTableWidgetItem()
            checkbox_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsUserCheckable
            )
            checkbox_item.setCheckState(
                Qt.CheckState.Checked
                if template_id in self.selected_ids
                else Qt.CheckState.Unchecked
            )
            checkbox_item.setData(
                Qt.ItemDataRole.UserRole,
                template_id
            )
            checkbox_item.setTextAlignment(
                Qt.AlignmentFlag.AlignCenter
            )
            self.table.setItem(row, 0, checkbox_item)

            values = [
                str(template.get("template_name", "")),
                str(template.get("subject", "")),
                self._format_timestamp(
                    template.get("created_at", "")
                ),
                self._format_timestamp(
                    template.get("updated_at", "")
                ),
            ]

            for column, value in enumerate(values, start=1):
                item = QTableWidgetItem(value)
                item.setData(
                    Qt.ItemDataRole.UserRole,
                    template_id
                )
                item.setFlags(
                    item.flags()
                    & ~Qt.ItemFlag.ItemIsEditable
                )
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )
                item.setToolTip(value)

                if column in (3, 4):
                    item.setForeground(QColor("#9FB2C9"))

                self.table.setItem(row, column, item)

            self.table.setRowHeight(row, TABLE_ROW_HEIGHT)

        self.table.blockSignals(False)

        page_count = self._get_page_count()

        self.previous_button.setEnabled(self.current_page > 0)
        self.next_button.setEnabled(
            self.current_page < page_count - 1
        )

        self.page_number_label.setText(
            str(self.current_page + 1)
        )
        self.page_info_label.setText(
            f"Page {self.current_page + 1} of {page_count}"
        )

        if self.filtered_templates:
            first_record = start + 1
            last_record = min(
                end,
                len(self.filtered_templates)
            )
            self.visible_label.setText(
                f"Showing {first_record}–{last_record} "
                f"of {len(self.filtered_templates)}"
            )
        else:
            self.visible_label.setText("Showing 0 records")

        self._update_selection_controls()

    def next_page(self):
        if self.current_page < self._get_page_count() - 1:
            self.current_page += 1
            self._render_current_page()

    def previous_page(self):
        if self.current_page > 0:
            self.current_page -= 1
            self._render_current_page()

    # ---------------------------------------------------------
    # NOTIFICATIONS
    # ---------------------------------------------------------

    def show_notification(
        self,
        title,
        message,
        notification_type="success"
    ):
        dialog = GlassNotificationDialog(
            title,
            message,
            notification_type,
            self
        )
        dialog.exec()

    # ---------------------------------------------------------
    # DATA REFRESH
    # ---------------------------------------------------------

    def refresh(self):
        try:
            self.templates = list(
                self.database.get_email_templates()
            )
        except Exception as error:
            self.show_notification(
                "Unable to Load Email Templates",
                str(error),
                "error"
            )
            return

        active_ids = {
            int(item["id"])
            for item in self.templates
        }
        self.selected_ids.intersection_update(active_ids)

        self.current_page = 0
        self._apply_search()

        QTimer.singleShot(0, self._update_page_capacity)

    # ---------------------------------------------------------
    # SEARCH
    # ---------------------------------------------------------

    def _apply_search(self):
        query = self.search_input.text().strip().casefold()
        filtered = []

        for template in self.templates:
            name = str(
                template.get("template_name", "")
            )
            subject = str(
                template.get("subject", "")
            )

            searchable = f"{name} {subject}".casefold()

            if query and query not in searchable:
                continue

            filtered.append(template)

        self.filtered_templates = filtered
        self._sort_filtered_records()

        self.current_page = 0
        self._render_current_page()

        # Total is the full saved-template count, not search results.
        self.total_label.setText(
            f"TOTAL: {len(self.templates)}"
        )

    def _reset_search(self):
        self.search_input.clear()
        self._apply_search()

    # ---------------------------------------------------------
    # SORTING
    # ---------------------------------------------------------

    def _on_header_clicked(self, column):
        if column == 0:
            return

        if column == self.sort_column:
            self.sort_ascending = not self.sort_ascending
        else:
            self.sort_column = column
            self.sort_ascending = True

        self._sort_filtered_records()

        self.table.horizontalHeader().setSortIndicator(
            column,
            Qt.SortOrder.AscendingOrder
            if self.sort_ascending
            else Qt.SortOrder.DescendingOrder
        )

        self.current_page = 0
        self._render_current_page()

    def _sort_filtered_records(self):
        def sort_key(template):
            values = {
                1: str(
                    template.get("template_name", "")
                ).casefold(),
                2: str(
                    template.get("subject", "")
                ).casefold(),
                3: str(template.get("created_at", "")),
                4: str(template.get("updated_at", "")),
            }
            return values.get(
                self.sort_column,
                str(template.get("template_name", "")).casefold()
            )

        self.filtered_templates.sort(
            key=sort_key,
            reverse=not self.sort_ascending
        )

    @staticmethod
    def _format_timestamp(value):
        if not value:
            return "—"
        return str(value).replace("T", " ")[:16]

    # ---------------------------------------------------------
    # CHECKBOX SELECTION
    # ---------------------------------------------------------

    def _on_table_item_changed(self, item):
        if item.column() != 0:
            return

        template_id = item.data(
            Qt.ItemDataRole.UserRole
        )
        if template_id is None:
            return

        template_id = int(template_id)

        if item.checkState() == Qt.CheckState.Checked:
            self.selected_ids.add(template_id)
        else:
            self.selected_ids.discard(template_id)

        self._update_selection_controls()

    def _toggle_select_page(self, checked):
        if not hasattr(self, "table"):
            return

        self.table.blockSignals(True)

        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is None:
                continue

            template_id = item.data(
                Qt.ItemDataRole.UserRole
            )
            if template_id is None:
                continue

            template_id = int(template_id)

            if checked:
                self.selected_ids.add(template_id)
                item.setCheckState(Qt.CheckState.Checked)
            else:
                self.selected_ids.discard(template_id)
                item.setCheckState(Qt.CheckState.Unchecked)

        self.table.blockSignals(False)
        self._update_selection_controls()

    def _get_checked_templates(self):
        records = {
            int(item["id"]): item
            for item in self.templates
        }

        return [
            records[template_id]
            for template_id in sorted(self.selected_ids)
            if template_id in records
        ]

    def _update_selection_controls(self):
        if not hasattr(self, "table"):
            return

        active_ids = {
            int(item["id"])
            for item in self.templates
        }
        self.selected_ids.intersection_update(active_ids)

        selected_count = len(self.selected_ids)
        self.selected_count_label.setText(
            f"{selected_count} selected"
        )

        self.edit_button.setEnabled(
            self._selected_template() is not None
        )

        page_ids = set()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is not None:
                value = item.data(Qt.ItemDataRole.UserRole)
                if value is not None:
                    page_ids.add(int(value))

        selected_on_page = len(
            page_ids.intersection(self.selected_ids)
        )

        self.select_all_checkbox.blockSignals(True)

        if not page_ids or selected_on_page == 0:
            self.select_all_checkbox.setCheckState(
                Qt.CheckState.Unchecked
            )
        elif selected_on_page == len(page_ids):
            self.select_all_checkbox.setCheckState(
                Qt.CheckState.Checked
            )
        else:
            self.select_all_checkbox.setCheckState(
                Qt.CheckState.PartiallyChecked
            )

        self.select_all_checkbox.blockSignals(False)

    # ---------------------------------------------------------
    # ROW SELECTION AND EDITING
    # ---------------------------------------------------------

    def _selected_template(self):
        selected_rows = (
            self.table.selectionModel().selectedRows()
        )

        if not selected_rows:
            return None

        row = selected_rows[0].row()
        item = self.table.item(row, 1)

        if item is None:
            return None

        template_id = item.data(
            Qt.ItemDataRole.UserRole
        )
        if template_id is None:
            return None

        for template in self.templates:
            if int(template["id"]) == int(template_id):
                return template

        return None

    def _on_row_double_clicked(self, row, column):
        if column == 0:
            return

        if self._selected_template() is not None:
            self.edit_selected()

    # ---------------------------------------------------------
    # CREATE TEMPLATE
    # ---------------------------------------------------------

    def create_template(self):
        dialog = EmailTemplateDialog(self)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        data = dialog.get_data()

        try:
            self.database.save_email_template(
                data["template_name"],
                data["subject"],
                data["body"]
            )
        except Exception as error:
            self.show_notification(
                "Unable to Save Template",
                str(error),
                "error"
            )
            return

        self.selected_ids.clear()
        self.refresh()
        self.templates_changed.emit()

        self.show_notification(
            "Template Saved",
            f"{data['template_name']} was added to saved email templates.",
            "success"
        )

    # ---------------------------------------------------------
    # EDIT TEMPLATE
    # ---------------------------------------------------------

    def edit_selected(self):
        template = self._selected_template()

        if template is None:
            self._update_selection_controls()
            return

        dialog = EmailTemplateDialog(
            self,
            template=template
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        data = dialog.get_data()

        try:
            self.database.save_email_template(
                data["template_name"],
                data["subject"],
                data["body"],
                template_id=int(template["id"])
            )
        except Exception as error:
            self.show_notification(
                "Unable to Update Template",
                str(error),
                "error"
            )
            return

        self.refresh()
        self.templates_changed.emit()

        self.show_notification(
            "Template Updated",
            f"{data['template_name']} was updated successfully.",
            "success"
        )

    # ---------------------------------------------------------
    # DELETE WORKFLOW
    # ---------------------------------------------------------

    def delete_templates(self):
        if not self.templates:
            self.show_notification(
                "No Saved Templates",
                "There are no email templates available to delete.",
                "error"
            )
            return

        selected = self._get_checked_templates()

        options = DeleteOptionsDialog(
            selected_count=len(selected),
            parent=self
        )

        if options.exec() != QDialog.DialogCode.Accepted:
            return

        if options.choice == "selected":
            if not selected:
                return

            targets = selected
            delete_all = False

        elif options.choice == "all":
            targets = list(self.templates)
            delete_all = True

        else:
            return

        confirmation = DeleteConfirmationDialog(
            targets,
            delete_all=delete_all,
            parent=self
        )

        if confirmation.exec() != QDialog.DialogCode.Accepted:
            return

        if not confirmation.confirmed:
            return

        target_ids = [
            int(item["id"])
            for item in targets
        ]

        try:
            deleted = self.database.delete_email_templates(
                target_ids
            )
        except Exception as error:
            self.show_notification(
                "Deletion Failed",
                str(error),
                "error"
            )
            return

        if not deleted:
            self.show_notification(
                "No Templates Deleted",
                "The selected templates may already have been deleted.",
                "error"
            )
            self.refresh()
            return

        self.selected_ids.clear()
        self.refresh()
        self.templates_changed.emit()

        deleted_count = len(deleted)

        if deleted_count == 1:
            name = deleted[0].get(
                "template_name",
                "The template"
            )
            title = "Template Deleted"
            message = (
                f"{name} was permanently deleted from saved "
                "email templates."
            )
        else:
            title = "Templates Deleted"
            message = (
                f"{deleted_count} email templates were permanently "
                "deleted from saved email templates."
            )

        self.show_notification(
            title,
            message,
            "success"
        )

    # ---------------------------------------------------------
    # LEGACY MAIN-WINDOW CALLBACK COMPATIBILITY
    # ---------------------------------------------------------

    def _load_universities(self):
        """
        Kept temporarily for compatibility with the existing
        MainWindow callback. Email templates no longer depend
        on university preview data.
        """
        return None

    def update_preview(self):
        """
        Kept temporarily for compatibility with the existing
        MainWindow callback. The separate preview was removed.
        """
        return None
