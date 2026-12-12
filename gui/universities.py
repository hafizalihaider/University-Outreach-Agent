
import base64
import csv
import io
import json
import os
import re

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QLineEdit,
    QTextEdit,
    QDialog,
    QFormLayout,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QComboBox,
    QCheckBox,
    QListWidget,
    QListWidgetItem,
    QFileDialog,
)

from database import STATUSES

# Keep the status palette inside this module; no separate GUI color file is required.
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
DEFAULT_STATUS_COLOR = "#8294AA"


class TickCheckBox(QCheckBox):
    """Custom checkbox with a consistently visible tick."""

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        size = 16
        x = 0
        y = (self.height() - size) // 2

        checked = self.isChecked()

        painter.setPen(QPen(
            QColor("#68C9FF" if checked else "#69839D"), 1.2
        ))
        painter.setBrush(QColor(
            "#39A9E8" if checked else "#102137"
        ))
        painter.drawRoundedRect(x, y, size, size, 3, 3)

        if checked:
            painter.setPen(QPen(QColor("#FFFFFF"), 2.2))
            painter.drawLine(x + 3, y + 8, x + 6, y + 11)
            painter.drawLine(x + 6, y + 11, x + 13, y + 4)

        if self.text():
            painter.setPen(QColor("#B7C9DE"))
            painter.setFont(self.font())

            flags = int(
                Qt.AlignmentFlag.AlignVCenter
                | Qt.AlignmentFlag.AlignLeft
            )

            painter.drawText(
                24, 0, self.width() - 24, self.height(),
                flags, self.text()
            )

        painter.end()


try:
    from gui.icons import make_icon
except ImportError:
    try:
        from icons import make_icon
    except ImportError:
        make_icon = None


ALL_COUNTRIES = "All Countries"
ALL_STATUSES = "All Statuses"
TABLE_ROW_HEIGHT = 48

EXPORT_FIELDS = [
    "country",
    "university_name",
    "website",
    "email",
    "tuition_fees",
    "host_courses",
    "uet_remaining_courses",
    "current_status",
    "added_at",
    "updated_at",
]

EXPORT_HEADERS = [
    "Country",
    "University Name",
    "Website",
    "Email Address",
    "Tuition Fees",
    "Host University Courses",
    "UET Courses After Return",
    "Current Status",
    "Date Added",
    "Last Updated",
]

PDF_METADATA_PREFIX = "UNIVERSITY_OUTREACH_DATA_V1:"

SUPPORTED_FORMATS = {
    "CSV File": {
        "extension": ".csv",
        "filter": "*.csv",
    },
    "Excel Workbook": {
        "extension": ".xlsx",
        "filter": "*.xlsx",
    },
    "PDF Document": {
        "extension": ".pdf",
        "filter": "*.pdf",
    },
}


# =============================================================
# SHARED UI HELPERS
# =============================================================

