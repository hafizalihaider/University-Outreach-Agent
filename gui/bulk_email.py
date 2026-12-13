
from datetime import datetime
import inspect
import re

from gui.icons import make_icon
from PySide6.QtCore import Qt, QThread, Signal, QSize
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QLineEdit,
    QPlainTextEdit,
    QComboBox,
    QListWidget,
    QListWidgetItem,
    QCheckBox,
    QProgressBar,
    QDialog,
    QAbstractItemView,
    QScrollArea,
    QStackedWidget,
    QButtonGroup,
    QSizePolicy,
)

from gui.app_dialogs import (
    AppDialogBase,
    AppNotificationDialog as BulkNotification,
    AppConfirmationDialog as DecisionDialog,
)
from services.ollama_client import OllamaClient
from services.gmail_worker import GmailWorker


# =============================================================
# SHARED STYLING
# =============================================================

PANEL_STYLE = """
QFrame#BulkPanel {
    background-color: #121F32;
    border: 1px solid #263B53;
    border-radius: 11px;
}
"""

INPUT_STYLE = """
QLineEdit, QPlainTextEdit, QComboBox {
    background-color: #14243A;
    border: 1px solid #29415D;
    border-radius: 7px;
    padding: 8px 10px;
    color: #E5EDF8;
    font-size: 11px;
    selection-background-color: #23618B;
}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
    border: 1px solid #45B9F2;
}
QComboBox QAbstractItemView {
    background-color: #14243A;
    color: #E5EDF8;
    selection-background-color: #24577D;
    border: 1px solid #36516D;
}
QListWidget {
    background-color: #0F1B2B;
    border: 1px solid #2B4563;
    border-radius: 7px;
    color: #DCE7F5;
    font-size: 10px;
    padding: 4px;
}
QListWidget::item {
    padding: 7px 5px;
    border-bottom: 1px solid #20344B;
}
QListWidget::item:selected {
    background-color: #244663;
}
QScrollBar:vertical {
    background: #101D2D;
    width: 9px;
    margin: 2px;
    border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #365572;
    min-height: 24px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover { background: #4A789C; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
"""

BUTTON_STYLE = """
QPushButton {
    background-color: #192A40;
    border: 1px solid #29415D;
    border-radius: 7px;
    padding: 8px 13px;
    color: #EAF2FF;
    font-size: 10px;
    font-weight: 800;
}
QPushButton:hover { background-color: #243D5B; }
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
QPushButton#PrimaryButton:hover { background-color: #2299DE; }
QPushButton#AIButton {
    background-color: #173B59;
    border: 1px solid #347CA9;
    color: #DDF3FF;
}
QPushButton#AIButton:hover {
    background-color: #205276;
    border-color: #55C5FF;
}
"""

LABEL_STYLE = "color: #AFC2D8; font-size: 10px; font-weight: 800;"


def make_panel(title, subtitle=None):
    panel = QFrame()
    panel.setObjectName("BulkPanel")
    panel.setStyleSheet(PANEL_STYLE)

    layout = QVBoxLayout(panel)
    layout.setContentsMargins(15, 14, 15, 14)
    layout.setSpacing(10)

    heading = QLabel(title)
    heading.setStyleSheet(
        "color: #E5EDF8; font-size: 12px; font-weight: 900; background: transparent;"
    )
    layout.addWidget(heading)

    if subtitle:
        description = QLabel(subtitle)
        description.setWordWrap(True)
        description.setStyleSheet(
            "color: #91A8C2; font-size: 10px; background: transparent;"
        )
        layout.addWidget(description)

    return panel, layout


# =============================================================
# APP-STYLED DIALOGS
# =============================================================

class UniversitySelectionDialog(AppDialogBase):
    """Recipient picker opened after the user clicks Save to Draft."""

    def __init__(self, universities, parent=None):
        super().__init__(parent, width=650)

        self.universities = list(universities)

        self.setMinimumSize(590, 570)
        self.resize(650, 620)

        self.content.setContentsMargins(20, 18, 20, 18)
        self.content.setSpacing(11)
        self.setStyleSheet("""
            QLabel { color: #DCE7F5; font-size: 11px; }
            QLineEdit {
                background-color: #14243A; border: 1px solid #29415D;
                border-radius: 7px; padding: 9px; color: #E5EDF8; font-size: 11px;
            }
            QListWidget {
                background-color: #0F1B2B; border: 1px solid #2B4563;
                border-radius: 7px; color: #DCE7F5; font-size: 11px; padding: 4px;
            }
            QListWidget::item { padding: 9px 6px; border-bottom: 1px solid #20344B; }
            QPushButton {
                background-color: #192A40; border: 1px solid #29415D;
                border-radius: 7px; padding: 8px 14px; color: #EAF2FF; font-weight: 800;
            }
            QPushButton#PrimaryButton { background-color: #147FC0; border-color: #2498D7; color: white; }
            QCheckBox { color: #B7C9DE; font-size: 10px; spacing: 6px; }
        """)

        root = self.content

        title = QLabel("SELECT UNIVERSITIES")
        title.setStyleSheet("color: #F1F6FF; font-size: 16px; font-weight: 900;")

        subtitle = QLabel(
            "Choose the recipients. Each selected university receives an individual email draft."
        )
        subtitle.setWordWrap(True)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search universities by name, country, or email..."
        )
        self.search_input.textChanged.connect(self._filter_items)

        toolbar = QHBoxLayout()

        self.available_label = QLabel(
            f"{len(self.universities)} active universities available"
        )
        self.available_label.setStyleSheet("color: #91A8C2; font-size: 10px;")

        self.select_all_checkbox = QCheckBox("Select all")
        self.select_all_checkbox.setTristate(True)
        self.select_all_checkbox.stateChanged.connect(self._toggle_all)

        toolbar.addWidget(self.available_label)
        toolbar.addStretch()
        toolbar.addWidget(self.select_all_checkbox)

        self.university_list = QListWidget()
        self.university_list.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection
        )
        self.university_list.itemChanged.connect(self._update_count)

        for university in self.universities:
            name = str(university.get("university_name", "Unnamed university"))
            country = str(university.get("country", ""))
            email = str(university.get("email", ""))

            item = QListWidgetItem(f"{name}   |   {country}\n{email}")
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            item.setData(Qt.ItemDataRole.UserRole, int(university["id"]))
            item.setData(
                Qt.ItemDataRole.UserRole + 1,
                f"{name} {country} {email}".lower(),
            )
            item.setToolTip(f"{name}\n{country}\n{email}")
            self.university_list.addItem(item)

        self.selected_label = QLabel("0 universities selected")
        self.selected_label.setStyleSheet(
            "color: #63C9FF; font-size: 11px; font-weight: 800;"
        )

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("CANCEL")
        create = QPushButton("CREATE EMAIL DRAFTS")
        create.setObjectName("PrimaryButton")

        cancel.clicked.connect(self.reject)
        create.clicked.connect(self._accept_if_selected)

        buttons.addWidget(cancel)
        buttons.addWidget(create)

        root.addWidget(title)
        root.addWidget(subtitle)
        root.addWidget(self.search_input)
        root.addLayout(toolbar)
        root.addWidget(self.university_list, 1)
        root.addWidget(self.selected_label)
        root.addLayout(buttons)

        if not self.universities:
            self.university_list.addItem(
                "No active universities are currently available."
            )
            self.university_list.setEnabled(False)
            self.select_all_checkbox.setEnabled(False)

    def _filter_items(self, text):
        query = text.strip().lower()

        for index in range(self.university_list.count()):
            item = self.university_list.item(index)
            searchable = (
                item.data(Qt.ItemDataRole.UserRole + 1)
                or item.text().lower()
            )
            item.setHidden(query not in searchable)

    def _toggle_all(self, state):
        if state == Qt.CheckState.PartiallyChecked.value:
            return

        check_state = (
            Qt.CheckState.Checked
            if state == Qt.CheckState.Checked.value
            else Qt.CheckState.Unchecked
        )

        self.university_list.blockSignals(True)

        for index in range(self.university_list.count()):
            item = self.university_list.item(index)
            if not item.isHidden():
                item.setCheckState(check_state)

        self.university_list.blockSignals(False)
        self._update_count()

    def _update_count(self, *_):
        total = self.university_list.count()

        selected = sum(
            1
            for index in range(total)
            if self.university_list.item(index).checkState()
            == Qt.CheckState.Checked
        )

        self.selected_label.setText(
            f"{selected} universities selected"
        )

        self.select_all_checkbox.blockSignals(True)

        if selected == 0:
            state = Qt.CheckState.Unchecked
        elif selected == total:
            state = Qt.CheckState.Checked
        else:
            state = Qt.CheckState.PartiallyChecked

        self.select_all_checkbox.setCheckState(state)
        self.select_all_checkbox.blockSignals(False)

    def _accept_if_selected(self):
        if not self.get_selected_universities():
            BulkNotification(
                "No Universities Selected",
                "Select at least one university before creating email drafts.",
                True,
                self,
            ).exec()
            return

        self.accept()

    def get_selected_universities(self):
        selected_ids = {
            int(self.university_list.item(index).data(
                Qt.ItemDataRole.UserRole
            ))
            for index in range(self.university_list.count())
            if self.university_list.item(index).checkState()
            == Qt.CheckState.Checked
        }

        return [
            university
            for university in self.universities
            if int(university["id"]) in selected_ids
        ]


