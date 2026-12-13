
"""
Activity History page for University Outreach Agent.

Import:
- Opens the native Windows file-selection dialog.
- Supports CSV, XLSX, and PDF.

Export:
- Uses the existing FormatSelectionDialog.
- Opens the native Windows save dialog.

KPI cards remain compact, and only their numerical values animate
when the Activity History page becomes visible.
"""

import csv
import json

from datetime import datetime, date
from pathlib import Path

from PySide6.QtCore import (
    Qt,
    QDate,
    QTimer,
    QSize,
    QVariantAnimation,
    QEasingCurve,
)

from PySide6.QtGui import QColor

from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QPushButton,
    QLineEdit,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QComboBox,
    QDateEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QSizePolicy,
    QTextEdit,
    QFormLayout,
)

from gui.icons import make_icon

from gui.universities import FormatSelectionDialog

from gui.app_dialogs import (
    AppNotificationDialog as GlassNotificationDialog,
    AppConfirmationDialog as CustomConfirmationDialog,
)

from gui.data_transfer import (
    ACTIVITY_FIELDS,
    ACTIVITY_SCHEMA,
    export_records,
    read_records,
)


# =============================================================
# CONSTANTS
# =============================================================

TABLE_ROW_HEIGHT = 58
KPI_CARD_HEIGHT = 82
KPI_ANIMATION_DURATION = 900

CATEGORY_OPTIONS = [
    "All Categories",
    "Universities",
    "Email Templates",
    "Bulk Email",
    "Drafts Emails",
    "Email",
    "Gmail Connection",
    "Application",
]

SUPPORTED_FORMATS = {
    "CSV File": {
        "extension": ".csv",
    },
    "Excel Workbook": {
        "extension": ".xlsx",
    },
    "PDF Document": {
        "extension": ".pdf",
    },
}

ACTIVITY_COLORS = {
    "university": "#66C7F4",
    "template": "#B69AFF",
    "campaign": "#F4BD65",
    "bulk": "#F4BD65",
    "draft": "#55C8FF",
    "gmail": "#65C7D9",
    "email": "#55D6A3",
    "sent": "#4DABFF",
    "reply": "#65C7D9",
    "accepted": "#55D6A3",
    "declined": "#FF788B",
    "failed": "#FF788B",
    "error": "#FF788B",
    "deleted": "#FF788B",
    "default": "#DCE7F5",
}


# =============================================================
# ACTIVITY DETAILS DIALOG
# =============================================================

