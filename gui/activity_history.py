
"""
Application Activity History page.

Displays university events and application-wide events together.
Supports exporting the currently filtered activity records.
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QPushButton,
    QLineEdit,
    QVBoxLayout,
    QHBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QFileDialog,
    QMessageBox,
)

from gui.data_transfer import (
    ACTIVITY_FIELDS,
    ACTIVITY_SCHEMA,
    export_records,
)


class ActivityHistoryPage(QWidget):

    def __init__(self, database, activity_logger, parent=None):
        super().__init__(parent)

        self.database = database
        self.activity_logger = activity_logger

        self.activities = []
        self.filtered_activities = []

        self._build_ui()
        self.refresh()

    # ---------------------------------------------------------
    # UI
    # ---------------------------------------------------------

    def _build_ui(self):

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(15)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search activity, description, or university..."
        )
        self.search_input.setMinimumHeight(42)
        self.search_input.textChanged.connect(self._filter)

        refresh_button = QPushButton("↻  Refresh History")
        refresh_button.setObjectName("SecondaryButton")
        refresh_button.setMinimumHeight(42)
        refresh_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        refresh_button.clicked.connect(self.refresh)

        export_button = QPushButton("⇩  Export History")
        export_button.setObjectName("PrimaryButton")
        export_button.setMinimumHeight(42)
        export_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        export_button.clicked.connect(self.export_history)

        toolbar.addWidget(self.search_input, 1)
        toolbar.addWidget(refresh_button)
        toolbar.addWidget(export_button)

        layout.addLayout(toolbar)

        self.summary_label = QLabel(
            "Loading activity history..."
        )
        self.summary_label.setObjectName("SecondaryText")
        layout.addWidget(self.summary_label)

        panel = QFrame()
        panel.setObjectName("GlassPanel")

        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(17, 16, 17, 17)
        panel_layout.setSpacing(12)

        heading = QLabel("ACTIVITY HISTORY")
        heading.setObjectName("PanelHeading")
        panel_layout.addWidget(heading)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([
            "Date / Time",
            "Activity",
            "Description",
            "Related To",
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
        self.table.setAlternatingRowColors(False)
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(False)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )

        panel_layout.addWidget(self.table, 1)
        layout.addWidget(panel, 1)

    # ---------------------------------------------------------
    # DATA
    # ---------------------------------------------------------

    def refresh(self):

        try:
            self.activities = (
                self.activity_logger.get_all_history()
            )
            self._filter()

        except Exception as error:
            self.activities = []
            self.filtered_activities = []
            self._populate([])

            self.summary_label.setText(
                f"Could not load activity history: {error}"
            )

    def _filter(self, *_):

        query = self.search_input.text().strip().lower()
        filtered = []

        for activity in self.activities:

            searchable = " ".join(
                str(value or "")
                for value in (
                    activity.get("action", ""),
                    activity.get("event_type", ""),
                    activity.get("description", ""),
                    activity.get("university_name", ""),
                    activity.get("event_timestamp", ""),
                )
            ).lower()

            if not query or query in searchable:
                filtered.append(activity)

        self.filtered_activities = filtered
        self._populate(filtered)

    def _populate(self, activities):

        self.table.setRowCount(0)

        for activity in activities:

            row = self.table.rowCount()
            self.table.insertRow(row)

            values = [
                activity.get("event_timestamp", ""),
                activity.get("action")
                or activity.get("event_type", "Activity"),
                activity.get("description", ""),
                activity.get("university_name") or "Application",
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(
                    str(value or "—")
                )

                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignVCenter
                    | Qt.AlignmentFlag.AlignLeft
                )

                self.table.setItem(row, column, item)

        self.summary_label.setText(
            f"{len(activities)} activity record(s) displayed."
        )

    # ---------------------------------------------------------
    # EXPORT
    # ---------------------------------------------------------

    def export_history(self):

        if not self.filtered_activities:
            QMessageBox.information(
                self,
                "Nothing to Export",
                "There are no activity records to export.",
            )
            return

        file_path, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export Activity History",
            "activity_history.csv",
            (
                "CSV Files (*.csv);;"
                "Excel Workbook (*.xlsx);;"
                "PDF Document (*.pdf)"
            ),
        )

        if not file_path:
            return

        path = Path(file_path)

        if not path.suffix:
            if "Excel" in selected_filter:
                path = path.with_suffix(".xlsx")
            elif "PDF" in selected_filter:
                path = path.with_suffix(".pdf")
            else:
                path = path.with_suffix(".csv")

        try:

            count = export_records(
                records=self.filtered_activities,
                fields=ACTIVITY_FIELDS,
                file_path=path,
                title="University Outreach Activity History",
                schema=ACTIVITY_SCHEMA,
            )

            QMessageBox.information(
                self,
                "Export Complete",
                (
                    f"Successfully exported {count} activity record(s).\n\n"
                    f"File: {path}"
                ),
            )

        except Exception as error:

            QMessageBox.critical(
                self,
                "Export Failed",
                str(error),
            )