class TemplateReviewDialog(AppDialogBase):
    """Review AI-generalized content before saving a reusable template."""

    def __init__(
        self,
        subject,
        body,
        default_name="Reusable Email Template",
        allow_rename=True,
        parent=None,
    ):
        super().__init__(parent, width=680)

        self.setMinimumSize(650, 620)

        self.content.setContentsMargins(22, 20, 22, 20)
        self.content.setSpacing(10)

        self.setStyleSheet("""
            QDialog { background-color: #0E1929; color: #E5EDF8; }
            QLabel { color: #C5D3E4; font-size: 11px; font-weight: 700; }
            QLineEdit, QPlainTextEdit {
                background-color: #14243A; border: 1px solid #2B4563;
                border-radius: 7px; padding: 9px; color: #F2F7FF; font-size: 11px;
            }
            QLineEdit:focus, QPlainTextEdit:focus { border: 1px solid #45B9F2; }
            QPushButton {
                background-color: #192A40; border: 1px solid #29415D;
                border-radius: 7px; padding: 9px 15px; color: #EAF2FF; font-weight: 800;
            }
            QPushButton#SaveButton { background-color: #147FC0; border-color: #2498D7; color: white; }
        """)

        root = self.content

        title = QLabel("REVIEW GENERALIZED TEMPLATE")
        title.setStyleSheet(
            "color: #F4F8FF; font-size: 16px; font-weight: 900;"
        )

        note = QLabel(
            "AI has replaced institution-specific details with placeholders. "
            "Check the generalized content before saving."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #91A8C2; font-size: 10px;")

        self.name_label = QLabel("TEMPLATE NAME")
        self.name_input = QLineEdit(default_name)
        self.name_input.setPlaceholderText(
            "e.g. Semester Exchange Inquiry"
        )
        self.name_label.setVisible(allow_rename)
        self.name_input.setVisible(allow_rename)

        subject_label = QLabel("GENERALIZED SUBJECT")
        self.subject_input = QLineEdit(subject)

        body_label = QLabel("GENERALIZED MESSAGE")
        self.body_input = QPlainTextEdit()
        self.body_input.setPlainText(body)
        self.body_input.setMinimumHeight(250)

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("CANCEL")
        save = QPushButton("SAVE TEMPLATE")
        save.setObjectName("SaveButton")

        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._accept_if_valid)

        buttons.addWidget(cancel)
        buttons.addWidget(save)

        root.addWidget(title)
        root.addWidget(note)
        root.addWidget(self.name_label)
        root.addWidget(self.name_input)
        root.addWidget(subject_label)
        root.addWidget(self.subject_input)
        root.addWidget(body_label)
        root.addWidget(self.body_input, 1)
        root.addLayout(buttons)

    def _accept_if_valid(self):
        if (
            (self.name_input.isVisible() and not self.name_input.text().strip())
            or not self.subject_input.text().strip()
            or not self.body_input.toPlainText().strip()
        ):
            BulkNotification(
                "Template Details Required",
                "Enter a template name, subject, and message before saving.",
                True,
                self,
            ).exec()
            return

        self.accept()

    def get_data(self):
        return {
            "template_name": self.name_input.text().strip(),
            "subject": self.subject_input.text().strip(),
            "body": self.body_input.toPlainText().strip(),
        }


# =============================================================
# BACKGROUND WORKERS
# =============================================================

class ModelDiscoveryWorker(QThread):
    completed = Signal(list)
    failed = Signal(str)

    def run(self):
        try:
            client = OllamaClient()
            self.completed.emit(client.get_available_generation_models())
        except Exception as error:
            self.failed.emit(str(error))


class ModelLoadWorker(QThread):
    completed = Signal(str, dict)
    failed = Signal(str, str)

    def __init__(self, model_name, parent=None):
        super().__init__(parent)
        self.model_name = model_name

    def run(self):
        try:
            client = OllamaClient(model=self.model_name)
            result = client.load_model()
            self.completed.emit(self.model_name, result)
        except Exception as error:
            self.failed.emit(self.model_name, str(error))


class AIEmailWriterWorker(QThread):
    completed = Signal(dict)
    failed = Signal(str)

    def __init__(self, instructions, model_name, parent=None):
        super().__init__(parent)
        self.instructions = instructions
        self.model_name = model_name

    def run(self):
        try:
            client = OllamaClient(model=self.model_name)
            client.ensure_model_loaded()
            self.completed.emit(client.write_email(self.instructions))
        except Exception as error:
            self.failed.emit(str(error))


class EmailImprovementWorker(QThread):
    completed = Signal(dict)
    failed = Signal(str)

    def __init__(self, subject, body, model_name, parent=None):
        super().__init__(parent)
        self.subject = subject
        self.body = body
        self.model_name = model_name

    def run(self):
        try:
            client = OllamaClient(model=self.model_name)
            client.ensure_model_loaded()
            self.completed.emit(client.improve_email(self.subject, self.body))
        except Exception as error:
            self.failed.emit(str(error))


class TemplateGeneralizationWorker(QThread):
    completed = Signal(dict)
    failed = Signal(str)

    def __init__(self, subject, body, model_name, parent=None):
        super().__init__(parent)
        self.subject = subject
        self.body = body
        self.model_name = model_name

    def run(self):
        try:
            client = OllamaClient(model=self.model_name)
            client.ensure_model_loaded()
            self.completed.emit(
                client.generalize_email(self.subject, self.body)
            )
        except Exception as error:
            self.failed.emit(str(error))


class EmailGenerationWorker(QThread):
    progress = Signal(int, int, str)
    draft_generated = Signal(dict, dict)
    completed = Signal(list)

    def __init__(
        self,
        universities,
        master_subject,
        master_body,
        model_name,
        parent=None,
    ):
        super().__init__(parent)
        self.universities = universities
        self.master_subject = master_subject
        self.master_body = master_body
        self.model_name = model_name

    def run(self):
        failures = []

        try:
            client = OllamaClient(model=self.model_name)
            client.ensure_model_loaded()
        except Exception as error:
            self.completed.emit([
                {"university": "Ollama", "error": str(error)}
            ])
            return

        total = len(self.universities)

        for index, university in enumerate(
            self.universities,
            start=1,
        ):
            name = str(
                university.get("university_name", "Unknown university")
            )

            self.progress.emit(
                index,
                total,
                f"Personalizing for {name}...",
            )

            try:
                personalized = client.personalize_email(
                    master_subject=self.master_subject,
                    master_body=self.master_body,
                    university_name=name,
                    country=university.get("country", ""),
                )

                self.draft_generated.emit(university, personalized)

            except Exception as error:
                failures.append({
                    "university": name,
                    "error": str(error),
                })

        self.completed.emit(failures)


# =============================================================
# BULK EMAIL PAGE
# =============================================================

