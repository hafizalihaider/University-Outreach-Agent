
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
    QFormLayout,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QComboBox,
    QCheckBox,
)

from database import STATUSES


STATUS_COLORS = {
    "Not Contacted": "#8294AA",
    "Draft Created": "#B69AFF",
    "Approved": "#55C8FF",
    "Sent": "#4DABFF",
    "Awaiting Reply": "#F4BD65",
    "Replied": "#65C7D9",
    "Accepted": "#55D6A3",
    "Declined": "#FF788B",
}

ALL_COUNTRIES = "All Countries"
ALL_STATUSES = "All Statuses"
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
    """
    First delete dialog.

    Selected-record deletion is disabled when no records are checked.
    Delete-all remains available.
    """

    def __init__(self, selected_count, parent=None):
        super().__init__(parent)

        self.choice = None

        layout = self.build_shell(450)

        self.add_heading(
            "DELETE UNIVERSITY RECORDS",
            "Choose which active university records you want to archive."
        )

        self.selected_button = QPushButton(
            f"DELETE SELECTED RECORDS ({selected_count})"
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
            "DELETE ALL RECORDS"
        )
        GlassDialog.style_button(
            self.all_button,
            danger=True
        )
        self.all_button.clicked.connect(
            self._delete_all
        )

        layout.addWidget(self.selected_button)
        layout.addWidget(self.all_button)

        note = QLabel(
            "Archived records disappear from the active directory. "
            "Their activity history is retained."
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
    """Second-stage confirmation dialog."""

    def __init__(self, universities, delete_all=False, parent=None):
        super().__init__(parent)

        self.confirmed = False
        self.delete_all = delete_all

        layout = self.build_shell(470)

        count = len(universities)

        if delete_all:
            heading = "CONFIRM DELETE ALL RECORDS"
            subtitle = (
                "You chose to archive every active university record. "
                "Review the records before continuing."
            )
        else:
            heading = "CONFIRM SELECTED RECORDS"
            subtitle = (
                "Only the selected university records listed below "
                "will be archived."
            )

        self.add_heading(heading, subtitle)

        count_label = QLabel(
            f"{count} UNIVERSITY RECORD(S)"
        )
        count_label.setStyleSheet("""
            color: #FF9CAB;
            font-size: 15px;
            font-weight: 900;
            background: transparent;
        """)

        layout.addWidget(count_label)

        names = [
            str(item.get("university_name", "Unknown University"))
            for item in universities[:12]
        ]

        names_label = QLabel(
            "\n".join(f"• {name}" for name in names)
        )

        if count > 12:
            names_label.setText(
                names_label.text()
                + f"\n... and {count - 12} more"
            )

        names_label.setWordWrap(True)
        names_label.setStyleSheet("""
            color: #DCE7F5;
            font-size: 11px;
            background: transparent;
        """)

        layout.addWidget(names_label)

        note = QLabel(
            "This action removes the records from the active directory "
            "but preserves their activity history."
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
# UNIVERSITY ADD / EDIT DIALOG
# =============================================================

class UniversityDialog(QDialog):

    def __init__(self, parent=None, university=None):
        super().__init__(parent)

        self.university = university

        self.setWindowTitle(
            "Edit University" if university else "Add University"
        )

        self.setMinimumWidth(480)
        self.setModal(True)

        self.setStyleSheet("""
            QDialog {
                background-color: #0E1929;
                color: #E5EDF8;
            }
            QLabel {
                color: #C5D3E4;
                font-size: 13px;
                font-weight: 600;
            }
            QLineEdit {
                background-color: #14243A;
                border: 1px solid #2B4563;
                border-radius: 8px;
                padding: 11px 12px;
                color: #F2F7FF;
                font-size: 13px;
                selection-background-color: #23618B;
            }
            QLineEdit:focus {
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
        root.setContentsMargins(25, 24, 25, 23)
        root.setSpacing(18)

        title = QLabel(
            "Edit University"
            if self.university
            else "Add New University"
        )

        title.setStyleSheet("""
            color: #F4F8FF;
            font-size: 22px;
            font-weight: 800;
        """)

        subtitle = QLabel(
            "Update the institution's contact information."
            if self.university
            else "Enter the university's basic contact information."
        )

        subtitle.setStyleSheet(
            "color: #91A6C0; font-size: 12px; font-weight: 400;"
        )
        subtitle.setWordWrap(True)

        root.addWidget(title)
        root.addWidget(subtitle)

        form = QFormLayout()
        form.setSpacing(14)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow
        )

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText(
            "e.g. Massachusetts Institute of Technology"
        )

        self.country_input = QLineEdit()
        self.country_input.setPlaceholderText(
            "e.g. United States"
        )

        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText(
            "international@university.edu"
        )

        form.addRow("University Name", self.name_input)
        form.addRow("Country", self.country_input)
        form.addRow("Email Address", self.email_input)

        root.addLayout(form)

        if self.university is not None:
            self.name_input.setText(
                str(self.university.get("university_name", ""))
            )
            self.country_input.setText(
                str(self.university.get("country", ""))
            )
            self.email_input.setText(
                str(self.university.get("email", ""))
            )

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)

        self.save_button = QPushButton(
            "SAVE CHANGES"
            if self.university
            else "ADD UNIVERSITY"
        )
        self.save_button.setObjectName("SaveButton")
        self.save_button.clicked.connect(
            self._validate_and_accept
        )

        buttons.addWidget(cancel_button)
        buttons.addWidget(self.save_button)

        root.addLayout(buttons)

    def _validate_and_accept(self):
        name = self.name_input.text().strip()
        country = self.country_input.text().strip()
        email = self.email_input.text().strip()

        if not name or not country or not email:
            self._show_error(
                "Missing Information",
                "University name, country, and email are all required."
            )
            return

        if (
            "@" not in email
            or email.startswith("@")
            or email.endswith("@")
            or "." not in email.rsplit("@", 1)[-1]
        ):
            self._show_error(
                "Invalid Email",
                "Enter a valid university email address."
            )
            self.email_input.setFocus()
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
            "name": self.name_input.text().strip(),
            "country": self.country_input.text().strip(),
            "email": self.email_input.text().strip(),
        }


# =============================================================
# UNIVERSITIES PAGE
# =============================================================

class UniversitiesPage(QWidget):

    records_changed = Signal()

    def __init__(self, database):
        super().__init__()

        self.database = database

        self.universities = []
        self.filtered_universities = []

        self.applied_country = ALL_COUNTRIES
        self.applied_status = ALL_STATUSES

        self.selected_ids = set()

        self.current_page = 0
        self.page_size = 8

        self.sort_column = 1
        self.sort_ascending = True

        self._build_ui()
        self.refresh()

        QTimer.singleShot(
            0,
            self._update_page_capacity
        )

    # ---------------------------------------------------------
    # MAIN UI
    # ---------------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 7, 0, 0)
        root.setSpacing(9)

        # SEARCH
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search universities by name, country, or email..."
        )
        self.search_input.setMinimumHeight(39)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(
            self._apply_filters
        )

        root.addWidget(self.search_input)

        # FILTERS
        filter_toolbar = QHBoxLayout()
        filter_toolbar.setSpacing(8)

        self.country_filter = QComboBox()
        self.country_filter.setMinimumHeight(36)
        self.country_filter.setMinimumWidth(145)
        self.country_filter.addItem(ALL_COUNTRIES)

        self.status_filter = QComboBox()
        self.status_filter.setMinimumHeight(36)
        self.status_filter.setMinimumWidth(145)
        self.status_filter.addItem(ALL_STATUSES)
        self.status_filter.addItems(list(STATUSES))

        combo_style = """
            QComboBox {
                background-color: #14243A;
                border: 1px solid #29415D;
                border-radius: 8px;
                padding: 6px 10px;
                color: #E5EDF8;
                font-size: 11px;
                font-weight: 600;
            }
            QComboBox:hover {
                border: 1px solid #3D789F;
            }
            QComboBox:focus {
                border: 1px solid #45B9F2;
            }
            QComboBox::drop-down {
                border: none;
                width: 24px;
            }
            QComboBox QAbstractItemView {
                background-color: #14243A;
                color: #E5EDF8;
                selection-background-color: #245477;
                selection-color: white;
                border: 1px solid #29415D;
                outline: none;
                padding: 5px;
            }
        """

        self.country_filter.setStyleSheet(combo_style)
        self.status_filter.setStyleSheet(combo_style)

        self.apply_filter_button = QPushButton("Apply")
        self.apply_filter_button.setMinimumHeight(36)
        self.apply_filter_button.clicked.connect(
            self._apply_selected_filters
        )

        self.cancel_filter_button = QPushButton("Cancel")
        self.cancel_filter_button.setMinimumHeight(36)
        self.cancel_filter_button.clicked.connect(
            self._cancel_filters
        )

        self.reset_filter_button = QPushButton("Reset")
        self.reset_filter_button.setMinimumHeight(36)
        self.reset_filter_button.clicked.connect(
            self._reset_filters
        )

        filter_toolbar.addWidget(self.country_filter)
        filter_toolbar.addWidget(self.status_filter)
        filter_toolbar.addWidget(self.apply_filter_button)
        filter_toolbar.addWidget(self.cancel_filter_button)
        filter_toolbar.addWidget(self.reset_filter_button)
        filter_toolbar.addStretch()

        root.addLayout(filter_toolbar)

        # ACTION BUTTONS
        action_toolbar = QHBoxLayout()
        action_toolbar.setSpacing(8)

        self.edit_button = QPushButton("Edit Selected")
        self.edit_button.setMinimumHeight(35)
        self.edit_button.setEnabled(False)
        self.edit_button.clicked.connect(
            self.edit_selected
        )

        self.add_button = QPushButton("+  Add University")
        self.add_button.setObjectName("PrimaryButton")
        self.add_button.setMinimumHeight(35)
        self.add_button.clicked.connect(
            self.add_university
        )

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
        self.delete_button.clicked.connect(
            self.delete_universities
        )

        action_toolbar.addWidget(self.edit_button)
        action_toolbar.addStretch()
        action_toolbar.addWidget(self.add_button)
        action_toolbar.addWidget(self.delete_button)

        root.addLayout(action_toolbar)

        # UNIVERSITY DIRECTORY PANEL
        self.panel = QFrame()
        self.panel.setObjectName("DirectoryPanel")
        self.panel.setStyleSheet("""
            QFrame#DirectoryPanel {
                background-color: #121F32;
                border: 1px solid #263B53;
                border-radius: 11px;
            }
        """)

        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(13, 10, 13, 9)
        panel_layout.setSpacing(6)

        # DIRECTORY HEADING
        heading = QHBoxLayout()
        heading.setSpacing(8)

        self.table_title = QLabel("UNIVERSITY DIRECTORY")
        self.table_title.setStyleSheet("""
            color: #E5EDF8;
            font-size: 12px;
            font-weight: 900;
            background: transparent;
        """)

        # Plain text count: no badge or nested panel.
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

        selection_toolbar.addWidget(
            self.select_all_checkbox
        )
        selection_toolbar.addWidget(
            self.selected_count_label
        )
        selection_toolbar.addStretch()

        self.visible_label = QLabel("Showing 0 records")
        self.visible_label.setStyleSheet(
            "color: #8FA5BF; font-size: 10px;"
        )

        selection_toolbar.addWidget(self.visible_label)
        panel_layout.addLayout(selection_toolbar)

        # TABLE
        self.table = QTableWidget(0, 7)

        self.table.setHorizontalHeaderLabels([
            "",
            "UNIVERSITY",
            "COUNTRY",
            "EMAIL ADDRESS",
            "CURRENT STATUS",
            "DATE ADDED",
            "LAST UPDATED",
        ])

        header = self.table.horizontalHeader()
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        header.setSectionsMovable(False)
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(75)

        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.Fixed
        )
        header.resizeSection(0, 37)

        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.Stretch
        )
        header.setSectionResizeMode(
            4, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            5, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            6, QHeaderView.ResizeMode.ResizeToContents
        )

        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(
            TABLE_ROW_HEIGHT
        )

        # Flat rows: no alternating record panels or row cards.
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

        header.sectionClicked.connect(
            self._on_header_clicked
        )
        self.table.itemChanged.connect(
            self._on_table_item_changed
        )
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
        self.previous_button.clicked.connect(
            self.previous_page
        )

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
        self.next_button.clicked.connect(
            self.next_page
        )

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
        total = len(self.filtered_universities)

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

        page_records = self.filtered_universities[start:end]

        self.table.blockSignals(True)
        self.table.clearSelection()
        self.table.setRowCount(0)

        for university in page_records:
            row = self.table.rowCount()
            self.table.insertRow(row)

            university_id = university.get("id")

            name = str(
                university.get("university_name", "")
            )
            country = str(
                university.get("country", "")
            )
            email = str(
                university.get("email", "")
            )
            status = str(
                university.get("current_status", "Not Contacted")
            )

            added_raw = str(university.get("added_at", ""))
            updated_raw = str(university.get("updated_at", ""))

            checkbox_item = QTableWidgetItem()
            checkbox_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsUserCheckable
            )
            checkbox_item.setCheckState(
                Qt.CheckState.Checked
                if university_id in self.selected_ids
                else Qt.CheckState.Unchecked
            )
            checkbox_item.setData(
                Qt.ItemDataRole.UserRole,
                university_id
            )
            checkbox_item.setTextAlignment(
                Qt.AlignmentFlag.AlignCenter
            )

            self.table.setItem(row, 0, checkbox_item)

            values = [
                name,
                country,
                email,
                status,
                self._format_timestamp(added_raw),
                self._format_timestamp(updated_raw),
            ]

            for column, value in enumerate(values, start=1):
                item = QTableWidgetItem(value)
                item.setData(
                    Qt.ItemDataRole.UserRole,
                    university_id
                )
                item.setFlags(
                    item.flags()
                    & ~Qt.ItemFlag.ItemIsEditable
                )
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )
                item.setToolTip(str(value))

                if column == 4:
                    item.setForeground(
                        QColor(
                            STATUS_COLORS.get(
                                status,
                                "#8294AA"
                            )
                        )
                    )
                elif column in (5, 6):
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

        if self.filtered_universities:
            first_record = start + 1
            last_record = min(
                end,
                len(self.filtered_universities)
            )
            self.visible_label.setText(
                f"Showing {first_record}–{last_record} "
                f"of {len(self.filtered_universities)}"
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
            self.universities = list(
                self.database.get_universities()
            )
        except Exception as error:
            self.show_notification(
                "Unable to Load Universities",
                str(error),
                "error"
            )
            return

        active_ids = {
            int(item["id"])
            for item in self.universities
        }

        self.selected_ids.intersection_update(active_ids)

        self._refresh_country_filter()

        self.current_page = 0
        self._apply_filters()

        QTimer.singleShot(0, self._update_page_capacity)

    def _refresh_country_filter(self):
        current_country = self.country_filter.currentText()

        countries = {
            str(item.get("country", "")).strip()
            for item in self.universities
            if str(item.get("country", "")).strip()
        }

        self.country_filter.blockSignals(True)
        self.country_filter.clear()
        self.country_filter.addItem(ALL_COUNTRIES)
        self.country_filter.addItems(
            sorted(countries, key=str.casefold)
        )

        index = self.country_filter.findText(
            current_country,
            Qt.MatchFlag.MatchFixedString
        )

        self.country_filter.setCurrentIndex(
            index if index >= 0 else 0
        )
        self.country_filter.blockSignals(False)

        if self.applied_country not in countries:
            self.applied_country = ALL_COUNTRIES

    # ---------------------------------------------------------
    # FILTERING
    # ---------------------------------------------------------

    def _apply_filters(self, unused_text=None):
        search_query = (
            self.search_input.text().strip().casefold()
        )

        filtered = []

        for university in self.universities:
            name = str(
                university.get("university_name", "")
            )
            country = str(
                university.get("country", "")
            )
            email = str(
                university.get("email", "")
            )
            status = str(
                university.get("current_status", "Not Contacted")
            )

            searchable = " ".join(
                [name, country, email]
            ).casefold()

            if search_query and search_query not in searchable:
                continue

            if (
                self.applied_country != ALL_COUNTRIES
                and country != self.applied_country
            ):
                continue

            if (
                self.applied_status != ALL_STATUSES
                and status != self.applied_status
            ):
                continue

            filtered.append(university)

        self.filtered_universities = filtered
        self._sort_filtered_records()

        self.current_page = 0
        self._render_current_page()

        self.total_label.setText(
            f"TOTAL: {len(self.universities)}"
        )

    def _apply_selected_filters(self):
        self.applied_country = self.country_filter.currentText()
        self.applied_status = self.status_filter.currentText()
        self._apply_filters()

    def _cancel_filters(self):
        self.country_filter.blockSignals(True)
        self.status_filter.blockSignals(True)

        country_index = self.country_filter.findText(
            self.applied_country,
            Qt.MatchFlag.MatchFixedString
        )
        status_index = self.status_filter.findText(
            self.applied_status,
            Qt.MatchFlag.MatchFixedString
        )

        self.country_filter.setCurrentIndex(max(0, country_index))
        self.status_filter.setCurrentIndex(max(0, status_index))

        self.country_filter.blockSignals(False)
        self.status_filter.blockSignals(False)

    def _reset_filters(self):
        self.applied_country = ALL_COUNTRIES
        self.applied_status = ALL_STATUSES

        self.search_input.clear()
        self.country_filter.setCurrentIndex(0)
        self.status_filter.setCurrentIndex(0)

        self._apply_filters()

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
        def sort_key(university):
            name = str(
                university.get("university_name", "")
            )
            country = str(
                university.get("country", "")
            )
            email = str(
                university.get("email", "")
            )
            status = str(
                university.get("current_status", "Not Contacted")
            )
            added = str(university.get("added_at", ""))
            updated = str(university.get("updated_at", ""))

            values = {
                1: name.casefold(),
                2: country.casefold(),
                3: email.casefold(),
                4: self._status_sort_key(status),
                5: added,
                6: updated,
            }

            return values.get(
                self.sort_column,
                name.casefold()
            )

        self.filtered_universities.sort(
            key=sort_key,
            reverse=not self.sort_ascending
        )

    @staticmethod
    def _status_sort_key(status):
        try:
            return STATUSES.index(status)
        except ValueError:
            return len(STATUSES)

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

        university_id = item.data(
            Qt.ItemDataRole.UserRole
        )

        if university_id is None:
            return

        university_id = int(university_id)

        if item.checkState() == Qt.CheckState.Checked:
            self.selected_ids.add(university_id)
        else:
            self.selected_ids.discard(university_id)

        self._update_selection_controls()

    def _toggle_select_page(self, checked):
        if not hasattr(self, "table"):
            return

        self.table.blockSignals(True)

        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)

            if item is None:
                continue

            university_id = item.data(
                Qt.ItemDataRole.UserRole
            )

            if university_id is None:
                continue

            university_id = int(university_id)

            if checked:
                self.selected_ids.add(university_id)
                item.setCheckState(Qt.CheckState.Checked)
            else:
                self.selected_ids.discard(university_id)
                item.setCheckState(Qt.CheckState.Unchecked)

        self.table.blockSignals(False)
        self._update_selection_controls()

    def _get_checked_universities(self):
        records = {
            int(item["id"]): item
            for item in self.universities
        }

        return [
            records[university_id]
            for university_id in sorted(self.selected_ids)
            if university_id in records
        ]

    def _update_selection_controls(self):
        if not hasattr(self, "table"):
            return

        active_ids = {
            int(item["id"])
            for item in self.universities
        }
        self.selected_ids.intersection_update(active_ids)

        selected_count = len(self.selected_ids)
        self.selected_count_label.setText(
            f"{selected_count} selected"
        )

        self.edit_button.setEnabled(
            self._selected_university() is not None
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

    def _selected_university(self):
        selected_rows = (
            self.table.selectionModel().selectedRows()
        )

        if not selected_rows:
            return None

        row = selected_rows[0].row()
        item = self.table.item(row, 1)

        if item is None:
            return None

        university_id = item.data(
            Qt.ItemDataRole.UserRole
        )

        if university_id is None:
            return None

        for university in self.universities:
            if str(university.get("id")) == str(university_id):
                return university

        return None

    def _on_row_double_clicked(self, row, column):
        if column == 0:
            return

        if self._selected_university() is not None:
            self.edit_selected()

    # ---------------------------------------------------------
    # DELETE WORKFLOW
    # ---------------------------------------------------------

    def delete_universities(self):
        if not self.universities:
            self.show_notification(
                "No University Records",
                "There are no active university records to delete.",
                "error"
            )
            return

        selected = self._get_checked_universities()

        # Stage 1: choose selected records or all records.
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
            targets = list(self.universities)
            delete_all = True

        else:
            return

        # Stage 2: confirm the exact operation.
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
            archived = self.database.archive_universities(
                target_ids
            )

        except Exception as error:
            self.show_notification(
                "Deletion Failed",
                str(error),
                "error"
            )
            return

        if not archived:
            self.show_notification(
                "No Records Deleted",
                "The selected records may already have been archived.",
                "error"
            )
            self.refresh()
            return

        self.selected_ids.clear()
        self.refresh()
        self.records_changed.emit()

        deleted_count = len(archived)

        if deleted_count == 1:
            name = archived[0].get(
                "university_name",
                "The university"
            )

            title = "University Deleted"
            message = (
                f"{name} was successfully removed from the active "
                "directory. Its activity history has been retained."
            )
        else:
            title = "Universities Deleted"
            message = (
                f"{deleted_count} university records were successfully "
                "removed from the active directory. Their activity "
                "history has been retained."
            )

        self.show_notification(
            title,
            message,
            "success"
        )

    # ---------------------------------------------------------
    # ADD UNIVERSITY
    # ---------------------------------------------------------

    def add_university(self):
        dialog = UniversityDialog(self)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        data = dialog.get_data()

        try:
            self.database.add_university(
                data["name"],
                data["country"],
                data["email"]
            )
        except Exception as error:
            self.show_notification(
                "Unable to Add University",
                str(error),
                "error"
            )
            return

        self.refresh()
        self.records_changed.emit()

        self.show_notification(
            "University Added",
            f"{data['name']} was added to the university directory.",
            "success"
        )

    # ---------------------------------------------------------
    # EDIT UNIVERSITY
    # ---------------------------------------------------------

    def edit_selected(self):
        university = self._selected_university()

        if university is None:
            self._update_selection_controls()
            return

        dialog = UniversityDialog(
            self,
            university=university
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        data = dialog.get_data()
        university_id = university.get("id")

        if university_id is None:
            self.show_notification(
                "Unable to Update University",
                "The selected university has no valid database ID.",
                "error"
            )
            return

        try:
            self.database.update_university(
                university_id,
                data["name"],
                data["country"],
                data["email"]
            )
        except Exception as error:
            self.show_notification(
                "Unable to Update University",
                str(error),
                "error"
            )
            return

        self.refresh()
        self.records_changed.emit()

        self.show_notification(
            "University Updated",
            f"{data['name']} was updated successfully.",
            "success"
        )