def apply_icon(button, icon_name, tooltip=None):
    if make_icon is not None:
        try:
            button.setIcon(make_icon(icon_name))
        except Exception:
            pass

    if tooltip:
        button.setToolTip(tooltip)

    button.setCursor(Qt.CursorShape.PointingHandCursor)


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
    button.setMinimumHeight(38)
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
        QPushButton:pressed {{
            background-color: {border};
        }}
        QPushButton:disabled {{
            background-color: #172538;
            border: 1px solid #29394D;
            color: #62758B;
        }}
    """)


# =============================================================
# CUSTOM APPLICATION DIALOG BASE
# =============================================================

class GlassDialog(QDialog):

    def __init__(self, parent=None, width=450):
        super().__init__(parent)

        self.setModal(True)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )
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

    def add_action_buttons(
        self,
        confirm_text="Confirm",
        confirm_callback=None,
        danger=False
    ):
        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("Cancel")
        style_button(cancel)
        cancel.clicked.connect(self.reject)

        confirm = QPushButton(confirm_text)
        style_button(
            confirm,
            primary=not danger,
            danger=danger
        )

        if confirm_callback:
            confirm.clicked.connect(confirm_callback)

        buttons.addWidget(cancel)
        buttons.addWidget(confirm)
        self.panel_layout.addLayout(buttons)


# =============================================================
# CUSTOM NOTIFICATION / CONFIRMATION DIALOGS
# =============================================================

class GlassNotificationDialog(GlassDialog):

    def __init__(
        self,
        title,
        message,
        notification_type="success",
        parent=None
    ):
        super().__init__(parent, 440)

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
        self.panel_layout.addWidget(indicator)

        buttons = QHBoxLayout()
        buttons.addStretch()

        ok = QPushButton("OK")
        style_button(ok, primary=True)
        ok.clicked.connect(self.accept)

        buttons.addWidget(ok)
        self.panel_layout.addLayout(buttons)


class CustomConfirmationDialog(GlassDialog):

    def __init__(
        self,
        title,
        message,
        confirm_text="Confirm",
        danger=False,
        parent=None
    ):
        super().__init__(parent, 450)

        self.confirmed = False
        self.add_heading(title, message)

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("Cancel")
        style_button(cancel)
        cancel.clicked.connect(self.reject)

        confirm = QPushButton(confirm_text)
        style_button(
            confirm,
            primary=not danger,
            danger=danger
        )
        confirm.clicked.connect(self._confirm)

        buttons.addWidget(cancel)
        buttons.addWidget(confirm)
        self.panel_layout.addLayout(buttons)

    def _confirm(self):
        self.confirmed = True
        self.accept()


class FormatSelectionDialog(GlassDialog):

    def __init__(self, operation, parent=None):
        super().__init__(parent, 440)

        self.selected_format = None
        self.add_heading(
            "CHOOSE FILE FORMAT",
            f"Select the format you want to use to {operation} university records."
        )

        self.format_buttons = {}

        format_details = [
            ("CSV File", "CSV", "Plain-text spreadsheet data"),
            ("Excel Workbook", "XLSX", "Excel workbook with formatted columns"),
            ("PDF Document", "PDF", "Formatted university directory report"),
        ]

        for key, extension, description in format_details:
            button = QPushButton(
                f"{extension}   |   {description}"
            )
            button.setMinimumHeight(47)
            style_button(button)
            button.clicked.connect(
                lambda checked=False, value=key: self._choose(value)
            )
            self.panel_layout.addWidget(button)
            self.format_buttons[key] = button

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("Cancel")
        style_button(cancel)
        cancel.clicked.connect(self.reject)

        buttons.addWidget(cancel)
        self.panel_layout.addLayout(buttons)

    def _choose(self, selected_format):
        self.selected_format = selected_format
        self.accept()


# =============================================================
# CUSTOM IN-APP FILE BROWSER
# =============================================================

class FileBrowserDialog(GlassDialog):
    """
    Application-owned file browser.

    It does not invoke QFileDialog or any native operating-system
    file picker. Navigation, selection, filename entry and saving
    are all handled inside this dialog.
    """

    def __init__(
        self,
        mode="open",
        extension=".csv",
        parent=None,
        allowed_extensions=None
    ):
        super().__init__(parent, 760)

        self.mode = mode
        self.extension = extension.lower()
        self.allowed_extensions = tuple(
            item.lower() for item in (allowed_extensions or (self.extension,))
        )
        self.selected_path = None

        self.current_directory = Path.home()

        self._build_browser()
        self._refresh_directory()

    def _build_browser(self):
        title = (
            "SELECT FILE"
            if self.mode == "open"
            else "SAVE FILE"
        )

        subtitle = (
            "Navigate to the file you want to import."
            if self.mode == "open"
            else "Choose a folder and enter a filename for the export."
        )

        self.add_heading(title, subtitle)

        self.path_input = QLineEdit()
        self.path_input.setText(str(self.current_directory))
        self.path_input.setPlaceholderText("Current folder path...")
        self.path_input.returnPressed.connect(self._navigate_to_path)
        self.path_input.setStyleSheet(self._input_style())
        self.panel_layout.addWidget(self.path_input)

        navigation = QHBoxLayout()

        self.up_button = QPushButton("Up One Folder")
        style_button(self.up_button)
        apply_icon(self.up_button, "arrow-up", "Go to parent folder")
        self.up_button.clicked.connect(self._go_up)

        self.home_button = QPushButton("Home")
        style_button(self.home_button)
        apply_icon(self.home_button, "house", "Go to home folder")
        self.home_button.clicked.connect(self._go_home)

        self.refresh_button = QPushButton("Refresh")
        style_button(self.refresh_button)
        apply_icon(self.refresh_button, "refresh-cw", "Refresh folder contents")
        self.refresh_button.clicked.connect(self._refresh_directory)

        navigation.addWidget(self.up_button)
        navigation.addWidget(self.home_button)
        navigation.addWidget(self.refresh_button)
        navigation.addStretch()

        self.panel_layout.addLayout(navigation)

        self.file_list = QListWidget()
        self.file_list.setMinimumHeight(310)
        self.file_list.setStyleSheet("""
            QListWidget {
                background: #0C1929;
                border: 1px solid #2B4563;
                border-radius: 9px;
                color: #DCE7F5;
                padding: 6px;
                outline: none;
                font-size: 12px;
            }
            QListWidget::item {
                padding: 8px;
                border-radius: 5px;
            }
            QListWidget::item:hover {
                background: #1B3550;
            }
            QListWidget::item:selected {
                background: #245477;
                color: #FFFFFF;
            }
        """)
        self.file_list.itemDoubleClicked.connect(
            self._activate_item
        )
        self.file_list.itemClicked.connect(
            self._select_item
        )

        self.panel_layout.addWidget(self.file_list)

        self.filename_input = QLineEdit()
        self.filename_input.setStyleSheet(self._input_style())

        if self.mode == "save":
            self.filename_input.setText(
                f"university_directory{self.extension}"
            )
            self.filename_input.setPlaceholderText("Enter filename...")
        else:
            self.filename_input.setPlaceholderText(
                "Select a file from the list..."
            )

        self.panel_layout.addWidget(self.filename_input)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("""
            color: #F4BD65;
            font-size: 11px;
            background: transparent;
        """)
        self.panel_layout.addWidget(self.status_label)

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("Cancel")
        style_button(cancel)
        cancel.clicked.connect(self.reject)

        action = QPushButton(
            "Open File" if self.mode == "open" else "Save Here"
        )
        style_button(action, primary=True)
        action.clicked.connect(self._accept_selection)

        buttons.addWidget(cancel)
        buttons.addWidget(action)

        self.panel_layout.addLayout(buttons)

    @staticmethod
    def _input_style():
        return """
            QLineEdit {
                background: #14243A;
                border: 1px solid #29415D;
                border-radius: 8px;
                padding: 9px 11px;
                color: #E5EDF8;
                font-size: 12px;
            }
            QLineEdit:focus {
                border: 1px solid #45B9F2;
            }
        """

    def _set_directory(self, path):
        try:
            candidate = Path(path).expanduser().resolve()

            if not candidate.exists():
                self._show_status("The selected folder does not exist.")
                return

            if not candidate.is_dir():
                self._show_status("The selected path is not a folder.")
                return

            self.current_directory = candidate
            self.path_input.setText(str(candidate))
            self._refresh_directory()

        except (OSError, RuntimeError, ValueError) as error:
            self._show_status(str(error))

    def _navigate_to_path(self):
        self._set_directory(self.path_input.text().strip())

    def _go_up(self):
        parent = self.current_directory.parent

        if parent != self.current_directory:
            self._set_directory(parent)

    def _go_home(self):
        self._set_directory(Path.home())

    def _refresh_directory(self):
        self.file_list.clear()
        self.filename_input.setText(
            self.filename_input.text()
            if self.mode == "save"
            else ""
        )

        self.path_input.setText(str(self.current_directory))

        try:
            entries = list(self.current_directory.iterdir())
        except PermissionError:
            self._show_status("Permission denied while reading this folder.")
            return
        except OSError as error:
            self._show_status(str(error))
            return

        directories = sorted(
            [item for item in entries if item.is_dir()],
            key=lambda item: item.name.casefold()
        )

        files = sorted(
            [
                item for item in entries
                if item.is_file()
                and item.suffix.casefold() in self.allowed_extensions
            ],
            key=lambda item: item.name.casefold()
        )

        for directory in directories:
            item = QListWidgetItem(f"📁  {directory.name}")
            item.setData(
                Qt.ItemDataRole.UserRole,
                str(directory)
            )
            item.setData(
                Qt.ItemDataRole.UserRole + 1,
                "directory"
            )
            self.file_list.addItem(item)

        for file_path in files:
            item = QListWidgetItem(f"📄  {file_path.name}")
            item.setData(
                Qt.ItemDataRole.UserRole,
                str(file_path)
            )
            item.setData(
                Qt.ItemDataRole.UserRole + 1,
                "file"
            )
            self.file_list.addItem(item)

        self._show_status(
            f"{len(directories)} folder(s), {len(files)} supported file(s)."
        )

    def _select_item(self, item):
        path = item.data(Qt.ItemDataRole.UserRole)
        item_type = item.data(Qt.ItemDataRole.UserRole + 1)

        if item_type == "file":
            self.filename_input.setText(Path(path).name)

    def _activate_item(self, item):
        path = Path(
            item.data(Qt.ItemDataRole.UserRole)
        )
        item_type = item.data(Qt.ItemDataRole.UserRole + 1)

        if item_type == "directory":
            self._set_directory(path)
            return

        if self.mode == "open":
            self.filename_input.setText(path.name)
            self._accept_selection()

    def _accept_selection(self):
        filename = self.filename_input.text().strip()

        if not filename:
            self._show_status("Enter or select a filename.")
            return

        candidate = Path(filename)

        if candidate.is_absolute():
            target = candidate
        else:
            target = self.current_directory / candidate

        if self.mode == "save" and target.suffix.casefold() != self.extension:
            target = target.with_suffix(self.extension)

        try:
            target = target.resolve()

            if self.mode == "open":
                if not target.exists() or not target.is_file():
                    self._show_status(
                        "Select an existing file from the current folder."
                    )
                    return

                if target.suffix.casefold() not in self.allowed_extensions:
                    self._show_status(
                        "Choose a supported CSV, Excel (.xlsx), or PDF file."
                    )
                    return

            else:
                if not target.parent.exists():
                    self._show_status(
                        "The destination folder does not exist."
                    )
                    return

                if target.exists():
                    confirmation = CustomConfirmationDialog(
                        "OVERWRITE EXISTING FILE?",
                        f"{target.name} already exists. "
                        "Do you want to replace it?",
                        confirm_text="Overwrite",
                        danger=True,
                        parent=self
                    )

                    if confirmation.exec() != QDialog.DialogCode.Accepted:
                        return

                    if not confirmation.confirmed:
                        return

            self.selected_path = str(target)
            self.accept()

        except (OSError, RuntimeError, ValueError) as error:
            self._show_status(str(error))

    def _show_status(self, message):
        self.status_label.setText(message)


# =============================================================
# UNIVERSITY DATA TRANSFER
# =============================================================

class UniversityDataTransfer:
    """
    Import/export for CSV, XLSX and application-generated PDF files.

    PDF import intentionally accepts only PDFs exported by this app,
    because ordinary PDF tables do not have a reliable universal
    column structure.
    """

    @staticmethod
    def _clean_record(record):
        return {
            field: str(record.get(field, "") or "").strip()
            for field in EXPORT_FIELDS
        }

    @staticmethod
    def _validate_email(email):
        return bool(
            re.fullmatch(
                r"[^@\s]+@[^@\s]+\.[^@\s]+",
                str(email or "").strip()
            )
        )

    @staticmethod
    def _validate_record(record):
        name = str(record.get("university_name", "")).strip()
        country = str(record.get("country", "")).strip()
        email = str(record.get("email", "")).strip()

        if not name:
            return False, "University name is missing."

        if not country:
            return False, "Country is missing."

        if not UniversityDataTransfer._validate_email(email):
            return False, "Email address is invalid."

        status = (
            str(record.get("current_status", "Not Contacted")).strip()
            or "Not Contacted"
        )

        if status not in STATUSES:
            return False, f"Unknown status: {status}"

        return True, ""

    @staticmethod
    def _normalize_record(record):
        normalized = dict(record)

        normalized["university_name"] = str(
            normalized.get("university_name", "")
        ).strip()

        normalized["country"] = str(
            normalized.get("country", "")
        ).strip()

        normalized["email"] = str(
            normalized.get("email", "")
        ).strip().lower()

        normalized["current_status"] = (
            str(normalized.get("current_status", "Not Contacted")).strip()
            or "Not Contacted"
        )
        normalized["website"] = str(normalized.get("website", "") or "").strip()
        normalized["tuition_fees"] = str(normalized.get("tuition_fees", "") or "").strip()
        normalized["host_courses"] = str(normalized.get("host_courses", "") or "").strip()
        normalized["uet_remaining_courses"] = str(
            normalized.get("uet_remaining_courses", "") or ""
        ).strip()

        return normalized

    @staticmethod
    def export_csv(path, records):
        with open(
            path,
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=EXPORT_FIELDS
            )
            writer.writeheader()

            for record in records:
                writer.writerow(
                    UniversityDataTransfer._clean_record(record)
                )

    @staticmethod
    def import_csv(path):
        records = []

        with open(
            path,
            "r",
            newline="",
            encoding="utf-8-sig"
        ) as file:
            reader = csv.DictReader(file)

            if not reader.fieldnames:
                raise ValueError("The CSV file is empty.")

            aliases = {
                "university name": "university_name",
                "university_name": "university_name",
                "name": "university_name",
                "country": "country",
                "email address": "email",
                "email": "email",
                "website": "website",
                "university website": "website",
                "tuition fees": "tuition_fees",
                "tuition fee": "tuition_fees",
                "tuition_fees": "tuition_fees",
                "fees": "tuition_fees",
                "host university courses": "host_courses",
                "host courses": "host_courses",
                "courses offered": "host_courses",
                "uet courses after return": "uet_remaining_courses",
                "remaining uet courses": "uet_remaining_courses",
                "courses to complete at uet": "uet_remaining_courses",
                "current status": "current_status",
                "current_status": "current_status",
                "date added": "added_at",
                "added_at": "added_at",
                "last updated": "updated_at",
                "updated_at": "updated_at",
            }

            for row_number, row in enumerate(reader, start=2):
                normalized = {}

                for key, value in row.items():
                    if key is None:
                        continue

                    field = aliases.get(
                        str(key).strip().casefold()
                    )

                    if field:
                        normalized[field] = value or ""

                normalized.setdefault(
                    "current_status",
                    "Not Contacted"
                )

                records.append(
                    (
                        row_number,
                        UniversityDataTransfer._normalize_record(normalized)
                    )
                )

        return records

    @staticmethod
    def export_excel(path, records):
        try:
            from openpyxl import Workbook
            from openpyxl.styles import (
                Font,
                PatternFill,
                Alignment,
            )
            from openpyxl.utils import get_column_letter
        except ImportError as error:
            raise RuntimeError(
                "Excel support requires openpyxl. "
                "Install it using: pip install openpyxl"
            ) from error

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Universities"
        sheet.append(EXPORT_HEADERS)

        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="173451")
            cell.alignment = Alignment(
                horizontal="center",
                vertical="center"
            )

        for record in records:
            cleaned = UniversityDataTransfer._clean_record(record)
            sheet.append([
                cleaned[field] for field in EXPORT_FIELDS
            ])

        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center"
                )

        for index, width in enumerate(
            [18, 34, 30, 34, 22, 42, 42, 22, 22, 22],
            start=1
        ):
            sheet.column_dimensions[
                get_column_letter(index)
            ].width = width

        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        workbook.save(path)

    @staticmethod
    def import_excel(path):
        try:
            from openpyxl import load_workbook
        except ImportError as error:
            raise RuntimeError(
                "Excel support requires openpyxl. "
                "Install it using: pip install openpyxl"
            ) from error

        workbook = load_workbook(
            path,
            read_only=True,
            data_only=True
        )

        try:
            sheet = workbook.active
            rows = sheet.iter_rows(values_only=True)

            try:
                headers = next(rows)
            except StopIteration:
                raise ValueError("The Excel worksheet is empty.")

            aliases = {
                "university name": "university_name",
                "university_name": "university_name",
                "name": "university_name",
                "country": "country",
                "email address": "email",
                "email": "email",
                "website": "website",
                "university website": "website",
                "tuition fees": "tuition_fees",
                "tuition fee": "tuition_fees",
                "tuition_fees": "tuition_fees",
                "fees": "tuition_fees",
                "host university courses": "host_courses",
                "host courses": "host_courses",
                "courses offered": "host_courses",
                "uet courses after return": "uet_remaining_courses",
                "remaining uet courses": "uet_remaining_courses",
                "courses to complete at uet": "uet_remaining_courses",
                "current status": "current_status",
                "current_status": "current_status",
                "date added": "added_at",
                "added_at": "added_at",
                "last updated": "updated_at",
                "updated_at": "updated_at",
            }

            mapped_headers = [
                aliases.get(str(header or "").strip().casefold())
                for header in headers
            ]

            if "university_name" not in mapped_headers:
                raise ValueError(
                    "The worksheet must contain a University Name column."
                )

            records = []

            for row_number, values in enumerate(rows, start=2):
                record = {}

                for index, value in enumerate(values):
                    if index >= len(mapped_headers):
                        continue

                    field = mapped_headers[index]

                    if field:
                        record[field] = (
                            ""
                            if value is None
                            else str(value).strip()
                        )

                record.setdefault(
                    "current_status",
                    "Not Contacted"
                )

                records.append(
                    (
                        row_number,
                        UniversityDataTransfer._normalize_record(record)
                    )
                )

            return records

        finally:
            workbook.close()

    @staticmethod
    def export_pdf(path, records):
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import (
                SimpleDocTemplate,
                Paragraph,
                Spacer,
                Table,
                TableStyle,
            )
            from reportlab.lib.units import mm
            from pypdf import PdfReader, PdfWriter
        except ImportError as error:
            raise RuntimeError(
                "PDF support requires reportlab and pypdf. "
                "Install them using: pip install reportlab pypdf"
            ) from error

        buffer = io.BytesIO()
        styles = getSampleStyleSheet()

        document = SimpleDocTemplate(
            buffer,
            pagesize=landscape(A4),
            rightMargin=12 * mm,
            leftMargin=12 * mm,
            topMargin=13 * mm,
            bottomMargin=13 * mm,
            title="University Directory",
            author="University Outreach Agent",
        )

        story = [
            Paragraph("University Directory", styles["Title"]),
            Paragraph(
                f"Exported: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                styles["Normal"]
            ),
            Spacer(1, 12),
        ]

        data = [EXPORT_HEADERS]

        for record in records:
            cleaned = UniversityDataTransfer._clean_record(record)
            data.append([
                cleaned[field] for field in EXPORT_FIELDS
            ])

        table = Table(
            data,
            repeatRows=1,
            colWidths=[
                18 * mm,
                30 * mm,
                27 * mm,
                30 * mm,
                22 * mm,
                38 * mm,
                38 * mm,
                20 * mm,
                20 * mm,
                20 * mm,
            ]
        )

        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173451")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
                colors.white,
                colors.HexColor("#EAF1F7")
            ]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))

        story.append(table)
        document.build(story)
        buffer.seek(0)

        reader = PdfReader(buffer)
        writer = PdfWriter()
        writer.append_pages_from_reader(reader)

        payload = [
            UniversityDataTransfer._clean_record(record)
            for record in records
        ]

        encoded = base64.urlsafe_b64encode(
            json.dumps(
                payload,
                ensure_ascii=False
            ).encode("utf-8")
        ).decode("ascii")

        writer.add_metadata({
            "/Title": "University Directory",
            "/Author": "University Outreach Agent",
            "/Subject": PDF_METADATA_PREFIX + encoded,
        })

        with open(path, "wb") as output:
            writer.write(output)

    @staticmethod
    def import_pdf(path):
        try:
            from pypdf import PdfReader
        except ImportError as error:
            raise RuntimeError(
                "PDF import requires pypdf. "
                "Install it using: pip install pypdf"
            ) from error

        reader = PdfReader(path)
        metadata = reader.metadata
        subject = metadata.get("/Subject", "") if metadata else ""

        if not str(subject).startswith(PDF_METADATA_PREFIX):
            raise ValueError(
                "This PDF was not exported by University Outreach Agent. "
                "Use CSV or Excel for general-purpose imports."
            )

        encoded = str(subject)[len(PDF_METADATA_PREFIX):]

        try:
            decoded = base64.urlsafe_b64decode(encoded.encode("ascii"))
            payload = json.loads(decoded.decode("utf-8"))
        except Exception as error:
            raise ValueError(
                "The embedded university data in this PDF is invalid."
            ) from error

        if not isinstance(payload, list):
            raise ValueError("The PDF contains an invalid data structure.")

        records = []

        for index, record in enumerate(payload, start=1):
            if isinstance(record, dict):
                records.append((
                    index,
                    UniversityDataTransfer._normalize_record(record)
                ))

        return records

    @staticmethod
    def import_file(path):
        extension = Path(path).suffix.casefold()

        if extension == ".csv":
            return UniversityDataTransfer.import_csv(path)

        if extension == ".xlsx":
            return UniversityDataTransfer.import_excel(path)

        if extension == ".pdf":
            return UniversityDataTransfer.import_pdf(path)

        raise ValueError("Unsupported import file format.")

    @staticmethod
    def export_file(path, records):
        extension = Path(path).suffix.casefold()

        if extension == ".csv":
            return UniversityDataTransfer.export_csv(path, records)

        if extension == ".xlsx":
            return UniversityDataTransfer.export_excel(path, records)

        if extension == ".pdf":
            return UniversityDataTransfer.export_pdf(path, records)

        raise ValueError("Unsupported export file format.")


# =============================================================
# DELETE OPTIONS DIALOG
# =============================================================

class DeleteOptionsDialog(GlassDialog):

    def __init__(self, selected_count, parent=None):
        super().__init__(parent, 450)

        self.choice = None

        self.add_heading(
            "DELETE UNIVERSITY RECORDS",
            "Choose which university records you want to permanently delete."
        )

        selected_button = QPushButton(
            f"DELETE SELECTED RECORDS ({selected_count})"
        )
        style_button(selected_button, danger=True)
        selected_button.setEnabled(selected_count > 0)
        selected_button.clicked.connect(self._select_records)

        all_button = QPushButton("DELETE ALL ACTIVE RECORDS")
        style_button(all_button, danger=True)
        all_button.clicked.connect(self._delete_all)

        self.panel_layout.addWidget(selected_button)
        self.panel_layout.addWidget(all_button)

        note = QLabel(
            "Permanent deletion removes university records and their "
            "associated local activity and generated-draft records. "
            "This action cannot be undone."
        )
        note.setWordWrap(True)
        note.setStyleSheet("""
            color: #FFB1BC;
            font-size: 11px;
            background: transparent;
        """)
        self.panel_layout.addWidget(note)

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("Cancel")
        style_button(cancel)
        cancel.clicked.connect(self.reject)

        buttons.addWidget(cancel)
        self.panel_layout.addLayout(buttons)

    def _select_records(self):
        self.choice = "selected"
        self.accept()

    def _delete_all(self):
        self.choice = "all"
        self.accept()


class DeleteConfirmationDialog(GlassDialog):

    def __init__(self, universities, delete_all=False, parent=None):
        super().__init__(parent, 480)

        self.confirmed = False

        heading = (
            "CONFIRM PERMANENT DELETION"
            if delete_all
            else "CONFIRM SELECTED DELETION"
        )

        subtitle = (
            "You are about to permanently delete every active university "
            "record listed below."
            if delete_all
            else "You are about to permanently delete the selected "
            "university records listed below."
        )

        self.add_heading(heading, subtitle)

        count_label = QLabel(
            f"{len(universities)} UNIVERSITY RECORD(S)"
        )
        count_label.setStyleSheet("""
            color: #FF9CAB;
            font-size: 15px;
            font-weight: 900;
            background: transparent;
        """)
        self.panel_layout.addWidget(count_label)

        names = [
            str(item.get("university_name", "Unknown University"))
            for item in universities[:12]
        ]

        names_label = QLabel("\n".join(f"• {name}" for name in names))

        if len(universities) > 12:
            names_label.setText(
                names_label.text()
                + f"\n... and {len(universities) - 12} more"
            )

        names_label.setWordWrap(True)
        names_label.setStyleSheet("""
            color: #DCE7F5;
            font-size: 11px;
            background: transparent;
        """)
        self.panel_layout.addWidget(names_label)

        warning = QLabel(
            "WARNING: This permanently removes the selected records, "
            "their activity history, and their locally generated drafts. "
            "No deletion-history event will be created."
        )
        warning.setWordWrap(True)
        warning.setStyleSheet("""
            color: #FF9CAB;
            font-size: 11px;
            font-weight: 700;
            background: transparent;
        """)
        self.panel_layout.addWidget(warning)

        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("Cancel")
        style_button(cancel)
        cancel.clicked.connect(self.reject)

        confirm = QPushButton("Permanently Delete")
        style_button(confirm, danger=True)
        confirm.clicked.connect(self._confirm)

        buttons.addWidget(cancel)
        buttons.addWidget(confirm)
        self.panel_layout.addLayout(buttons)

    def _confirm(self):
        self.confirmed = True
        self.accept()


# =============================================================
# UNIVERSITY ADD / EDIT DIALOG
# =============================================================

class UniversityDialog(GlassDialog):
    """Custom university editor. Courses are entered one per line."""

    def __init__(self, parent=None, university=None):
        super().__init__(parent, 650)
        self.university = university or {}
        self.setMinimumHeight(700)
        self.add_heading(
            "EDIT UNIVERSITY" if university else "ADD UNIVERSITY",
            "Store contact details and exchange-course information in one record. "
            "Enter one course per line."
        )
        self._build_form()

    def _input_style(self):
        # Consistent rounded fields prevent native black rectangular editor
        # backgrounds from showing through the custom dialog.
        return """
            QLineEdit, QTextEdit, QComboBox {
                background-color: #17283D;
                border: 1px solid #304862;
                border-radius: 9px;
                padding: 9px 12px;
                color: #F2F7FF;
                font-size: 12px;
                selection-background-color: #247FB5;
                selection-color: #FFFFFF;
            }
            QLineEdit:hover, QTextEdit:hover, QComboBox:hover {
                border: 1px solid #426584;
                background-color: #1A2D44;
            }
            QLineEdit:focus, QTextEdit:focus, QComboBox:focus {
                border: 1px solid #45B9F2;
                background-color: #192D43;
            }
            QLineEdit::placeholder {
                color: #8296AD;
            }
            QComboBox {
                min-height: 20px;
                padding-right: 28px;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 26px;
                border: none;
                background: transparent;
            }
            QComboBox QAbstractItemView {
                background-color: #17283D;
                color: #F2F7FF;
                border: 1px solid #304862;
                selection-background-color: #245477;
                selection-color: #FFFFFF;
                outline: none;
                padding: 5px;
            }
            QTextEdit {
                padding: 10px 12px;
            }
        """

    def _build_form(self):
        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.name_input = QLineEdit(str(self.university.get("university_name", "")))
        self.name_input.setPlaceholderText("e.g. Massachusetts Institute of Technology")
        self.country_input = QLineEdit(str(self.university.get("country", "")))
        self.country_input.setPlaceholderText("e.g. United States")
        self.website_input = QLineEdit(str(self.university.get("website", "")))
        self.website_input.setPlaceholderText("https://www.university.edu")
        self.email_input = QLineEdit(str(self.university.get("email", "")))
        self.email_input.setPlaceholderText("international@university.edu")
        self.tuition_fees_input = QLineEdit(str(self.university.get("tuition_fees", "")))
        self.tuition_fees_input.setPlaceholderText("e.g. USD 8,500 per semester; mention currency and period")
        self.status_input = QComboBox()
        self.status_input.addItems(list(STATUSES))
        current_status = str(self.university.get("current_status", "Not Contacted"))
        self.status_input.setCurrentText(current_status if current_status in STATUSES else "Not Contacted")

        self.host_courses_input = QTextEdit()
        self.host_courses_input.setPlaceholderText("Courses Separated by Commas")
        self.host_courses_input.setFixedHeight(88)
        self.host_courses_input.setPlainText(str(self.university.get("host_courses", "")))

        self.uet_courses_input = QTextEdit()
        self.uet_courses_input.setPlaceholderText("Courses Separated by Commas")
        self.uet_courses_input.setFixedHeight(88)
        self.uet_courses_input.setPlainText(str(self.university.get("uet_remaining_courses", "")))

        for widget in (self.name_input, self.country_input, self.website_input,
                       self.email_input, self.tuition_fees_input, self.status_input,
                       self.host_courses_input, self.uet_courses_input):
            widget.setStyleSheet(self._input_style())
            widget.setAutoFillBackground(True)

        for editor in (self.host_courses_input, self.uet_courses_input):
            editor.setFrameShape(QFrame.Shape.NoFrame)
            editor.viewport().setAutoFillBackground(False)

        form_fields = [
            ("University Name", self.name_input),
            ("Country", self.country_input),
            ("Website", self.website_input),
            ("Email", self.email_input),
            ("Tuition Fees", self.tuition_fees_input),
            ("Status", self.status_input),
            ("Host University Courses", self.host_courses_input),
            ("UET Courses After Return", self.uet_courses_input),
        ]

        for text, widget in form_fields:
            label = QLabel(text)
            label.setStyleSheet("""
                QLabel {
                    color: #DCE7F5;
                    background-color: transparent;
                    border: none;
                    padding: 0px;
                    font-size: 11px;
                    font-weight: 600;
                }
            """)
            label.setAutoFillBackground(False)
            form.addRow(label, widget)

        self.panel_layout.addLayout(form)
        self.panel_layout.addLayout(form)

        actions = QHBoxLayout()
        actions.addStretch()
        cancel = QPushButton("Cancel")
        style_button(cancel)
        apply_icon(cancel, "x", "Cancel university editing")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Save Changes" if self.university else "Add University")
        style_button(save, primary=True)
        apply_icon(save, "save", "Save university record")
        save.clicked.connect(self._validate_and_accept)
        actions.addWidget(cancel)
        actions.addWidget(save)
        self.panel_layout.addLayout(actions)

    def _validate_and_accept(self):
        if not self.name_input.text().strip() or not self.country_input.text().strip():
            GlassNotificationDialog(
                "Missing Information", "University name and country are required.",
                "error", self
            ).exec()
            return
        email = self.email_input.text().strip()
        if not UniversityDataTransfer._validate_email(email):
            GlassNotificationDialog(
                "Invalid Email", "Enter a valid university email address.",
                "error", self
            ).exec()
            self.email_input.setFocus()
            return
        website = self.website_input.text().strip()
        if website and not re.match(r"^https?://", website, re.IGNORECASE):
            website = "https://" + website
            self.website_input.setText(website)
        self.accept()

    def get_data(self):
        return {
            "name": self.name_input.text().strip(),
            "country": self.country_input.text().strip(),
            "website": self.website_input.text().strip(),
            "email": self.email_input.text().strip(),
            "tuition_fees": self.tuition_fees_input.text().strip(),
            "current_status": self.status_input.currentText(),
            "host_courses": self.host_courses_input.toPlainText().strip(),
            "uet_remaining_courses": self.uet_courses_input.toPlainText().strip(),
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

        self.sort_column = 0
        self.sort_ascending = True

        self._build_ui()
        self.refresh()

        QTimer.singleShot(0, self._update_page_capacity)

    # ---------------------------------------------------------
    # UI
    # ---------------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 7, 0, 0)
        root.setSpacing(9)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search by country, university, website, email, tuition fees, or course..."
        )
        self.search_input.setMinimumHeight(39)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._apply_filters)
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
        apply_icon(
            self.apply_filter_button,
            "filter",
            "Apply filters"
        )

        self.cancel_filter_button = QPushButton("Cancel")
        self.cancel_filter_button.setMinimumHeight(36)
        self.cancel_filter_button.clicked.connect(self._cancel_filters)
        apply_icon(
            self.cancel_filter_button,
            "x",
            "Cancel filter changes"
        )

        self.reset_filter_button = QPushButton("Reset")
        self.reset_filter_button.setMinimumHeight(36)
        self.reset_filter_button.clicked.connect(self._reset_filters)
        apply_icon(
            self.reset_filter_button,
            "refresh-cw",
            "Reset filters"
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
        self.edit_button.clicked.connect(self.edit_selected)
        apply_icon(self.edit_button, "edit", "Edit selected university")

        self.add_button = QPushButton("Add University")
        self.add_button.setObjectName("PrimaryButton")
        self.add_button.setMinimumHeight(35)
        self.add_button.clicked.connect(self.add_university)
        apply_icon(self.add_button, "plus", "Add a university")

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
            QPushButton:pressed {
                background: #A34C60;
            }
            QPushButton:disabled {
                color: #9A7580;
                background: #402632;
            }
        """)
        self.delete_button.clicked.connect(self.delete_universities)
        apply_icon(self.delete_button, "trash-2", "Permanently delete records")

        self.import_button = QPushButton("Import")
        self.import_button.setMinimumHeight(35)
        self.import_button.clicked.connect(self.import_universities)
        apply_icon(self.import_button, "file-input", "Import CSV, Excel, or PDF")

        self.export_button = QPushButton("Export")
        self.export_button.setMinimumHeight(35)
        self.export_button.clicked.connect(self.export_universities)
        apply_icon(self.export_button, "file-output", "Export all active universities")

        action_toolbar.addWidget(self.edit_button)
        action_toolbar.addStretch()
        action_toolbar.addWidget(self.import_button)
        action_toolbar.addWidget(self.export_button)
        action_toolbar.addWidget(self.add_button)
        action_toolbar.addWidget(self.delete_button)

        root.addLayout(action_toolbar)

        # DIRECTORY PANEL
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

        heading = QHBoxLayout()
        heading.setSpacing(8)

        self.table_title = QLabel("UNIVERSITY DIRECTORY")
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

        self.selected_count_label = QLabel("0 selected")
        self.selected_count_label.setStyleSheet("""
            QLabel {
                color: #91A8C2;
                font-size: 10px;
                background-color: transparent;
                border: none;
                padding: 0px;
            }
        """)

        
        self.visible_label = QLabel("Showing 0 records")
        self.visible_label.setObjectName("TemplateVisibleLabel")
        self.visible_label.setAutoFillBackground(False)
        self.visible_label.setStyleSheet("""
            QLabel#TemplateVisibleLabel {
                color: #8FA5BF;
                font-size: 10px;
                background-color: transparent;
                border: none;
                padding: 0px;
            }
        """)

        self.select_all_universities_checkbox = TickCheckBox(
            "Select All Universities"
        )
        self.select_all_universities_checkbox.setTristate(False)
        self.select_all_universities_checkbox.setFixedSize(205, 24)
        self.select_all_universities_checkbox.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.select_all_universities_checkbox.setTristate(True)
        self.select_all_universities_checkbox.setTristate(False)
        self.select_all_universities_checkbox.setStyleSheet("""
            QCheckBox { color: #B7C9DE; font-size: 10px; font-weight: 700; spacing: 6px; background: transparent; }
            QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid #496783; border-radius: 3px; background: #102137; }
            QCheckBox::indicator:checked { background: #39A9E8; border: 1px solid #68C9FF; }
            QCheckBox::indicator:indeterminate { background: #247BAA; border: 1px solid #68C9FF; }
        """)
        self.select_all_universities_checkbox.toggled.connect(
            self._toggle_select_all_universities
        )

        selection_toolbar.addWidget(self.select_all_universities_checkbox)
        selection_toolbar.addWidget(self.selected_count_label)
        selection_toolbar.addStretch()
        selection_toolbar.addWidget(self.visible_label)


        panel_layout.addLayout(selection_toolbar)

        # TABLE
        self.table = QTableWidget(0, 11)
        self.table.setHorizontalHeaderLabels([
            "",  # Row-selection checkbox
            "UNIVERSITY",
            "COUNTRY",
            "WEBSITE",
            "EMAIL ADDRESS",
            "TUITION FEES",
            "HOST UNIVERSITY COURSES",
            "UET COURSES AFTER RETURN",
            "CURRENT STATUS",
            "DATE ADDED",
            "LAST UPDATED",
        ])

        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setSectionsMovable(False)
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(55)

        # Keep the selection checkbox at the far left. Size data columns
        # for their actual content instead of stretching University and
        # squeezing every other column into the available viewport.
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(0, 38)
        for column in range(1, 11):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)

        for column, width in {
            1: 175,   # University
            2: 115,   # Country
            3: 175,   # Website
            4: 205,   # Email
            5: 125,   # Tuition fees
            6: 220,   # Host courses
            7: 220,   # UET courses
            8: 135,   # Status
            9: 145,   # Date added
            10: 145,  # Last updated
        }.items():
            header.resizeSection(column, width)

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
        self.table.cellClicked.connect(self._on_university_row_clicked)
        self.table.itemSelectionChanged.connect(
            self._update_selection_controls
        )
        self.table.cellDoubleClicked.connect(
            self._on_row_double_clicked
        )

        panel_layout.addWidget(self.table, 1)

        # All university fields are displayed in the directory table itself.
        # No duplicate details panel is shown below the table.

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

        self.previous_button = QPushButton()
        self.previous_button.setFixedSize(34, 34)
        self.previous_button.setToolTip("Previous page")
        self.previous_button.setStyleSheet("""
            QPushButton {
                background: #192B40;
                border: 1px solid #304A67;
                border-radius: 17px;
                color: #DCE9F7;
                padding: 0px;
            }
            QPushButton:hover:enabled { background: #245477; border-color: #45B9F2; }
            QPushButton:disabled { background: #142235; color: #52677E; border-color: #25384D; }
        """)
        self.previous_button.setEnabled(False)
        self.previous_button.clicked.connect(self.previous_page)
        apply_icon(
            self.previous_button,
            "chevron-left",
            "Previous page"
        )

        self.page_slider = QWidget()

        self.page_slider_layout = QHBoxLayout(self.page_slider)
        self.page_slider_layout.setContentsMargins(4, 0, 4, 0)
        self.page_slider_layout.setSpacing(5)

        self.next_button = QPushButton()
        self.next_button.setFixedSize(34, 34)
        self.next_button.setToolTip("Next page")
        self.next_button.setStyleSheet("""
            QPushButton {
                background: #192B40;
                border: 1px solid #304A67;
                border-radius: 17px;
                color: #DCE9F7;
                padding: 0px;
            }
            QPushButton:hover:enabled { background: #245477; border-color: #45B9F2; }
            QPushButton:disabled { background: #142235; color: #52677E; border-color: #25384D; }
        """)
        self.next_button.setEnabled(False)
        self.next_button.clicked.connect(self.next_page)
        apply_icon(
            self.next_button,
            "chevron-right",
            "Next page"
        )

        pagination.addWidget(self.previous_button)
        pagination.addWidget(self.page_slider)
        pagination.addWidget(self.next_button)

        panel_layout.addLayout(pagination)
        root.addWidget(self.panel, 1)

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
                border-color: #3B6385;
            }
            QPushButton:pressed {
                background-color: #315577;
            }
            QPushButton:focus {
                border: 1px solid #45B9F2;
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

            /* CUSTOM HORIZONTAL TABLE SCROLLBAR */

            QScrollBar:horizontal {
                background: transparent;
                border: none;
                height: 10px;
                margin: 2px;
            }

            QScrollBar::handle:horizontal {
                background: #385673;
                border: none;
                min-width: 25px;
                border-radius: 5px;
            }

            QScrollBar::handle:horizontal:hover {
                background: #4B7194;
            }

            QScrollBar::add-line:horizontal,
            QScrollBar::sub-line:horizontal {
                background: transparent;
                border: none;
                width: 0px;
            }

            QScrollBar::add-page:horizontal,
            QScrollBar::sub-page:horizontal {
                background: transparent;
                border: none;
            }
        """)

    # ---------------------------------------------------------
    # NOTIFICATIONS
    # ---------------------------------------------------------

    def show_notification(
        self,
        title,
        message,
        notification_type="success"
    ):
        GlassNotificationDialog(
            title,
            message,
            notification_type,
            self
        ).exec()

    # ---------------------------------------------------------
    # IMPORT
    # ---------------------------------------------------------

    def import_universities(self):
        path, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Import University Records",
            str(Path.home()),
            "Supported Files (*.csv *.xlsx *.pdf);;CSV Files (*.csv);;Excel Workbooks (*.xlsx);;PDF Documents (*.pdf)"
        )

        if not path:
            return

        try:
            imported_rows = UniversityDataTransfer.import_file(path)
        except Exception as error:
            self.show_notification(
                "Import Failed",
                str(error),
                "error"
            )
            return

        existing_emails = {
            str(item.get("email", "")).strip().casefold()
            for item in self.universities
        }

        imported_emails = set()
        successful = 0
        skipped = 0
        errors = []

        for row_number, record in imported_rows:
            record = UniversityDataTransfer._normalize_record(record)

            valid, reason = UniversityDataTransfer._validate_record(
                record
            )

            if not valid:
                skipped += 1
                errors.append(f"Row {row_number}: {reason}")
                continue

            email = record["email"].casefold()

            if email in existing_emails:
                skipped += 1
                errors.append(
                    f"Row {row_number}: Email already exists ({email})."
                )
                continue

            if email in imported_emails:
                skipped += 1
                errors.append(
                    f"Row {row_number}: Duplicate email in import file ({email})."
                )
                continue

            status = record["current_status"]

            try:
                self.database.add_university(
                    record["university_name"],
                    record["country"],
                    record["email"],
                    current_status=status,
                    website=record.get("website", ""),
                    host_courses=record.get("host_courses", ""),
                    uet_remaining_courses=record.get("uet_remaining_courses", ""),
                    tuition_fees=record.get("tuition_fees", "")
                )

                imported_emails.add(email)
                existing_emails.add(email)
                successful += 1

            except Exception as error:
                skipped += 1
                errors.append(f"Row {row_number}: {error}")

        self.refresh()

        if successful:
            self.records_changed.emit()

        message = (
            f"Successfully imported: {successful}\n"
            f"Skipped: {skipped}"
        )

        if errors:
            message += "\n\nImport details:\n" + "\n".join(errors[:8])

            if len(errors) > 8:
                message += (
                    f"\n... and {len(errors) - 8} more issue(s)."
                )

        self.show_notification(
            "Import Completed" if successful else "Import Finished",
            message,
            "success" if successful else "error"
        )

    # ---------------------------------------------------------
    # EXPORT
    # ---------------------------------------------------------

    def export_universities(self):
        if not self.universities:
            self.show_notification(
                "Nothing to Export",
                "There are no active university records to export.",
                "error"
            )
            return

        format_dialog = FormatSelectionDialog("export", self)

        if format_dialog.exec() != QDialog.DialogCode.Accepted:
            return

        selected_format = format_dialog.selected_format

        if selected_format not in SUPPORTED_FORMATS:
            return

        format_config = SUPPORTED_FORMATS[selected_format]
        extension = format_config["extension"]
        file_filter = {
            "CSV File": "CSV Files (*.csv)",
            "Excel Workbook": "Excel Workbooks (*.xlsx)",
            "PDF Document": "PDF Documents (*.pdf)",
        }[selected_format]

        suggested_name = f"University_Records{extension}"
        suggested_path = str(Path.home() / suggested_name)

        path, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export University Records",
            suggested_path,
            file_filter
        )

        if not path:
            return

        if Path(path).suffix.lower() != extension:
            path += extension

        try:
            UniversityDataTransfer.export_file(
                path,
                self.universities
            )
        except Exception as error:
            self.show_notification(
                "Export Failed",
                str(error),
                "error"
            )
            return

        self.show_notification(
            "Export Completed",
            f"Successfully exported {len(self.universities)} university "
            f"record(s).\n\nSaved to:\n{path}",
            "success"
        )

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
        self.current_page = max(0, min(self.current_page, page_count - 1))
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
            host_courses = str(university.get("host_courses", "") or "").strip()
            uet_courses = str(university.get("uet_remaining_courses", "") or "").strip()
            tuition_fees = str(university.get("tuition_fees", "") or "").strip()
            status = str(university.get("current_status", "Not Contacted"))
            host_display = " • ".join(x.strip() for x in host_courses.splitlines() if x.strip()) or "—"
            uet_display = " • ".join(x.strip() for x in uet_courses.splitlines() if x.strip()) or "—"

            values = [
                str(university.get("university_name", "")),
                str(university.get("country", "")),
                str(university.get("website", "") or "—"),
                str(university.get("email", "")),
                tuition_fees or "—",
                host_display,
                uet_display,
                status,
                self._format_timestamp(university.get("added_at", "")),
                self._format_timestamp(university.get("updated_at", "")),
            ]

            checkbox_item = QTableWidgetItem()
            checkbox_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
            )
            checkbox_item.setCheckState(
                Qt.CheckState.Checked if university_id in self.selected_ids
                else Qt.CheckState.Unchecked
            )
            checkbox_item.setData(Qt.ItemDataRole.UserRole, university_id)
            checkbox_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 0, checkbox_item)

            for data_index, value in enumerate(values, start=1):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, university_id)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setToolTip(value)
                if data_index in (6, 7):
                    item.setForeground(QColor("#B9D0E7"))
                    item.setToolTip(host_courses if data_index == 6 else uet_courses)
                elif data_index == 8:
                    item.setForeground(QColor(STATUS_COLORS.get(value, DEFAULT_STATUS_COLOR)))
                    item.setFont(self._status_font(item.font()))
                elif data_index in (9, 10):
                    item.setForeground(QColor("#9FB2C9"))
                self.table.setItem(row, data_index, item)
            self.table.setRowHeight(row, TABLE_ROW_HEIGHT)

        self.table.blockSignals(False)
        page_count = self._get_page_count()
        self.previous_button.setEnabled(self.current_page > 0)
        self.next_button.setEnabled(self.current_page < page_count - 1)
        self._refresh_page_slider(page_count)
        self.page_info_label.setText(f"Page {self.current_page + 1} of {page_count}")
        if self.filtered_universities:
            self.visible_label.setText(
                f"Showing {start + 1}–{min(end, len(self.filtered_universities))} "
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
    # REFRESH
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
            name = str(university.get("university_name", ""))
            country = str(university.get("country", ""))
            email = str(university.get("email", ""))
            website = str(university.get("website", ""))
            tuition_fees = str(university.get("tuition_fees", ""))
            host_courses = str(university.get("host_courses", ""))
            uet_courses = str(university.get("uet_remaining_courses", ""))
            status = str(
                university.get("current_status", "Not Contacted")
            )

            searchable = " ".join(
                [name, country, email, website, tuition_fees, host_courses, uet_courses]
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
            f"TOTAL: {len(self.filtered_universities)}"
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

        column -= 1  # Translate table column to university data field.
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
            name = str(university.get("university_name", ""))
            country = str(university.get("country", ""))
            email = str(university.get("email", ""))
            status = str(
                university.get("current_status", "Not Contacted")
            )
            added = str(university.get("added_at", ""))
            updated = str(university.get("updated_at", ""))

            host_courses = str(university.get("host_courses", "")).casefold()
            uet_courses = str(university.get("uet_remaining_courses", "")).casefold()

            website = str(university.get("website", "")).casefold()
            tuition_fees = str(university.get("tuition_fees", "")).casefold()

            values = {
                0: name.casefold(),
                1: country.casefold(),
                2: website,
                3: email.casefold(),
                4: tuition_fees,
                5: host_courses,
                6: uet_courses,
                7: self._status_sort_key(status),
                8: added,
                9: updated,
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
    def _status_font(font):
        font.setBold(True)
        return font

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
    # SELECTION
    # ---------------------------------------------------------


    def _on_university_row_clicked(self, row, column):
        # Clicking the checkbox itself is handled by itemChanged.
        if column == 0:
            return

        checkbox_item = self.table.item(row, 0)

        if checkbox_item is None:
            return

        new_state = (
            Qt.CheckState.Unchecked
            if checkbox_item.checkState() == Qt.CheckState.Checked
            else Qt.CheckState.Checked
        )

        checkbox_item.setCheckState(new_state)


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

        # Remove IDs that no longer exist.
        self.selected_ids.intersection_update(active_ids)

        selected_count = len(self.selected_ids)
        total_count = len(active_ids)

        self.selected_count_label.setText(
            f"{selected_count} selected"
        )

        self.edit_button.setEnabled(
            self._selected_university() is not None
        )

        if total_count > 0 and selected_count == total_count:
            state = Qt.CheckState.Checked
        else:
            state = Qt.CheckState.Unchecked

        self.select_all_universities_checkbox.blockSignals(True)
        self.select_all_universities_checkbox.setCheckState(state)
        self.select_all_universities_checkbox.blockSignals(False)


    def _toggle_select_all_universities(self, checked):
        all_ids = {int(item["id"]) for item in self.universities}
        if checked:
            self.selected_ids.update(all_ids)
        else:
            self.selected_ids.difference_update(all_ids)
        self._render_current_page()

    # ---------------------------------------------------------
    # ROW SELECTION / EDIT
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
    # PERMANENT DELETE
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

        elif options.choice == "all":
            targets = list(self.universities)

        else:
            return

        confirmation = DeleteConfirmationDialog(
            targets,
            delete_all=(options.choice == "all"),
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
            deleted = self.database.delete_universities_permanently(
                target_ids
            )
        except AttributeError:
            self.show_notification(
                "Database Method Missing",
                "Your database.py does not contain "
                "delete_universities_permanently(). "
                "Update database.py before using permanent deletion.",
                "error"
            )
            return
        except Exception as error:
            self.show_notification(
                "Permanent Deletion Failed",
                str(error),
                "error"
            )
            return

        if not deleted:
            self.show_notification(
                "No Records Deleted",
                "The selected university records were not found.",
                "error"
            )
            self.refresh()
            return

        self.selected_ids.clear()
        self.refresh()
        self.records_changed.emit()

        deleted_count = len(deleted)

        if deleted_count == 1:
            name = deleted[0].get(
                "university_name",
                "The university"
            )
            title = "University Permanently Deleted"
            message = (
                f"{name} was permanently deleted from the database. "
                "Its associated local activity and generated-draft "
                "records were also deleted."
            )
        else:
            title = "Universities Permanently Deleted"
            message = (
                f"{deleted_count} university records were permanently "
                "deleted, together with their associated local activity "
                "and generated-draft records."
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
                data["email"],
                current_status=data["current_status"],
                website=data["website"],
                host_courses=data["host_courses"],
                uet_remaining_courses=data["uet_remaining_courses"],
                tuition_fees=data["tuition_fees"]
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
                data["email"],
                website=data["website"],
                current_status=data["current_status"],
                host_courses=data["host_courses"],
                uet_remaining_courses=data["uet_remaining_courses"],
                tuition_fees=data["tuition_fees"]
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

    def _go_to_page(self, page):
        if 0 <= page < self._get_page_count():
            self.current_page = page
            self._render_current_page()


    def _refresh_page_slider(self, page_count):
        while self.page_slider_layout.count():
            item = self.page_slider_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if page_count <= 7:
            pages = list(range(page_count))
        else:
            start = max(0, min(self.current_page - 2, page_count - 5))
            pages = list(range(start, start + 5))

        for page in pages:
            button = QPushButton(str(page + 1))
            button.setFixedSize(32, 30)
            button.setCursor(Qt.CursorShape.PointingHandCursor)

            if page == self.current_page:
                button.setStyleSheet("""
                    QPushButton {
                        background: #66D5FF;
                        color: #071827;
                        border: 1px solid #8AE1FF;
                        border-radius: 9px;
                        font-weight: 900;
                    }
                """)
            else:
                button.setStyleSheet("""
                    QPushButton {
                        background: #192B40;
                        color: #AFC2D8;
                        border: 1px solid #304A67;
                        border-radius: 9px;
                        font-weight: 700;
                    }
                    QPushButton:hover {
                        background: #245477;
                        border-color: #45B9F2;
                    }
                """)

            button.clicked.connect(
                lambda checked=False, p=page: self._go_to_page(p)
            )

            self.page_slider_layout.addWidget(button)