class BulkEmail(QWidget):
    drafts_created = Signal(int)

    def __init__(self, database):
        super().__init__()

        self.database = database
        self.templates = []
        self.universities = []

        self.model_worker = None
        self.model_load_worker = None
        self._loading_model_name = None
        self._pending_model_name = None
        self._loaded_model_name = None
        self._failed_model_name = None

        self._active_mode = "template"
        self._composer_mode_state = {
            "template": None,
            "manual": None,
        }

        self.writer_worker = None
        self.improvement_worker = None
        self.generation_worker = None
        self.generalization_worker = None

        self._loading_template = False
        self._composer_template_id = None
        self._composer_template_name = None
        self._composer_template_snapshot = None

        self._generation_context = None
        self._generation_failures = []
        self._storage_failures = []
        self._saved_draft_count = 0
        self._pending_generalization = None

        # Gmail synchronization state.
        self.gmail_workers = {}
        self._gmail_worker_info = {}
        self._gmail_pending_count = 0
        self._gmail_synced_count = 0
        self._gmail_failures = []

        self._generation_worker_finished = False
        self._generation_finalized = False

        self.current_campaign_id = None

        self._build_ui()

        self.ai_subject_input.textChanged.connect(
            self._update_ai_controls_enabled
        )
        self.ai_body_input.textChanged.connect(
            self._update_ai_controls_enabled
        )

        self.refresh()

    # ---------------------------------------------------------
    # MAIN LAYOUT
    # ---------------------------------------------------------

    def _build_ui(self):
        self.setStyleSheet(INPUT_STYLE + BUTTON_STYLE)

        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 6, 0, 0)
        page_layout.setSpacing(8)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.scroll_area.setStyleSheet(
            "QScrollArea { background: transparent; }"
        )

        content = QWidget()
        content.setStyleSheet("background: transparent;")

        outer = QVBoxLayout(content)
        outer.setContentsMargins(0, 0, 4, 8)
        outer.setSpacing(10)

        workspace, workspace_layout = make_panel(
            "BULK EMAIL WORKSPACE",
            "Choose one creation method. Only the controls for the active method are shown.",
        )
        workspace.setMinimumHeight(650)

        # AI model selector.
        model_header = QHBoxLayout()

        model_title = QLabel("AI MODEL")
        model_title.setStyleSheet(LABEL_STYLE)

        self.model_combo = QComboBox()
        self._style_combo_popup(self.model_combo)
        self.model_combo.setMinimumHeight(36)
        self.model_combo.setMinimumWidth(180)
        self.model_combo.currentTextChanged.connect(
            self._on_model_selected
        )

        self.refresh_models_button = QPushButton("REFRESH MODELS")
        self.refresh_models_button.setIcon(
            make_icon("refresh-cw", "#65CFFF", 16)
        )
        self.refresh_models_button.setIconSize(QSize(16, 16))
        self.refresh_models_button.setMinimumHeight(36)
        self.refresh_models_button.clicked.connect(
            self.refresh_models
        )

        model_header.addWidget(model_title)
        model_header.addWidget(self.model_combo, 1)
        model_header.addWidget(self.refresh_models_button)

        self.model_status_label = QLabel(
            "Discovering installed Ollama models..."
        )
        self.model_status_label.setWordWrap(True)
        self.model_status_label.setStyleSheet(
            "color: #91A8C2; font-size: 9px;"
        )

        self.activity_progress = QProgressBar()
        self.activity_progress.setObjectName("AIActivityProgress")
        self.activity_progress.setTextVisible(False)
        self.activity_progress.setFixedHeight(5)
        self.activity_progress.setRange(0, 0)
        self.activity_progress.hide()

        workspace_layout.addLayout(model_header)
        workspace_layout.addWidget(self.model_status_label)
        workspace_layout.addWidget(self.activity_progress)

        # Creation method buttons.
        mode_heading = QLabel("SELECT EMAIL CREATION METHOD")
        mode_heading.setStyleSheet(LABEL_STYLE)
        workspace_layout.addWidget(mode_heading)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(12)

        self.mode_button_group = QButtonGroup(self)
        self.mode_button_group.setExclusive(True)

        self.template_mode_button = QPushButton()
        self.manual_mode_button = QPushButton()
        self.ai_mode_button = QPushButton()

        mode_config = {
            "template": (
                self.template_mode_button,
                "SELECT FROM TEMPLATE",
                "file-text",
                "#65CFFF",
            ),
            "manual": (
                self.manual_mode_button,
                "WRITE BY MYSELF",
                "pen-line",
                "#B69AFF",
            ),
            "ai": (
                self.ai_mode_button,
                "WRITE BY AI",
                "sparkles",
                "#63D7A7",
            ),
        }

        self.mode_buttons = {}

        for mode, (button, label, icon_name, icon_color) in mode_config.items():
            button.setText(label)
            button.setIcon(
                make_icon(icon_name, icon_color, 20)
            )
            button.setIconSize(QSize(20, 20))
            button.setCheckable(True)
            button.setMinimumHeight(58)
            button.setMinimumWidth(0)
            button.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed,
            )
            button.setObjectName("ModeButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)

            button.setStyleSheet("""
                QPushButton#ModeButton {
                    text-align: center;
                    padding: 10px 14px;
                    background-color: #16263B;
                    border: 1px solid #2B4563;
                    border-radius: 9px;
                    color: #B9C9DB;
                    font-size: 11px;
                    font-weight: 800;
                }
                QPushButton#ModeButton:hover {
                    background-color: #203B56;
                    border-color: #4384AC;
                }
                QPushButton#ModeButton:checked {
                    background-color: #173B59;
                    border: 1px solid #55C5FF;
                    color: #EAF7FF;
                }
                QPushButton#ModeButton:disabled {
                    color: #66788E;
                    background-color: #111D2D;
                    border-color: #24364B;
                }
            """)

            self.mode_button_group.addButton(button)
            self.mode_buttons[mode] = button
            mode_row.addWidget(button, 1)

        self.template_mode_button.clicked.connect(
            lambda: self.set_creation_mode("template")
        )
        self.manual_mode_button.clicked.connect(
            lambda: self.set_creation_mode("manual")
        )
        self.ai_mode_button.clicked.connect(
            lambda: self.set_creation_mode("ai")
        )

        self.template_mode_button.setChecked(True)
        workspace_layout.addLayout(mode_row)

        # Mode stack.
        self.mode_stack = QStackedWidget()
        self.mode_stack.setMinimumHeight(475)

        # Template/manual composer.
        self.composer_page = QWidget()

        composer_layout = QVBoxLayout(self.composer_page)
        composer_layout.setContentsMargins(0, 8, 0, 0)
        composer_layout.setSpacing(9)

        self.template_selector_widget = QWidget()

        template_selector_layout = QVBoxLayout(
            self.template_selector_widget
        )
        template_selector_layout.setContentsMargins(0, 0, 0, 0)
        template_selector_layout.setSpacing(6)

        template_label = QLabel("EMAIL TEMPLATE")
        template_label.setStyleSheet(LABEL_STYLE)

        template_row = QHBoxLayout()

        self.template_combo = QComboBox()
        self._style_combo_popup(self.template_combo)
        self.template_combo.setMinimumHeight(36)
        self.template_combo.currentIndexChanged.connect(
            self._on_template_selected
        )

        self.refresh_templates_button = QPushButton(
            "REFRESH TEMPLATES"
        )
        self.refresh_templates_button.setIcon(
            make_icon("refresh-cw", "#65CFFF", 16)
        )
        self.refresh_templates_button.setIconSize(QSize(16, 16))
        self.refresh_templates_button.setMinimumHeight(36)
        self.refresh_templates_button.clicked.connect(
            self.load_templates
        )

        template_row.addWidget(self.template_combo, 1)
        template_row.addWidget(self.refresh_templates_button)

        template_selector_layout.addWidget(template_label)
        template_selector_layout.addLayout(template_row)

        composer_layout.addWidget(self.template_selector_widget)

        subject_label = QLabel("EMAIL SUBJECT")
        subject_label.setStyleSheet(LABEL_STYLE)

        self.subject_input = QLineEdit()
        self.subject_input.setMinimumHeight(37)
        self.subject_input.setPlaceholderText(
            "Write your email subject..."
        )

        message_label = QLabel("EMAIL MESSAGE")
        message_label.setStyleSheet(LABEL_STYLE)

        self.body_input = QPlainTextEdit()
        self.body_input.setPlaceholderText(
            "Write your email message here..."
        )
        self.body_input.setMinimumHeight(260)
        self.body_input.setTabChangesFocus(True)

        self.composer_source_label = QLabel(
            "Source: Select a saved template"
        )
        self.composer_source_label.setStyleSheet(
            "color: #829AB4; font-size: 9px;"
        )

        composer_layout.addWidget(subject_label)
        composer_layout.addWidget(self.subject_input)
        composer_layout.addWidget(message_label)
        composer_layout.addWidget(self.body_input, 1)
        composer_layout.addWidget(self.composer_source_label)

        # Composer actions.
        self.improve_button = QPushButton("IMPROVE WITH AI")
        self.improve_button.setObjectName("AIButton")
        self.improve_button.setIcon(
            make_icon("sparkles", "#65CFFF", 17)
        )
        self.improve_button.setIconSize(QSize(17, 17))
        self.improve_button.setMinimumHeight(42)
        self.improve_button.clicked.connect(
            self.improve_composer_email
        )

        self.composer_save_button = QPushButton("SAVE TO DRAFT")
        self.composer_save_button.setObjectName("PrimaryButton")
        self.composer_save_button.setIcon(
            make_icon("save", "#FFFFFF", 17)
        )
        self.composer_save_button.setIconSize(QSize(17, 17))
        self.composer_save_button.setMinimumHeight(42)
        self.composer_save_button.clicked.connect(
            lambda: self.begin_draft_flow("composer")
        )

        composer_action_row = QHBoxLayout()
        composer_action_row.setSpacing(10)
        composer_action_row.addWidget(self.improve_button)
        composer_action_row.addStretch()
        composer_action_row.addWidget(self.composer_save_button)

        self.composer_status_label = QLabel(
            "Select a template or write your own email."
        )
        self.composer_status_label.setWordWrap(True)
        self.composer_status_label.setStyleSheet(
            "color: #829AB4; font-size: 9px;"
        )

        composer_layout.addLayout(composer_action_row)
        composer_layout.addWidget(self.composer_status_label)

        # AI writing page.
        self.ai_page = QWidget()

        ai_layout = QVBoxLayout(self.ai_page)
        ai_layout.setContentsMargins(0, 8, 0, 0)
        ai_layout.setSpacing(9)

        prompt_label = QLabel("EMAIL INSTRUCTIONS")
        prompt_label.setStyleSheet(LABEL_STYLE)

        self.ai_prompt_input = QPlainTextEdit()
        self.ai_prompt_input.setPlaceholderText(
            "Describe the purpose, recipient, key information, and tone. "
            "Example: Write a formal inquiry to an international office "
            "about undergraduate semester-exchange opportunities."
        )
        self.ai_prompt_input.setMinimumHeight(105)
        self.ai_prompt_input.setMaximumHeight(150)

        self.generate_ai_button = QPushButton("GENERATE EMAIL")
        self.generate_ai_button.setObjectName("AIButton")
        self.generate_ai_button.setIcon(
            make_icon("wand-sparkles", "#65CFFF", 17)
        )
        self.generate_ai_button.setIconSize(QSize(17, 17))
        self.generate_ai_button.setMinimumHeight(42)
        self.generate_ai_button.clicked.connect(
            self.generate_email_from_prompt
        )

        generated_label = QLabel(
            "GENERATED EMAIL — REVIEW AND EDIT"
        )
        generated_label.setStyleSheet(LABEL_STYLE)

        self.ai_subject_input = QLineEdit()
        self.ai_subject_input.setPlaceholderText(
            "Generated email subject appears here..."
        )
        self.ai_subject_input.setMinimumHeight(37)

        self.ai_body_input = QPlainTextEdit()
        self.ai_body_input.setPlaceholderText(
            "Generated email message appears here..."
        )
        self.ai_body_input.setMinimumHeight(185)
        self.ai_body_input.setTabChangesFocus(True)

        self.ai_save_button = QPushButton("SAVE TO DRAFT")
        self.ai_save_button.setObjectName("PrimaryButton")
        self.ai_save_button.setIcon(
            make_icon("save", "#FFFFFF", 17)
        )
        self.ai_save_button.setIconSize(QSize(17, 17))
        self.ai_save_button.setMinimumHeight(42)
        self.ai_save_button.setEnabled(False)
        self.ai_save_button.clicked.connect(
            lambda: self.begin_draft_flow("ai")
        )

        ai_action_row = QHBoxLayout()
        ai_action_row.addStretch()
        ai_action_row.addWidget(self.ai_save_button)

        self.ai_status_label = QLabel(
            "Enter instructions to generate an email."
        )
        self.ai_status_label.setWordWrap(True)
        self.ai_status_label.setStyleSheet(
            "color: #829AB4; font-size: 9px;"
        )

        ai_layout.addWidget(prompt_label)
        ai_layout.addWidget(self.ai_prompt_input)
        ai_layout.addWidget(self.generate_ai_button)
        ai_layout.addWidget(generated_label)
        ai_layout.addWidget(self.ai_subject_input)
        ai_layout.addWidget(self.ai_body_input, 1)
        ai_layout.addLayout(ai_action_row)
        ai_layout.addWidget(self.ai_status_label)

        # Assemble pages.
        self.mode_stack.addWidget(self.composer_page)
        self.mode_stack.addWidget(self.ai_page)

        workspace_layout.addWidget(self.mode_stack, 1)
        outer.addWidget(workspace, 1)

        self.scroll_area.setWidget(content)
        page_layout.addWidget(self.scroll_area)

        self.setMinimumWidth(0)

        self.setStyleSheet(
            self.styleSheet()
            + """
            QComboBox QAbstractItemView {
                background-color: #142B45;
                color: #E5EDF8;
                border: 1px solid #3679A6;
                selection-background-color: #23618B;
                selection-color: white;
                outline: none;
                padding: 4px;
            }
            QComboBox QAbstractItemView::item {
                min-height: 27px;
                padding: 5px 9px;
            }
            QComboBox QAbstractItemView::item:hover {
                background-color: #1C496B;
                color: white;
            }
            """
        )

    # ---------------------------------------------------------
    # CREATION MODE
    # ---------------------------------------------------------

    def set_creation_mode(self, mode):
        if mode not in self.mode_buttons:
            return

        if self._any_workflow_running():
            return

        previous_mode = self._active_mode

        if previous_mode in ("template", "manual"):
            self._composer_mode_state[previous_mode] = {
                "subject": self.subject_input.text(),
                "body": self.body_input.toPlainText(),
                "template_id": self._composer_template_id,
                "template_name": self._composer_template_name,
                "snapshot": (
                    dict(self._composer_template_snapshot)
                    if self._composer_template_snapshot
                    else None
                ),
                "template_index": self.template_combo.currentIndex(),
            }

        self._active_mode = mode

        self.mode_stack.setCurrentWidget(
            self.ai_page if mode == "ai" else self.composer_page
        )
        self.mode_buttons[mode].setChecked(True)

        if mode == "template":
            self.template_selector_widget.setVisible(True)

            state = self._composer_mode_state.get("template")

            if state:
                self._restore_composer_state(state)

            elif self.template_combo.currentIndex() > 0:
                self._on_template_selected(
                    self.template_combo.currentIndex()
                )

            else:
                self._composer_template_id = None
                self._composer_template_name = None
                self._composer_template_snapshot = None
                self.subject_input.clear()
                self.body_input.clear()
                self.composer_source_label.setText(
                    "Source: Select a saved template"
                )
                self.composer_status_label.setText(
                    "Choose a saved template to load its subject and message."
                )

        elif mode == "manual":
            self.template_selector_widget.setVisible(False)

            state = self._composer_mode_state.get("manual")

            if state:
                self._restore_composer_state(state)

            else:
                self._composer_template_id = None
                self._composer_template_name = None
                self._composer_template_snapshot = None
                self.subject_input.clear()
                self.body_input.clear()
                self.composer_source_label.setText(
                    "Source: Manually written email"
                )
                self.composer_status_label.setText(
                    "Write your subject and message, improve with AI, then save to draft."
                )

        else:
            self.template_selector_widget.setVisible(False)

        self._update_ai_controls_enabled()

    def _restore_composer_state(self, state):
        self._composer_template_id = state.get("template_id")
        self._composer_template_name = state.get("template_name")

        snapshot = state.get("snapshot")
        self._composer_template_snapshot = (
            dict(snapshot) if snapshot else None
        )

        self.subject_input.setText(state.get("subject", ""))
        self.body_input.setPlainText(state.get("body", ""))

        if self._active_mode == "template":
            index = self.template_combo.findData(
                self._composer_template_id
            )

            if index >= 0:
                self.template_combo.blockSignals(True)
                self.template_combo.setCurrentIndex(index)
                self.template_combo.blockSignals(False)

            self.composer_source_label.setText(
                f"Source: Template — {self._composer_template_name}"
                if self._composer_template_name
                else "Source: Select a saved template"
            )

        else:
            self.composer_source_label.setText(
                "Source: Manually written email"
            )

    def start_manual_email(self):
        self.set_creation_mode("manual")

    # ---------------------------------------------------------
    # PAGE REFRESH AND TEMPLATE LOADING
    # ---------------------------------------------------------

    def refresh(self):
        self.load_templates()
        self.refresh_models()

    def load_templates(self):
        try:
            self.templates = self.database.get_email_templates()
        except Exception as error:
            self.notify("Unable to Load Templates", str(error), True)
            return

        previous_id = self._composer_template_id

        self._loading_template = True
        self.template_combo.blockSignals(True)
        self.template_combo.clear()
        self.template_combo.addItem(
            "Choose a saved template...",
            None,
        )

        for template in self.templates:
            self.template_combo.addItem(
                str(template.get("template_name", "Untitled Template")),
                int(template["id"]),
            )

        if previous_id is not None:
            index = self.template_combo.findData(previous_id)
            if index >= 0:
                self.template_combo.setCurrentIndex(index)

        self.template_combo.blockSignals(False)
        self._loading_template = False

    def _on_template_selected(self, index):
        if self._loading_template or index < 0:
            return

        template_id = self.template_combo.itemData(index)

        if template_id is None:
            if self._active_mode == "template":
                self._composer_template_id = None
                self._composer_template_name = None
                self._composer_template_snapshot = None

                self.subject_input.clear()
                self.body_input.clear()

                self.composer_source_label.setText(
                    "Source: Select a saved template"
                )
                self.composer_status_label.setText(
                    "Choose a saved template to load its subject and message."
                )

                self._composer_mode_state["template"] = None

            return

        template = next(
            (
                item
                for item in self.templates
                if int(item["id"]) == int(template_id)
            ),
            None,
        )

        if template is None:
            self.notify(
                "Template Not Found",
                "Refresh the template list and select it again.",
                True,
            )
            return

        subject = str(template.get("subject", ""))
        body = str(template.get("body", ""))

        self._composer_template_id = int(template_id)
        self._composer_template_name = str(
            template.get("template_name", "Email Template")
        )
        self._composer_template_snapshot = {
            "subject": subject,
            "body": body,
        }

        self.subject_input.setText(subject)
        self.body_input.setPlainText(body)

        self.composer_source_label.setText(
            f"Source: Template — {self._composer_template_name}"
        )
        self.composer_status_label.setText(
            "Template loaded. You can use it as-is or make changes."
        )

        self._composer_mode_state["template"] = {
            "subject": subject,
            "body": body,
            "template_id": self._composer_template_id,
            "template_name": self._composer_template_name,
            "snapshot": dict(self._composer_template_snapshot),
            "template_index": index,
        }

    # ---------------------------------------------------------
    # PROGRESS
    # ---------------------------------------------------------

    def _show_activity_progress(self, determinate_total=None, current=0):
        if determinate_total and determinate_total > 0:
            self.activity_progress.setRange(
                0,
                int(determinate_total),
            )
            self.activity_progress.setValue(int(current))
        else:
            self.activity_progress.setRange(0, 0)

        self.activity_progress.show()

    def _hide_activity_progress(self):
        self.activity_progress.hide()
        self.activity_progress.setRange(0, 0)

    # ---------------------------------------------------------
    # OLLAMA MODEL DISCOVERY
    # ---------------------------------------------------------

    def refresh_models(self):
        if (
            self.model_worker is not None
            and self.model_worker.isRunning()
        ):
            return

        self.refresh_models_button.setEnabled(False)
        self.model_status_label.setText(
            "Discovering installed Ollama generation models..."
        )
        self.model_status_label.setStyleSheet(
            "color: #91A8C2; font-size: 9px;"
        )

        self.model_worker = ModelDiscoveryWorker(self)
        self.model_worker.completed.connect(self._on_models_loaded)
        self.model_worker.failed.connect(self._on_models_failed)
        self.model_worker.finished.connect(
            self._on_model_worker_finished
        )
        self.model_worker.start()

    def _on_models_loaded(self, models):
        previous = self.model_combo.currentText().strip()

        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        self.model_combo.addItems(models)

        if previous in models:
            selected = previous
        elif "qwen3.5:0.8b" in models:
            selected = "qwen3.5:0.8b"
        elif models:
            selected = models[0]
        else:
            selected = ""

        if selected:
            self.model_combo.setCurrentText(selected)

        self.model_combo.blockSignals(False)

        if models:
            self.model_status_label.setText(
                f"{len(models)} generation model(s) found. Loading selected model..."
            )
            self.model_status_label.setStyleSheet(
                "color: #91A8C2; font-size: 9px;"
            )
            self._on_model_selected(selected)

        else:
            self._loaded_model_name = None

            self.model_status_label.setText(
                "AI NOT LOADED — No text-generation models installed."
            )
            self.model_status_label.setStyleSheet(
                "color: #FF8999; font-size: 9px;"
            )

            self._update_ai_controls_enabled()

            self.notify(
                "No AI Generation Model Installed",
                "Ollama is reachable, but no text-generation model was found. "
                "Install a generation model, then refresh the model list. "
                "Embedding-only models cannot write emails.",
                True,
            )

    def _on_models_failed(self, message):
        self._loaded_model_name = None

        self.model_status_label.setText(
            "AI NOT LOADED — Ollama unavailable."
        )
        self.model_status_label.setStyleSheet(
            "color: #FF8999; font-size: 9px;"
        )

        self.ai_status_label.setText(message)
        self._update_ai_controls_enabled()

        self.notify(
            "Unable to Discover Ollama Models",
            message + "\n\nStart Ollama, then use REFRESH MODELS.",
            True,
        )

    def _on_model_worker_finished(self):
        self.refresh_models_button.setEnabled(True)

        if self.model_worker is not None:
            self.model_worker.deleteLater()
            self.model_worker = None

    def _on_model_selected(self, model_name):
        model_name = str(model_name).strip()

        if not model_name:
            self._loaded_model_name = None

            self.model_status_label.setText(
                "AI NOT LOADED — Select an installed generation model."
            )
            self.model_status_label.setStyleSheet(
                "color: #FF8999; font-size: 9px;"
            )

            self._hide_activity_progress()
            self._update_ai_controls_enabled()
            return

        if self._loaded_model_name == model_name:
            self._update_ai_controls_enabled()
            return

        self._loaded_model_name = None
        self._failed_model_name = None

        self.model_status_label.setText(
            f"LOADING AI MODEL — {model_name}..."
        )
        self.model_status_label.setStyleSheet(
            "color: #F2C879; font-size: 9px; font-weight: 800;"
        )

        self._show_activity_progress()
        self._update_ai_controls_enabled()

        if (
            self.model_load_worker is not None
            and self.model_load_worker.isRunning()
        ):
            self._pending_model_name = (
                None
                if model_name == self._loading_model_name
                else model_name
            )
            return

        self._start_model_load(model_name)

    def _start_model_load(self, model_name):
        if not model_name:
            return

        self._loading_model_name = model_name
        self._pending_model_name = None

        self.model_load_worker = ModelLoadWorker(
            model_name,
            self,
        )

        self.model_load_worker.completed.connect(
            self._on_model_load_completed
        )
        self.model_load_worker.failed.connect(
            self._on_model_load_failed
        )
        self.model_load_worker.finished.connect(
            self._on_model_load_worker_finished
        )

        self.model_load_worker.start()

    def _on_model_load_completed(self, model_name, result):
        if model_name != self.model_combo.currentText().strip():
            return

        self._loaded_model_name = model_name
        self._failed_model_name = None

        self.model_status_label.setText(
            f"AI LOADED — {model_name} is ready for all AI operations."
        )
        self.model_status_label.setStyleSheet(
            "color: #63D7A7; font-size: 9px; font-weight: 800;"
        )

        self._hide_activity_progress()
        self._update_ai_controls_enabled()

    def _on_model_load_failed(self, model_name, message):
        if model_name != self.model_combo.currentText().strip():
            return

        self._loaded_model_name = None
        self._failed_model_name = model_name

        self.model_status_label.setText(
            f"AI NOT LOADED — {model_name}"
        )
        self.model_status_label.setStyleSheet(
            "color: #FF8999; font-size: 9px; font-weight: 800;"
        )

        self._hide_activity_progress()
        self._update_ai_controls_enabled()

        self.notify(
            "AI Model Failed to Load",
            f"The selected model '{model_name}' could not be loaded.\n\n"
            f"{message}\n\n"
            "AI actions are disabled until a model loads successfully. "
            "Select another model or retry.",
            True,
        )

    def _on_model_load_worker_finished(self):
        if self.model_load_worker is not None:
            self.model_load_worker.deleteLater()
            self.model_load_worker = None

        self._loading_model_name = None

        selected = self.model_combo.currentText().strip()
        pending = self._pending_model_name

        if (
            pending
            and pending == selected
            and pending != self._loaded_model_name
        ):
            self._start_model_load(pending)

        elif (
            selected
            and selected != self._loaded_model_name
            and selected != self._failed_model_name
        ):
            self._start_model_load(selected)

        else:
            self._hide_activity_progress()

    def _update_ai_controls_enabled(self):
        selected_model = self.model_combo.currentText().strip()

        model_ready = bool(
            selected_model
            and self._loaded_model_name == selected_model
        )

        busy = self._any_workflow_running()
        enabled = model_ready and not busy

        if hasattr(self, "mode_buttons"):
            for button in self.mode_buttons.values():
                button.setEnabled(not busy)

        if hasattr(self, "improve_button"):
            self.improve_button.setEnabled(enabled)

        if hasattr(self, "generate_ai_button"):
            self.generate_ai_button.setEnabled(enabled)

        if hasattr(self, "composer_save_button"):
            self.composer_save_button.setEnabled(enabled)

        if hasattr(self, "ai_save_button"):
            has_generated_email = bool(
                self.ai_subject_input.text().strip()
                and self.ai_body_input.toPlainText().strip()
            )

            self.ai_save_button.setEnabled(
                enabled and has_generated_email
            )

    # ---------------------------------------------------------
    # IMPROVE EMAIL
    # ---------------------------------------------------------

    def improve_composer_email(self):
        if (
            self.improvement_worker is not None
            and self.improvement_worker.isRunning()
        ):
            return

        subject = self.subject_input.text().strip()
        body = self.body_input.toPlainText().strip()
        model = self.model_combo.currentText().strip()

        if not subject or not body:
            self.notify(
                "Email Incomplete",
                "Enter both a subject and message before using AI proofreading.",
                True,
            )
            return

        if not model or self._loaded_model_name != model:
            self.notify(
                "AI Model Not Ready",
                "The selected AI model is not loaded yet. Wait for the AI LOADED status or select another model.",
                True,
            )
            return

        self.improve_button.setEnabled(False)
        self.composer_save_button.setEnabled(False)
        self.model_combo.setEnabled(False)
        self.refresh_models_button.setEnabled(False)

        self.composer_status_label.setText(
            f"Reviewing your email with {model}..."
        )

        self._show_activity_progress()
        self._update_ai_controls_enabled()

        self.improvement_worker = EmailImprovementWorker(
            subject,
            body,
            model,
            self,
        )

        self.improvement_worker.completed.connect(
            self._on_email_improved
        )
        self.improvement_worker.failed.connect(
            self._on_email_improvement_failed
        )
        self.improvement_worker.finished.connect(
            self._on_improvement_worker_finished
        )

        self.improvement_worker.start()
        self._update_ai_controls_enabled()

    def _on_email_improved(self, result):
        self.subject_input.setText(result["subject"])
        self.body_input.setPlainText(result["body"])

        changes = result.get("changes", [])
        concerns = result.get("concerns", [])

        self.composer_status_label.setText(
            f"AI review complete: {len(changes)} correction(s), "
            f"{len(concerns)} item(s) to verify."
        )

        details = []

        if changes:
            details.append(
                "Changes made:\n- " + "\n- ".join(changes[:7])
            )
        else:
            details.append(
                "The model reported no significant wording corrections."
            )

        if concerns:
            details.append(
                "Please verify:\n- " + "\n- ".join(concerns[:7])
            )

        self.notify(
            "AI Review Completed",
            "The improved email is now in the composer. Review it before saving. "
            "AI cannot independently verify every institutional name or factual claim.\n\n"
            + "\n\n".join(details),
        )

    def _on_email_improvement_failed(self, message):
        self.composer_status_label.setText(
            "AI failed. Your original email was preserved."
        )
        self.notify("AI Proofreading Failed", message, True)

    def _on_improvement_worker_finished(self):
        self.model_combo.setEnabled(True)
        self.refresh_models_button.setEnabled(True)

        self._hide_activity_progress()
        self._update_ai_controls_enabled()

        if self.improvement_worker is not None:
            self.improvement_worker.deleteLater()
            self.improvement_worker = None

    # ---------------------------------------------------------
    # AI EMAIL WRITING
    # ---------------------------------------------------------

    def generate_email_from_prompt(self):
        if (
            self.writer_worker is not None
            and self.writer_worker.isRunning()
        ):
            return

        instructions = self.ai_prompt_input.toPlainText().strip()
        model = self.model_combo.currentText().strip()

        if not instructions:
            self.notify(
                "Instructions Required",
                "Describe the email you want the AI to write.",
                True,
            )
            return

        if not model or self._loaded_model_name != model:
            self.notify(
                "AI Model Not Ready",
                "The selected AI model is not loaded yet. Wait for the AI LOADED status or select another model.",
                True,
            )
            return

        self.generate_ai_button.setEnabled(False)
        self.ai_save_button.setEnabled(False)
        self.model_combo.setEnabled(False)
        self.refresh_models_button.setEnabled(False)

        self.ai_status_label.setText(
            f"Writing a new email with {model}..."
        )

        self._show_activity_progress()
        self._update_ai_controls_enabled()

        self.writer_worker = AIEmailWriterWorker(
            instructions,
            model,
            self,
        )

        self.writer_worker.completed.connect(
            self._on_ai_email_written
        )
        self.writer_worker.failed.connect(
            self._on_ai_email_failed
        )
        self.writer_worker.finished.connect(
            self._on_writer_worker_finished
        )

        self.writer_worker.start()
        self._update_ai_controls_enabled()

    def _on_ai_email_written(self, result):
        self.ai_subject_input.setText(result["subject"])
        self.ai_body_input.setPlainText(result["body"])

        self.ai_status_label.setText(
            "Email generated. Review or edit it before saving to draft."
        )

        self._update_ai_controls_enabled()

    def _on_ai_email_failed(self, message):
        self.ai_status_label.setText(
            "AI generation failed. Existing content was preserved."
        )
        self.notify("AI Email Generation Failed", message, True)

    def _on_writer_worker_finished(self):
        self.model_combo.setEnabled(True)
        self.refresh_models_button.setEnabled(True)

        self._hide_activity_progress()
        self._update_ai_controls_enabled()

        if self.writer_worker is not None:
            self.writer_worker.deleteLater()
            self.writer_worker = None

    # ---------------------------------------------------------
    # SAVE-TO-DRAFT FLOW
    # ---------------------------------------------------------

    def begin_draft_flow(self, source):
        if self._any_workflow_running():
            self.notify(
                "Another Operation Is Running",
                "Wait for the current AI operation to finish.",
                True,
            )
            return

        if source == "composer":
            if self._active_mode not in ("template", "manual"):
                self.notify(
                    "Creation Mode Required",
                    "Choose a composer mode before saving.",
                    True,
                )
                return

            subject = self.subject_input.text().strip()
            body = self.body_input.toPlainText().strip()

            template_id = (
                self._composer_template_id
                if self._active_mode == "template"
                else None
            )

            template_changed = (
                self._composer_template_is_changed()
                if template_id is not None
                else False
            )

            template_name = (
                self._composer_template_name
                if template_id is not None
                else None
            )

        else:
            subject = self.ai_subject_input.text().strip()
            body = self.ai_body_input.toPlainText().strip()

            template_id = None
            template_changed = False
            template_name = None

        if not subject or not body:
            self.notify(
                "Email Incomplete",
                "Enter or generate both an email subject and message first.",
                True,
            )
            return

        model = self.model_combo.currentText().strip()

        if not model or self._loaded_model_name != model:
            self.notify(
                "AI Model Not Ready",
                "The selected model is not loaded. Wait until the status reads AI LOADED before creating drafts.",
                True,
            )
            return

        try:
            universities = self.database.get_universities()
        except Exception as error:
            self.notify(
                "Unable to Load Universities",
                str(error),
                True,
            )
            return

        if not universities:
            self.notify(
                "No Active Universities",
                "There are no active universities to select. Add an active university before creating drafts.",
                True,
            )
            return

        picker = UniversitySelectionDialog(universities, self)

        if picker.exec() != QDialog.DialogCode.Accepted:
            return

        selected = picker.get_selected_universities()

        invalid = [
            item.get("university_name", "Unknown")
            for item in selected
            if not self._is_valid_email(
                str(item.get("email", ""))
            )
        ]

        if invalid:
            self.notify(
                "Recipient Email Missing or Invalid",
                "Correct the email addresses for these universities before continuing:\n- "
                + "\n- ".join(str(name) for name in invalid[:10]),
                True,
            )
            return

        context = {
            "source": source,
            "subject": subject,
            "body": body,
            "model": model,
            "template_id": template_id,
            "template_name": template_name,
            "template_changed": template_changed,
            "universities": selected,
        }

        self._start_generation(context)

    @staticmethod
    def _is_valid_email(address):
        address = str(address).strip()
        return bool(
            re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", address)
        )

    def _composer_template_is_changed(self):
        if self._composer_template_snapshot is None:
            return False

        return (
            self.subject_input.text().strip()
            != self._composer_template_snapshot["subject"].strip()
            or self.body_input.toPlainText().strip()
            != self._composer_template_snapshot["body"].strip()
        )

    def _any_workflow_running(self):
        workers = (
            self.writer_worker,
            self.improvement_worker,
            self.generation_worker,
            self.generalization_worker,
        )

        return (
            any(
                worker is not None and worker.isRunning()
                for worker in workers
            )
            or self._gmail_pending_count > 0
        )

    # ---------------------------------------------------------
    # START BULK GENERATION
    # ---------------------------------------------------------

    def _start_generation(self, context):
        campaign_name = (
            f"Bulk Email - {datetime.now().strftime('%Y-%m-%d %H-%M-%S')}"
        )

        try:
            self.current_campaign_id = self.database.create_campaign(
                campaign_name=campaign_name,
                master_subject=context["subject"],
                master_body=context["body"],
                template_id=context["template_id"],
            )

        except Exception as error:
            self.notify(
                "Unable to Create Campaign",
                str(error),
                True,
            )
            return

        self._generation_context = context

        self._saved_draft_count = 0
        self._storage_failures = []
        self._generation_failures = []

        self._gmail_synced_count = 0
        self._gmail_pending_count = 0
        self._gmail_failures = []

        self.gmail_workers = {}
        self._gmail_worker_info = {}

        self._generation_worker_finished = False
        self._generation_finalized = False

        self._set_draft_controls_enabled(False)
        self._show_activity_progress(
            len(context["universities"]),
            0,
        )
        self._update_ai_controls_enabled()

        if context["source"] == "composer":
            self.composer_status_label.setText(
                f"Creating drafts for {len(context['universities'])} universities..."
            )
        else:
            self.ai_status_label.setText(
                f"Creating drafts for {len(context['universities'])} universities..."
            )

        self.generation_worker = EmailGenerationWorker(
            universities=context["universities"],
            master_subject=context["subject"],
            master_body=context["body"],
            model_name=context["model"],
            parent=self,
        )

        self.generation_worker.progress.connect(
            self._on_generation_progress
        )
        self.generation_worker.draft_generated.connect(
            self._on_draft_generated
        )
        self.generation_worker.completed.connect(
            self._on_generation_completed
        )
        self.generation_worker.finished.connect(
            self._on_generation_worker_finished
        )

        self.generation_worker.start()
        self._update_ai_controls_enabled()

    def _set_draft_controls_enabled(self, enabled):
        model_name = self.model_combo.currentText().strip()

        model_ready = bool(
            model_name
            and self._loaded_model_name == model_name
        )

        can_use_ai = enabled and model_ready

        self.composer_save_button.setEnabled(can_use_ai)

        self.ai_save_button.setEnabled(
            can_use_ai
            and bool(
                self.ai_subject_input.text().strip()
                and self.ai_body_input.toPlainText().strip()
            )
        )

        self.generate_ai_button.setEnabled(can_use_ai)
        self.improve_button.setEnabled(can_use_ai)

        self.refresh_models_button.setEnabled(enabled)
        self.model_combo.setEnabled(enabled)

        for button in self.mode_buttons.values():
            button.setEnabled(enabled)

    def _on_generation_progress(self, current, total, message):
        self._show_activity_progress(total, current)

        text = f"{current}/{total}  |  {message}"

        if (
            self._generation_context
            and self._generation_context["source"] == "composer"
        ):
            self.composer_status_label.setText(text)
        else:
            self.ai_status_label.setText(text)

    # ---------------------------------------------------------
    # LOCAL DRAFT STORAGE AND GMAIL SYNCHRONIZATION
    # ---------------------------------------------------------

    def _on_draft_generated(self, university, personalized):
        """Save locally first, then create the corresponding Gmail draft."""
        local_draft_id = None

        university_name = university.get(
            "university_name",
            "Unknown university",
        )

        try:
            draft = {
                "university_id": int(university["id"]),
                "recipient_email": str(
                    university.get("email", "")
                ).strip(),
                "subject": str(
                    personalized["subject"]
                ).strip(),
                "body": str(
                    personalized["body"]
                ).strip(),
            }

            local_draft_id = self.database.create_generated_email_draft(
                campaign_id=int(self.current_campaign_id),
                draft=draft,
                generation_method=(
                    f"Ollama: {self._generation_context['model']}"
                ),
            )

            if not local_draft_id:
                raise RuntimeError(
                    "Database did not return a local draft ID."
                )

            self._saved_draft_count += 1

        except Exception as error:
            self._storage_failures.append({
                "university": university_name,
                "error": f"Local database save failed: {error}",
            })
            return

        # The local copy is safe. Synchronize it with Gmail.
        try:
            self.database.update_gmail_draft_sync(
                local_draft_id,
                "Pending Create",
            )

        except Exception as error:
            self._gmail_failures.append({
                "university": university_name,
                "error": (
                    "Could not update Gmail synchronization status: "
                    f"{error}"
                ),
            })

        arguments = {
            "to": draft["recipient_email"],
            "subject": draft["subject"],
            "body": draft["body"],
        }

        try:
            worker = GmailWorker(
                "create_draft",
                arguments,
                self,
            )

            self.gmail_workers[local_draft_id] = worker
            self._gmail_worker_info[local_draft_id] = {
                "university": university_name,
            }

            self._gmail_pending_count += 1

            worker.operation_succeeded.connect(
                lambda operation, result, draft_id=local_draft_id:
                    self._on_gmail_draft_created(
                        operation,
                        result,
                        draft_id,
                    )
            )

            worker.operation_failed.connect(
                lambda operation, message, draft_id=local_draft_id:
                    self._on_gmail_draft_failed(
                        operation,
                        message,
                        draft_id,
                    )
            )

            worker.finished.connect(
                lambda draft_id=local_draft_id:
                    self._on_gmail_worker_finished(draft_id)
            )

            worker.start()

        except Exception as error:
            self._gmail_failures.append({
                "university": university_name,
                "error": f"Could not start Gmail synchronization: {error}",
            })

    def _on_gmail_draft_created(
        self,
        operation,
        result,
        local_draft_id,
    ):
        """Record the Gmail draft ID after Gmail confirms creation."""
        try:
            gmail_draft_id = (
                result.get("id")
                if isinstance(result, dict)
                else None
            )

            if not gmail_draft_id:
                raise RuntimeError(
                    "Gmail returned no draft ID. The result was: "
                    f"{result!r}"
                )

            self.database.update_gmail_draft_sync(
                local_draft_id,
                "Synced",
                gmail_draft_id=gmail_draft_id,
            )

            self._gmail_synced_count += 1

        except Exception as error:
            info = self._gmail_worker_info.get(
                local_draft_id,
                {},
            )

            self._gmail_failures.append({
                "university": info.get(
                    "university",
                    "Unknown university",
                ),
                "error": (
                    "Gmail may have created the draft, but its ID could "
                    f"not be recorded locally: {error}"
                ),
            })

        finally:
            self._gmail_pending_count = max(
                0,
                self._gmail_pending_count - 1,
            )
            self._maybe_finish_generation_workflow()

    def _on_gmail_draft_failed(
        self,
        operation,
        message,
        local_draft_id,
    ):
        """Preserve the local draft and record Gmail synchronization failure."""
        info = self._gmail_worker_info.get(
            local_draft_id,
            {},
        )

        university_name = info.get(
            "university",
            "Unknown university",
        )

        try:
            self.database.update_gmail_draft_sync(
                local_draft_id,
                "Failed",
                error_message=str(message),
            )

        except Exception as database_error:
            message = (
                f"{message}. Additionally, the local sync status "
                f"could not be updated: {database_error}"
            )

        self._gmail_failures.append({
            "university": university_name,
            "error": f"Gmail draft creation failed: {message}",
        })

        self._gmail_pending_count = max(
            0,
            self._gmail_pending_count - 1,
        )

        self._maybe_finish_generation_workflow()

    def _on_gmail_worker_finished(self, local_draft_id):
        worker = self.gmail_workers.pop(
            local_draft_id,
            None,
        )

        self._gmail_worker_info.pop(
            local_draft_id,
            None,
        )

        if worker is not None:
            worker.deleteLater()

    # ---------------------------------------------------------
    # GENERATION COMPLETION AND FINALIZATION
    # ---------------------------------------------------------

    def _on_generation_completed(self, failures):
        """Store Ollama generation failures."""
        self._generation_failures = list(failures or [])

    def _on_generation_worker_finished(self):
        """Mark Ollama as finished and check whether Gmail has also finished."""
        if self.generation_worker is not None:
            self.generation_worker.deleteLater()
            self.generation_worker = None

        self._generation_worker_finished = True
        self._maybe_finish_generation_workflow()

    def _maybe_finish_generation_workflow(self):
        """Finalize only after Ollama and every Gmail operation have finished."""
        if self._generation_finalized:
            return

        if not self._generation_worker_finished:
            return

        if self._gmail_pending_count > 0:
            return

        self._generation_finalized = True
        self._finish_generation_workflow()

    def _finish_generation_workflow(self):
        failures = (
            self._generation_failures
            + self._storage_failures
            + self._gmail_failures
        )

        context = self._generation_context or {}

        self._set_draft_controls_enabled(True)
        self._hide_activity_progress()
        self._update_ai_controls_enabled()

        # Emit once, after all Gmail synchronization attempts have completed.
        self.drafts_created.emit(self._saved_draft_count)

        if self._saved_draft_count:
            other_failures = (
                len(self._generation_failures)
                + len(self._storage_failures)
            )

            outcome = (
                f"Saved locally: {self._saved_draft_count}\n"
                f"Successfully synchronized with Gmail: "
                f"{self._gmail_synced_count}\n"
                f"Gmail synchronization failures: "
                f"{len(self._gmail_failures)}\n"
                f"Generation/database failures: {other_failures}"
            )

            self.notify(
                "Email Drafts Created"
                if not failures
                else "Draft Creation Partially Completed",
                outcome + (
                    "\n\n" + self._format_failures(failures)
                    if failures
                    else ""
                ),
                error=False,
            )

            self._ask_template_follow_up(context)

        else:
            message = "No email drafts were saved."

            if failures:
                message += "\n\n" + self._format_failures(failures)

            self.notify(
                "Email Draft Creation Failed",
                message,
                True,
            )

        completion_message = (
            f"Completed: {self._saved_draft_count} local draft(s); "
            f"{self._gmail_synced_count} synchronized with Gmail."
        )

        if context.get("source") == "composer":
            self.composer_status_label.setText(completion_message)

        elif context.get("source") == "ai":
            self.ai_status_label.setText(completion_message)

        self._generation_context = None

    @staticmethod
    def _format_failures(failures):
        lines = [
            f"- {item.get('university', 'Unknown')}: "
            f"{item.get('error', 'Unknown error')}"
            for item in failures[:8]
        ]

        if len(failures) > 8:
            lines.append(
                f"- {len(failures) - 8} additional failure(s)."
            )

        return "Failures:\n" + "\n".join(lines)

    # ---------------------------------------------------------
    # POST-DRAFT TEMPLATE DECISION
    # ---------------------------------------------------------

    def _ask_template_follow_up(self, context):
        source = context.get("source")
        subject = context.get("subject", "")
        body = context.get("body", "")

        if (
            source == "composer"
            and context.get("template_id") is not None
        ):
            if not context.get("template_changed"):
                return

            prompt = DecisionDialog(
                "Update Existing Template?",
                "The drafts were created using your modified version. "
                "Do you also want to update the original saved template? "
                "AI will generalize institution-specific details and show "
                "you the result before saving.",
                yes_text="UPDATE TEMPLATE",
                no_text="KEEP ORIGINAL",
                parent=self,
            )

            if prompt.exec() == QDialog.DialogCode.Accepted:
                self._start_template_generalization(
                    mode="update",
                    subject=subject,
                    body=body,
                    template_id=context["template_id"],
                    template_name=(
                        context.get("template_name")
                        or "Email Template"
                    ),
                )

            return

        prompt = DecisionDialog(
            "Create Reusable Email Template?",
            "Your email drafts have been created. Would you also like AI "
            "to generalize this email by replacing institution-specific "
            "details with placeholders such as [University Name], "
            "so it can be reused for other universities?",
            yes_text="CREATE TEMPLATE",
            no_text="NOT NOW",
            parent=self,
        )

        if prompt.exec() == QDialog.DialogCode.Accepted:
            suggested_name = (
                "AI Generated Email"
                if source == "ai"
                else "New Outreach Email"
            )

            self._start_template_generalization(
                mode="create",
                subject=subject,
                body=body,
                template_name=suggested_name,
            )

    # ---------------------------------------------------------
    # AI TEMPLATE GENERALIZATION
    # ---------------------------------------------------------

    def _start_template_generalization(
        self,
        mode,
        subject,
        body,
        template_id=None,
        template_name="Reusable Email Template",
    ):
        model = self.model_combo.currentText().strip()

        if not model or self._loaded_model_name != model:
            self.notify(
                "AI Model Not Ready",
                "The selected model is not loaded. Your already-created "
                "drafts remain saved. Load an AI model before generalizing "
                "the reusable template.",
                True,
            )
            return

        self._pending_generalization = {
            "mode": mode,
            "template_id": template_id,
            "template_name": template_name,
            "model": model,
        }

        self._set_draft_controls_enabled(False)
        self._show_activity_progress()
        self._update_ai_controls_enabled()

        if mode == "update":
            self.composer_status_label.setText(
                "AI is generalizing the modified template..."
            )
        else:
            self.ai_status_label.setText(
                "AI is creating a reusable template version..."
            )

        self.generalization_worker = TemplateGeneralizationWorker(
            subject=subject,
            body=body,
            model_name=model,
            parent=self,
        )

        self.generalization_worker.completed.connect(
            self._on_template_generalized
        )
        self.generalization_worker.failed.connect(
            self._on_template_generalization_failed
        )
        self.generalization_worker.finished.connect(
            self._on_generalization_worker_finished
        )

        self.generalization_worker.start()
        self._update_ai_controls_enabled()

    def _on_template_generalized(self, result):
        pending = self._pending_generalization or {}

        default_name = pending.get(
            "template_name",
            "Reusable Email Template",
        )

        dialog = TemplateReviewDialog(
            subject=result["subject"],
            body=result["body"],
            default_name=default_name,
            allow_rename=(pending.get("mode") != "update"),
            parent=self,
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            self.notify(
                "Template Not Saved",
                "The generalized template was not saved. "
                "Your generated email drafts remain available.",
            )
            return

        data = dialog.get_data()

        try:
            if pending.get("mode") == "update":
                self._update_template_record(
                    template_id=int(pending["template_id"]),
                    template_name=data["template_name"],
                    subject=data["subject"],
                    body=data["body"],
                )

                success_message = (
                    f"The existing template '{data['template_name']}' "
                    "has been updated."
                )

            else:
                self._create_template_record(
                    template_name=data["template_name"],
                    subject=data["subject"],
                    body=data["body"],
                )

                success_message = (
                    f"The reusable template '{data['template_name']}' "
                    "has been saved."
                )

        except Exception as error:
            self.notify(
                "Unable to Save Template",
                str(error),
                True,
            )
            return

        self.load_templates()

        if pending.get("mode") == "update":
            template_id = int(pending["template_id"])

            self._composer_template_id = template_id
            self._composer_template_name = data["template_name"]

            self._composer_template_snapshot = {
                "subject": data["subject"],
                "body": data["body"],
            }

            self._composer_mode_state["template"] = {
                "subject": data["subject"],
                "body": data["body"],
                "template_id": template_id,
                "template_name": data["template_name"],
                "snapshot": {
                    "subject": data["subject"],
                    "body": data["body"],
                },
                "template_index": self.template_combo.findData(
                    template_id
                ),
            }

        self.notify(
            "Email Template Saved",
            success_message,
        )

    def _on_template_generalization_failed(self, message):
        self.notify(
            "Template Generalization Failed",
            message
            + "\n\nYour already-created email drafts remain saved. "
            "No template was changed.",
            True,
        )

    def _on_generalization_worker_finished(self):
        if self.generalization_worker is not None:
            self.generalization_worker.deleteLater()
            self.generalization_worker = None

        self._pending_generalization = None

        self._set_draft_controls_enabled(True)
        self._hide_activity_progress()
        self._update_ai_controls_enabled()

    # ---------------------------------------------------------
    # DATABASE TEMPLATE CRUD ADAPTERS
    # ---------------------------------------------------------

    @staticmethod
    def _invoke_database_method(method, values, fallback_values):
        """Call a database CRUD method using its actual parameter names."""
        try:
            parameters = list(
                inspect.signature(method).parameters.values()
            )
        except (TypeError, ValueError):
            return method(*fallback_values)

        kwargs = {}
        has_unknown_required = False

        for parameter in parameters:
            if parameter.kind in (
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            ):
                continue

            if parameter.name in values:
                kwargs[parameter.name] = values[parameter.name]

            elif parameter.default is inspect.Parameter.empty:
                has_unknown_required = True
                break

        if not has_unknown_required:
            return method(**kwargs)

        return method(*fallback_values[:len(parameters)])

    def _create_template_record(
        self,
        template_name,
        subject,
        body,
    ):
        method = getattr(
            self.database,
            "create_email_template",
            None,
        )

        if not callable(method):
            method = getattr(
                self.database,
                "add_email_template",
                None,
            )

        if not callable(method):
            raise RuntimeError(
                "The database does not expose create_email_template() "
                "or add_email_template(). Connect this page to the "
                "template-creation method used by gui/email_template.py."
            )

        values = {
            "template_name": template_name,
            "name": template_name,
            "subject": subject,
            "body": body,
        }

        return self._invoke_database_method(
            method,
            values,
            [template_name, subject, body],
        )

    def _update_template_record(
        self,
        template_id,
        template_name,
        subject,
        body,
    ):
        method = getattr(
            self.database,
            "update_email_template",
            None,
        )

        if not callable(method):
            raise RuntimeError(
                "The database does not expose update_email_template(). "
                "The modified draft is saved, but the original template "
                "could not be updated."
            )

        values = {
            "template_id": template_id,
            "id": template_id,
            "template_name": template_name,
            "name": template_name,
            "subject": subject,
            "body": body,
        }

        return self._invoke_database_method(
            method,
            values,
            [
                template_id,
                template_name,
                subject,
                body,
            ],
        )

    # ---------------------------------------------------------
    # NOTIFICATIONS AND COMBOBOX STYLING
    # ---------------------------------------------------------

    def notify(self, title, message, error=False):
        BulkNotification(
            title,
            message,
            error,
            self,
        ).exec()

    def _style_combo_popup(self, combo):
        view = combo.view()

        view.setStyleSheet("""
            QListView {
                background-color: #142B45;
                color: #E5EDF8;
                border: 1px solid #3679A6;
                outline: none;
                padding: 4px;
            }
            QListView::item {
                background-color: #142B45;
                color: #E5EDF8;
                min-height: 30px;
                padding: 5px 9px;
                border: none;
            }
            QListView::item:hover {
                background-color: #1C496B;
                color: #FFFFFF;
            }
            QListView::item:selected {
                background-color: #23618B;
                color: #FFFFFF;
            }
        """)

        view.setAutoFillBackground(True)
        view.viewport().setAutoFillBackground(True)
        view.viewport().setStyleSheet(
            "background-color: #142B45;"
        )