class ActivityDetailsDialog(QDialog):

    def __init__(self, activity, parent=None):
        super().__init__(parent)

        self.activity = dict(activity or {})

        self.setWindowTitle("Activity Details")
        self.setMinimumSize(640, 480)
        self.resize(700, 540)

        self.setStyleSheet("""
            QDialog {
                background-color: #0B1220;
                color: #E5EDF8;
            }

            QLabel {
                background: transparent;
                border: none;
            }

            QTextEdit {
                background-color: #111D2D;
                color: #E5EDF8;
                border: 1px solid #34465D;
                border-radius: 7px;
                padding: 9px;
            }

            QPushButton {
                background-color: #183A50;
                color: #E5EDF8;
                border: 1px solid #37627E;
                border-radius: 7px;
                padding: 8px 18px;
                min-height: 32px;
                font-weight: 700;
            }

            QPushButton:hover {
                background-color: #24506A;
                border-color: #70D1FF;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        heading = QLabel("ACTIVITY DETAILS")
        heading.setStyleSheet("""
            color: #FFFFFF;
            font-size: 18px;
            font-weight: 800;
        """)
        layout.addWidget(heading)

        action = (
            self.activity.get("action")
            or self.activity.get("event_type")
            or "Activity"
        )

        action_label = QLabel(str(action))
        action_label.setWordWrap(True)
        action_label.setStyleSheet("""
            color: #66C7F4;
            font-size: 15px;
            font-weight: 700;
        """)
        layout.addWidget(action_label)

        preferred_fields = [
            ("category", "Category"),
            ("description", "Description"),
            ("university_name", "University"),
            ("entity_name", "Entity"),
            ("university_id", "University ID"),
            ("related_entity", "Related Entity"),
            ("related_record_id", "Related Record ID"),
            ("gmail_draft_id", "Gmail Draft ID"),
            ("event_timestamp", "Date / Time"),
            ("id", "Event ID"),
        ]

        form = QFormLayout()
        form.setSpacing(11)

        displayed = {
            "action",
            "event_type",
            "metadata",
        }

        for key, label_text in preferred_fields:
            value = self.activity.get(key)

            if value is None or value == "":
                continue

            label = QLabel(label_text)
            label.setStyleSheet("""
                color: #9FB1C9;
                font-size: 12px;
                font-weight: 600;
            """)

            value_label = QLabel(str(value))
            value_label.setWordWrap(True)
            value_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            value_label.setStyleSheet("""
                color: #E5EDF8;
                font-size: 12px;
            """)

            form.addRow(label, value_label)
            displayed.add(key)

        layout.addLayout(form)

        remaining = {
            key: value
            for key, value in self.activity.items()
            if key not in displayed
        }

        if remaining:
            metadata_heading = QLabel("ADDITIONAL INFORMATION")
            metadata_heading.setStyleSheet("""
                color: #FFFFFF;
                font-size: 12px;
                font-weight: 800;
            """)
            layout.addWidget(metadata_heading)

            metadata_view = QTextEdit()
            metadata_view.setReadOnly(True)
            metadata_view.setPlainText(
                json.dumps(
                    remaining,
                    indent=4,
                    ensure_ascii=False,
                    default=str,
                )
            )
            layout.addWidget(metadata_view, 1)

        buttons = QHBoxLayout()
        buttons.addStretch()

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)

        buttons.addWidget(close_button)
        layout.addLayout(buttons)


# =============================================================
# ANIMATED KPI NUMBER
# =============================================================

class AnimatedNumber(QLabel):

    def __init__(self, value=0, parent=None):
        super().__init__(f"{int(value):,}", parent)

        self._value = int(value)
        self._target_value = int(value)
        self._animation = None

    def set_animated_value(self, target):

        target = max(0, int(target))

        if target == self._target_value:
            return

        if self._animation is not None:
            self._animation.stop()
            self._animation.deleteLater()
            self._animation = None

        start = self._value
        self._target_value = target

        if start == target:
            self._value = target
            self.setText(f"{target:,}")
            return

        animation = QVariantAnimation(self)
        animation.setStartValue(start)
        animation.setEndValue(target)
        animation.setDuration(KPI_ANIMATION_DURATION)
        animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        animation.valueChanged.connect(
            self._update_value
        )

        animation.finished.connect(
            lambda a=animation, t=target:
                self._finish_animation(a, t)
        )

        self._animation = animation
        animation.start()

    def _update_value(self, value):
        self._value = int(value)
        self.setText(f"{self._value:,}")

    def _finish_animation(self, animation, target):

        self._value = int(target)
        self._target_value = int(target)
        self.setText(f"{self._value:,}")

        if self._animation is animation:
            self._animation = None

        animation.deleteLater()

    def reset_to_zero(self):

        if self._animation is not None:
            self._animation.stop()
            self._animation.deleteLater()
            self._animation = None

        self._value = 0
        self._target_value = 0
        self.setText("0")


# =============================================================
# ACTIVITY HISTORY PAGE
# =============================================================

class ActivityHistoryPage(QWidget):

    def __init__(self, database, activity_logger, parent=None):
        super().__init__(parent)

        self.database = database
        self.activity_logger = activity_logger

        self.activities = []
        self.filtered_activities = []
        self.visible_page_records = []

        self.current_page = 1
        self.page_size = 10

        self._applied_filter_state = {}

        self._build_ui()
        self._save_filter_state()
        self.refresh()

    # =========================================================
    # NOTIFICATIONS AND CONFIRMATIONS
    # =========================================================

    def show_notification(
        self,
        title,
        message,
        notification_type="success",
    ):
        GlassNotificationDialog(
            title,
            message,
            notification_type,
            self,
        ).exec()

    def confirm_action(
        self,
        title,
        message,
        confirm_text="Confirm",
        danger=False,
    ):
        dialog = CustomConfirmationDialog(
            title,
            message,
            confirm_text=confirm_text,
            danger=danger,
            parent=self,
        )

        dialog.exec()
        return dialog.confirmed

    # =========================================================
    # BUTTON HELPERS
    # =========================================================

    @staticmethod
    def _style_button(button, background="#14253A", danger=False):

        if danger:
            button.setStyleSheet("""
                QPushButton {
                    background-color: #542B36;
                    color: #FFE8EC;
                    border: 1px solid #874553;
                    border-radius: 7px;
                    padding: 7px 13px;
                    font-weight: 600;
                }

                QPushButton:hover {
                    background-color: #713747;
                    border-color: #FF788B;
                }

                QPushButton:disabled {
                    color: #927780;
                    background-color: #30212A;
                    border-color: #49313A;
                }
            """)
        else:
            button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {background};
                    color: #E5EDF8;
                    border: 1px solid #34465D;
                    border-radius: 7px;
                    padding: 7px 13px;
                    font-weight: 600;
                }}

                QPushButton:hover {{
                    background-color: #20364F;
                    border-color: #70D1FF;
                }}

                QPushButton:disabled {{
                    color: #64748B;
                    background-color: #111D2D;
                    border-color: #26364A;
                }}
            """)

        button.setMinimumHeight(36)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    @staticmethod
    def _set_button_icon(button, icon_name, color="#DCE7F5"):

        button.setIcon(
            make_icon(icon_name, color, 18)
        )
        button.setIconSize(QSize(18, 18))

    def _create_button(
        self,
        text,
        icon,
        background="#14253A",
        danger=False,
    ):
        button = QPushButton(text)

        self._style_button(
            button,
            background,
            danger,
        )

        self._set_button_icon(button, icon)
        return button

    @staticmethod
    def _style_combo(combo):

        combo.setMinimumHeight(36)

        combo.setStyleSheet("""
            QComboBox {
                background-color: #14253A;
                color: #E5EDF8;
                border: 1px solid #34465D;
                border-radius: 7px;
                padding: 5px 10px;
            }

            QComboBox:hover {
                border-color: #70D1FF;
            }

            QComboBox QAbstractItemView {
                background-color: #14253A;
                color: #E5EDF8;
                selection-background-color: #244966;
                border: 1px solid #34465D;
            }
        """)

    @staticmethod
    def _style_date_edit(widget):

        widget.setMinimumHeight(36)

        widget.setStyleSheet("""
            QDateEdit {
                background-color: #14253A;
                color: #E5EDF8;
                border: 1px solid #34465D;
                border-radius: 7px;
                padding: 5px 9px;
            }

            QDateEdit:hover {
                border-color: #70D1FF;
            }
        """)

    # =========================================================
    # BUILD UI
    # =========================================================

    def _build_ui(self):

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # -----------------------------------------------------
        # KPI CARDS
        # -----------------------------------------------------

        kpi_layout = QGridLayout()
        kpi_layout.setSpacing(13)

        self.total_events_value = self._create_kpi_card(
            "TOTAL EVENTS",
            "All recorded application activities",
            "history",
            "#66C7F4",
            0,
            kpi_layout,
        )

        self.today_events_value = self._create_kpi_card(
            "TODAY'S EVENTS",
            "Activities recorded today",
            "calendar",
            "#55D6A3",
            1,
            kpi_layout,
        )

        layout.addLayout(kpi_layout)

        # -----------------------------------------------------
        # SEARCH
        # -----------------------------------------------------

        search_row = QHBoxLayout()
        search_row.setSpacing(9)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search activity, university, description, or record ID..."
        )
        self.search_input.setMinimumHeight(42)
        self.search_input.setClearButtonEnabled(True)

        self.search_input.setStyleSheet("""
            QLineEdit {
                background-color: #14253A;
                color: #E5EDF8;
                border: 1px solid #34465D;
                border-radius: 7px;
                padding: 8px 12px;
                font-size: 12px;
            }

            QLineEdit:focus {
                border: 1px solid #70D1FF;
            }
        """)

        self.search_button = self._create_button(
            "Search",
            "search",
            "#183A50",
        )
        self.search_button.setMinimumHeight(42)
        self.search_button.clicked.connect(self.apply_filters)

        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(self.search_button)

        layout.addLayout(search_row)

        # -----------------------------------------------------
        # FILTERS
        # -----------------------------------------------------

        filter_row = QHBoxLayout()
        filter_row.setSpacing(9)

        self.category_filter = QComboBox()
        self.category_filter.addItems(CATEGORY_OPTIONS)
        self._style_combo(self.category_filter)

        self.from_date = QDateEdit()
        self.from_date.setCalendarPopup(True)
        self.from_date.setDisplayFormat("dd MMM yyyy")
        self.from_date.setDate(QDate(2000, 1, 1))
        self._style_date_edit(self.from_date)

        self.to_date = QDateEdit()
        self.to_date.setCalendarPopup(True)
        self.to_date.setDisplayFormat("dd MMM yyyy")
        self.to_date.setDate(QDate.currentDate())
        self._style_date_edit(self.to_date)

        filter_row.addWidget(self.category_filter, 2)
        filter_row.addWidget(self.from_date, 1)
        filter_row.addWidget(self.to_date, 1)

        layout.addLayout(filter_row)

        # -----------------------------------------------------
        # ACTIONS
        # -----------------------------------------------------

        action_row = QHBoxLayout()
        action_row.setSpacing(8)

        self.apply_button = self._create_button(
            "Apply", "check", "#183A50"
        )
        self.apply_button.clicked.connect(self.apply_filters)

        self.reset_button = self._create_button(
            "Reset", "refresh", "#273447"
        )
        self.reset_button.clicked.connect(self.reset_filters)

        self.cancel_button = self._create_button(
            "Cancel", "x", "#273447"
        )
        self.cancel_button.clicked.connect(self.cancel_filters)

        self.import_button = self._create_button(
            "Import", "file-input", "#183A50"
        )
        self.import_button.clicked.connect(self.import_history)

        self.export_button = self._create_button(
            "Export", "file-output", "#24503F"
        )
        self.export_button.clicked.connect(self.export_history)

        self.clear_button = self._create_button(
            "Clear History",
            "trash-2",
            "#542B36",
            danger=True,
        )
        self.clear_button.clicked.connect(self.clear_history)

        for button in (
            self.import_button,
            self.export_button,
            self.clear_button,
        ):
            button.setFixedSize(132, 39)

        action_row.addWidget(self.apply_button)
        action_row.addWidget(self.reset_button)
        action_row.addWidget(self.cancel_button)
        action_row.addStretch()
        action_row.addWidget(self.import_button)
        action_row.addWidget(self.export_button)
        action_row.addWidget(self.clear_button)

        layout.addLayout(action_row)

        # -----------------------------------------------------
        # TABLE PANEL
        # -----------------------------------------------------

        panel = QFrame()
        panel.setObjectName("GlassPanel")

        panel.setStyleSheet("""
            QFrame#GlassPanel {
                background-color: #111D2D;
                border: 1px solid #26384D;
                border-radius: 10px;
            }
        """)

        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(14, 13, 14, 12)
        panel_layout.setSpacing(10)

        table_header = QHBoxLayout()

        table_heading = QLabel("ACTIVITY HISTORY")
        table_heading.setStyleSheet("""
            color: #FFFFFF;
            font-size: 14px;
            font-weight: 800;
            background: transparent;
            border: none;
        """)

        self.result_label = QLabel("0 records")
        self.result_label.setStyleSheet("""
            color: #8FA4BC;
            font-size: 11px;
            background: transparent;
            border: none;
        """)

        table_header.addWidget(table_heading)
        table_header.addStretch()
        table_header.addWidget(self.result_label)

        panel_layout.addLayout(table_header)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels([
            "DATE / TIME",
            "ACTIVITY",
        ])

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(
            TABLE_ROW_HEIGHT
        )

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.ResizeToContents,
        )

        header.setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.Stretch,
        )

        self.table.horizontalHeaderItem(1).setTextAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter
        )

        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #111D2D;
                color: #E5EDF8;
                border: none;
                outline: none;
                selection-background-color: #20364F;
                selection-color: #FFFFFF;
                font-size: 12px;
            }

            QHeaderView::section {
                background-color: #172638;
                color: #8FA8C2;
                border: none;
                border-bottom: 1px solid #26384D;
                padding: 11px 10px;
                font-size: 10px;
                font-weight: 800;
            }

            QTableWidget::item {
                border: none;
                border-bottom: 1px solid #1C2B3D;
                padding: 5px 8px;
            }

            QTableWidget::item:selected {
                background-color: #20364F;
            }

            QScrollBar:vertical {
                background: #111D2D;
                width: 9px;
                margin: 0;
            }

            QScrollBar::handle:vertical {
                background: #344B64;
                border-radius: 4px;
                min-height: 25px;
            }

            QScrollBar::handle:vertical:hover {
                background: #55718F;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0;
            }
        """)

        self.table.cellDoubleClicked.connect(
            self.show_activity_details
        )

        panel_layout.addWidget(self.table, 1)

        # -----------------------------------------------------
        # PAGINATION
        # -----------------------------------------------------

        pagination = QHBoxLayout()
        pagination.setSpacing(8)

        self.previous_button = QPushButton("←  Previous")
        self._style_button(self.previous_button)
        self.previous_button.clicked.connect(self.previous_page)

        self.page_label = QLabel("Page 1 of 1")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_label.setMinimumWidth(110)
        self.page_label.setStyleSheet("""
            color: #A7BBD0;
            font-size: 11px;
            background: transparent;
            border: none;
        """)

        self.next_button = QPushButton("Next  →")
        self._style_button(self.next_button)
        self.next_button.clicked.connect(self.next_page)

        pagination.addStretch()
        pagination.addWidget(self.previous_button)
        pagination.addWidget(self.page_label)
        pagination.addWidget(self.next_button)

        panel_layout.addLayout(pagination)
        layout.addWidget(panel, 1)

    # =========================================================
    # KPI CARD
    # =========================================================

    def _create_kpi_card(
        self,
        title,
        description,
        icon,
        accent,
        column,
        grid,
    ):

        card = QFrame()
        card.setObjectName("ActivityKpiCard")
        card.setFixedHeight(KPI_CARD_HEIGHT)

        card.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        card.setStyleSheet("""
            QFrame#ActivityKpiCard {
                background-color: #172334;
                border: 1px solid #26384D;
                border-radius: 12px;
            }
        """)

        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 14, 0)
        card_layout.setSpacing(10)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        accent_rail = QFrame()
        accent_rail.setFixedWidth(4)
        accent_rail.setStyleSheet(f"""
            QFrame {{
                background-color: {accent};
                border: none;
                border-top-left-radius: 12px;
                border-bottom-left-radius: 12px;
            }}
        """)

        icon_label = QLabel()
        icon_label.setFixedSize(40, 40)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_label.setPixmap(
            make_icon(icon, accent, 25).pixmap(QSize(25, 25))
        )

        icon_label.setStyleSheet("""
            QLabel {
                background-color: #20364A;
                border: none;
                border-radius: 10px;
            }
        """)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(3)
        text_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        title_label = QLabel(title)
        title_label.setStyleSheet("""
            color: #E5EDF8;
            background: transparent;
            border: none;
            font-size: 13px;
            font-weight: 800;
        """)

        description_label = QLabel(description)
        description_label.setStyleSheet("""
            color: #9AAFC5;
            background: transparent;
            border: none;
            font-size: 11px;
        """)

        text_layout.addWidget(title_label)
        text_layout.addWidget(description_label)

        value_label = AnimatedNumber(0)
        value_label.setMinimumWidth(75)
        value_label.setAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter
        )

        value_label.setStyleSheet(f"""
            color: {accent};
            background: transparent;
            border: none;
            font-size: 27px;
            font-weight: 800;
        """)

        card_layout.addWidget(accent_rail)
        card_layout.addSpacing(7)
        card_layout.addWidget(icon_label)
        card_layout.addLayout(text_layout, 1)
        card_layout.addWidget(value_label)

        grid.addWidget(card, 0, column)

        return value_label

    # =========================================================
    # TIMESTAMP HELPERS
    # =========================================================

    @staticmethod
    def _parse_timestamp(value):

        if isinstance(value, datetime):
            return value

        if isinstance(value, date):
            return datetime.combine(value, datetime.min.time())

        if not value:
            return None

        text = str(value).strip()

        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%d",
            "%d/%m/%Y %H:%M:%S",
            "%d/%m/%Y",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue

        try:
            return datetime.fromisoformat(
                text.replace("Z", "+00:00")
            )
        except ValueError:
            return None

    @staticmethod
    def _qdate_to_date(value):
        return date(
            value.year(),
            value.month(),
            value.day(),
        )

    # =========================================================
    # ACTIVITY CATEGORY
    # =========================================================

    @staticmethod
    def _get_category(activity):

        explicit = str(
            activity.get("category") or ""
        ).strip().lower()

        mappings = {
            "university": "Universities",
            "universities": "Universities",
            "template": "Email Templates",
            "email template": "Email Templates",
            "email templates": "Email Templates",
            "bulk email": "Bulk Email",
            "campaign": "Bulk Email",
            "gmail draft": "Drafts Emails",
            "Drafts Emails": "Drafts Emails",
            "draft": "Drafts Emails",
            "email": "Email",
            "gmail": "Gmail Connection",
            "gmail connection": "Gmail Connection",
            "application": "Application",
        }

        if explicit:
            return mappings.get(explicit, explicit.title())

        searchable = " ".join(
            str(activity.get(key) or "")
            for key in ("action", "event_type", "description")
        ).lower()

        if "university" in searchable:
            return "Universities"

        if "template" in searchable:
            return "Email Templates"

        if "campaign" in searchable or "bulk email" in searchable:
            return "Bulk Email"

        if "draft" in searchable:
            return "Drafts Emails"

        if "gmail" in searchable or "sync" in searchable:
            return "Gmail Connection"

        if any(
            word in searchable
            for word in ("sent", "sending", "reply", "email")
        ):
            return "Email"

        return "Application"

    @staticmethod
    def _get_action_name(activity):
        return (
            activity.get("action")
            or activity.get("event_type")
            or "Activity"
        )

    @staticmethod
    def _get_entity_name(activity):

        metadata = activity.get("metadata")

        if not isinstance(metadata, dict):
            metadata = {}

        candidates = [
            activity.get("entity_name"),
            activity.get("related_entity"),
            metadata.get("entity_name"),
            metadata.get("university_name"),
            activity.get("university_name"),
        ]

        for candidate in candidates:
            if (
                candidate
                and str(candidate).strip().lower() != "application"
            ):
                return str(candidate)

        return "Application"

    @staticmethod
    def _get_activity_color(action):

        text = str(action or "").lower()

        priorities = [
            ("failed", "failed"),
            ("error", "error"),
            ("deleted", "deleted"),
            ("declined", "declined"),
            ("accepted", "accepted"),
            ("reply", "reply"),
            ("sent", "sent"),
            ("university", "university"),
            ("template", "template"),
            ("campaign", "campaign"),
            ("bulk", "bulk"),
            ("draft", "draft"),
            ("gmail", "gmail"),
            ("email", "email"),
        ]

        for keyword, color_key in priorities:
            if keyword in text:
                return ACTIVITY_COLORS[color_key]

        return ACTIVITY_COLORS["default"]

    # =========================================================
    # REFRESH
    # =========================================================

    def refresh(self):

        try:
            records = self.activity_logger.get_all_history()

            self.activities = [
                dict(record)
                for record in (records or [])
            ]

            self.activities.sort(
                key=lambda item: (
                    self._parse_timestamp(
                        item.get("event_timestamp")
                    ) or datetime.min,
                    int(item.get("id") or 0),
                ),
                reverse=True,
            )

            self._update_kpis()
            self.apply_filters()

        except Exception as error:

            self.activities = []
            self.filtered_activities = []
            self.visible_page_records = []

            self._update_kpis()
            self._populate_current_page()

            self.result_label.setText(
                f"Unable to load activity history: {error}"
            )

    def _update_kpis(self):

        today = date.today()
        today_count = 0

        for activity in self.activities:

            timestamp = self._parse_timestamp(
                activity.get("event_timestamp")
            )

            if timestamp and timestamp.date() == today:
                today_count += 1

        self.total_events_value.set_animated_value(
            len(self.activities)
        )

        self.today_events_value.set_animated_value(
            today_count
        )

    def _restart_kpi_animations(self):

        self.total_events_value.reset_to_zero()
        self.today_events_value.reset_to_zero()

        self._update_kpis()

    # =========================================================
    # FILTER STATE
    # =========================================================

    def _read_filter_state(self):

        return {
            "search": self.search_input.text(),
            "category": self.category_filter.currentText(),
            "from_date": self.from_date.date(),
            "to_date": self.to_date.date(),
        }

    def _save_filter_state(self):
        self._applied_filter_state = self._read_filter_state()

    def _restore_filter_state(self):

        state = self._applied_filter_state

        self.search_input.setText(state.get("search", ""))

        category = state.get("category", "All Categories")
        index = self.category_filter.findText(category)

        self.category_filter.setCurrentIndex(max(0, index))

        self.from_date.setDate(
            state.get("from_date", QDate(2000, 1, 1))
        )

        self.to_date.setDate(
            state.get("to_date", QDate.currentDate())
        )

    # =========================================================
    # FILTERING
    # =========================================================

    def apply_filters(self):

        state = self._read_filter_state()

        start_date = self._qdate_to_date(state["from_date"])
        end_date = self._qdate_to_date(state["to_date"])

        if start_date > end_date:
            self.show_notification(
                "Invalid Date Range",
                "The From Date cannot be later than the To Date.",
                "error",
            )
            return

        query = state["search"].strip().lower()
        selected_category = state["category"]

        filtered = []

        for activity in self.activities:

            metadata = activity.get("metadata")

            if isinstance(metadata, dict):
                metadata_text = json.dumps(
                    metadata,
                    ensure_ascii=False,
                    default=str,
                )
            else:
                metadata_text = str(metadata or "")

            searchable_parts = [
                str(activity.get("action") or ""),
                str(activity.get("event_type") or ""),
                str(activity.get("description") or ""),
                str(activity.get("university_name") or ""),
                str(activity.get("entity_name") or ""),
                str(activity.get("related_entity") or ""),
                str(activity.get("related_record_id") or ""),
                str(activity.get("gmail_draft_id") or ""),
                str(activity.get("university_id") or ""),
                str(activity.get("category") or ""),
                metadata_text,
            ]

            searchable = " ".join(searchable_parts).lower()

            if query and query not in searchable:
                continue

            category = self._get_category(activity)

            if (
                selected_category != "All Categories"
                and category != selected_category
            ):
                continue

            timestamp = self._parse_timestamp(
                activity.get("event_timestamp")
            )

            if timestamp:
                if not start_date <= timestamp.date() <= end_date:
                    continue

            filtered.append(activity)

        self.filtered_activities = filtered
        self.current_page = 1

        self._save_filter_state()
        self._populate_current_page()

    def reset_filters(self):

        self.search_input.clear()
        self.category_filter.setCurrentIndex(0)
        self.from_date.setDate(QDate(2000, 1, 1))
        self.to_date.setDate(QDate.currentDate())

        self.apply_filters()

    def cancel_filters(self):

        self._restore_filter_state()
        self.apply_filters()

    # =========================================================
    # RESPONSIVE PAGINATION AND KPI ANIMATION
    # =========================================================

    def resizeEvent(self, event):

        super().resizeEvent(event)

        QTimer.singleShot(
            0,
            self._update_page_size_from_height,
        )

    def showEvent(self, event):

        super().showEvent(event)

        QTimer.singleShot(
            0,
            self._restart_kpi_animations,
        )

        QTimer.singleShot(
            0,
            self._update_page_size_from_height,
        )

    def _update_page_size_from_height(self):

        if not hasattr(self, "table"):
            return

        viewport_height = self.table.viewport().height()

        if viewport_height <= 0:
            return

        calculated_size = max(
            1,
            viewport_height // TABLE_ROW_HEIGHT,
        )

        if calculated_size == self.page_size:
            return

        self.page_size = calculated_size
        self.current_page = 1

        self._populate_current_page()

    # =========================================================
    # TABLE
    # =========================================================

    def _populate_current_page(self):

        self.table.setRowCount(0)

        total = len(self.filtered_activities)

        total_pages = max(
            1,
            (total + self.page_size - 1) // self.page_size,
        )

        self.current_page = min(
            max(1, self.current_page),
            total_pages,
        )

        start = (self.current_page - 1) * self.page_size
        end = min(start + self.page_size, total)

        self.visible_page_records = self.filtered_activities[start:end]

        for activity in self.visible_page_records:

            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setRowHeight(row, TABLE_ROW_HEIGHT)

            timestamp = self._parse_timestamp(
                activity.get("event_timestamp")
            )

            if timestamp:
                date_text = timestamp.strftime(
                    "%d %b %Y  |  %I:%M:%S %p"
                )
            else:
                date_text = str(
                    activity.get("event_timestamp") or "—"
                )

            date_item = QTableWidgetItem(date_text)

            date_item.setTextAlignment(
                Qt.AlignmentFlag.AlignLeft
                | Qt.AlignmentFlag.AlignVCenter
            )

            date_item.setForeground(QColor("#9FB1C9"))

            self.table.setItem(row, 0, date_item)

            action = self._get_action_name(activity)
            entity_name = self._get_entity_name(activity)
            accent = self._get_activity_color(action)

            activity_widget = QWidget()
            activity_widget.setStyleSheet(
                "background: transparent; border: none;"
            )

            activity_layout = QVBoxLayout(activity_widget)
            activity_layout.setContentsMargins(8, 3, 10, 3)
            activity_layout.setSpacing(2)
            activity_layout.setAlignment(
                Qt.AlignmentFlag.AlignRight
                | Qt.AlignmentFlag.AlignVCenter
            )

            action_label = QLabel(str(action))
            action_label.setAlignment(
                Qt.AlignmentFlag.AlignRight
                | Qt.AlignmentFlag.AlignVCenter
            )

            action_label.setStyleSheet(f"""
                color: {accent};
                background: transparent;
                border: none;
                font-size: 12px;
                font-weight: 700;
            """)

            entity_label = QLabel(str(entity_name))
            entity_label.setAlignment(
                Qt.AlignmentFlag.AlignRight
                | Qt.AlignmentFlag.AlignVCenter
            )

            entity_label.setStyleSheet("""
                color: #8FA4BC;
                background: transparent;
                border: none;
                font-size: 10px;
            """)

            entity_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )

            activity_layout.addWidget(action_label)
            activity_layout.addWidget(entity_label)

            self.table.setCellWidget(
                row,
                1,
                activity_widget,
            )

        self.result_label.setText(
            f"{total:,} record(s) found"
        )

        self.page_label.setText(
            f"Page {self.current_page} of {total_pages}"
        )

        self.previous_button.setEnabled(
            self.current_page > 1
        )

        self.next_button.setEnabled(
            self.current_page < total_pages
        )

    # =========================================================
    # PAGE NAVIGATION
    # =========================================================

    def previous_page(self):

        if self.current_page > 1:
            self.current_page -= 1
            self._populate_current_page()

    def next_page(self):

        total_pages = max(
            1,
            (
                len(self.filtered_activities)
                + self.page_size - 1
            ) // self.page_size,
        )

        if self.current_page < total_pages:
            self.current_page += 1
            self._populate_current_page()

    # =========================================================
    # ACTIVITY DETAILS
    # =========================================================

    def show_activity_details(self, row, column):

        if not 0 <= row < len(self.visible_page_records):
            return

        dialog = ActivityDetailsDialog(
            self.visible_page_records[row],
            self,
        )

        dialog.exec()

    # =========================================================
    # EXPORT FILE SELECTION
    # =========================================================

    def _select_transfer_file(self, operation):

        if operation != "export":
            return None, None

        # Keep the existing format-selection dialog.
        format_dialog = FormatSelectionDialog(
            operation,
            self,
        )

        if format_dialog.exec() != QDialog.DialogCode.Accepted:
            return None, None

        selected_format = format_dialog.selected_format

        if selected_format not in SUPPORTED_FORMATS:
            return None, None

        extension = SUPPORTED_FORMATS[selected_format]["extension"]

        file_filters = {
            "CSV File": "CSV Files (*.csv)",
            "Excel Workbook": "Excel Workbooks (*.xlsx)",
            "PDF Document": "PDF Documents (*.pdf)",
        }

        file_filter = file_filters[selected_format]

        # Native Windows Save dialog.
        # Do not set DontUseNativeDialog.
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Activity History",
            f"activity_history{extension}",
            file_filter,
        )

        if not path:
            return None, None

        path = Path(path)

        if path.suffix.lower() != extension:
            path = path.with_suffix(extension)

        return selected_format, path

    # =========================================================
    # EXPORT
    # =========================================================

    def export_history(self):

        if not self.filtered_activities:
            self.show_notification(
                "Nothing to Export",
                "There are no activity records to export.",
                "error",
            )
            return

        selected_format, path = self._select_transfer_file("export")

        if path is None:
            return

        extension = SUPPORTED_FORMATS[selected_format]["extension"]

        if path.suffix.lower() != extension:
            path = path.with_suffix(extension)

        if path.exists():

            confirmed = self.confirm_action(
                "Overwrite Existing File",
                (
                    "The selected file already exists:\n\n"
                    f"{path}\n\n"
                    "Do you want to replace it?"
                ),
                confirm_text="Overwrite",
                danger=True,
            )

            if not confirmed:
                return

        try:
            export_records(
                records=self.filtered_activities,
                fields=ACTIVITY_FIELDS,
                file_path=path,
                title="University Outreach Activity History",
                schema=ACTIVITY_SCHEMA,
            )

        except Exception as error:
            self.show_notification(
                "Export Failed",
                str(error),
                "error",
            )
            return

        self.show_notification(
            "Export Completed",
            (
                f"Successfully exported "
                f"{len(self.filtered_activities):,} activity record(s)."
                f"\n\nSaved to:\n{path}"
            ),
            "success",
        )

    # =========================================================
    # IMPORT
    # =========================================================

    def import_history(self):

        file_filter = (
            "Supported Files (*.csv *.xlsx *.pdf);;"
            "CSV Files (*.csv);;"
            "Excel Workbooks (*.xlsx);;"
            "PDF Documents (*.pdf)"
        )

        # Native Windows Open dialog.
        # No custom FileBrowserDialog is used.
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Activity History",
            "",
            file_filter,
        )

        if not path:
            return

        path = Path(path)

        try:
            imported = read_records(
                path,
                ACTIVITY_SCHEMA,
            )

        except Exception as error:
            self.show_notification(
                "Import Failed",
                str(error),
                "error",
            )
            return

        records = []

        for row_number, record in imported:

            if not isinstance(record, dict):
                continue

            normalized = {
                str(key).strip(): value
                for key, value in record.items()
                if key is not None
            }

            has_activity = any(
                normalized.get(key)
                for key in (
                    "action",
                    "event_type",
                    "activity",
                )
            )

            if has_activity:
                records.append(normalized)

        if not records:
            self.show_notification(
                "No Valid Records",
                "The selected file does not contain valid activity records.",
                "error",
            )
            return

        confirmed = self.confirm_action(
            "Confirm Import",
            (
                f"Found {len(records):,} activity record(s).\n\n"
                "Import these records into the persistent activity log?"
            ),
            confirm_text="Import",
        )

        if not confirmed:
            return

        importer = getattr(
            self.activity_logger,
            "import_history",
            None,
        )

        if not callable(importer):
            importer = getattr(
                self.database,
                "import_activity_history",
                None,
            )

        if not callable(importer):
            self.show_notification(
                "Import Not Available",
                (
                    "Persistent activity-history import is not "
                    "implemented in the current ActivityLogger or "
                    "database module. No records were inserted."
                ),
                "error",
            )
            return

        try:
            result = importer(records)

            imported_count = (
                result
                if isinstance(result, int)
                else len(records)
            )

            self.refresh()

        except Exception as error:
            self.show_notification(
                "Import Failed",
                str(error),
                "error",
            )
            return

        self.show_notification(
            "Import Completed",
            f"Imported {imported_count:,} activity record(s).",
            "success",
        )

    # =========================================================
    # CLEAR HISTORY
    # =========================================================

    def clear_history(self):

        if not self.activities:
            self.show_notification(
                "Activity History",
                "There are no activity records to clear.",
                "error",
            )
            return

        confirmed = self.confirm_action(
            "Clear Activity History",
            (
                "This will permanently delete ALL activity history "
                "records from the application database.\n\n"
                "This action cannot be undone."
            ),
            confirm_text="Clear History",
            danger=True,
        )

        if not confirmed:
            return

        clearer = getattr(
            self.activity_logger,
            "clear_history",
            None,
        )

        if not callable(clearer):
            self.show_notification(
                "Clear Not Available",
                (
                    "Persistent history clearing is not implemented "
                    "in the current ActivityLogger."
                ),
                "error",
            )
            return

        try:
            result = clearer()

        except Exception as error:
            self.show_notification(
                "Clear Failed",
                str(error),
                "error",
            )
            return

        self.activities = []
        self.filtered_activities = []
        self.visible_page_records = []
        self.current_page = 1

        self._update_kpis()
        self._populate_current_page()
        self._save_filter_state()

        deleted_count = (
            result if isinstance(result, int) else 0
        )

        self.show_notification(
            "History Cleared",
            f"Successfully cleared {deleted_count:,} activity record(s).",
            "success",
        )
