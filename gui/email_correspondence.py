
"""Email correspondence interface for University Outreach Agent."""

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QTextEdit,
    QSplitter,
    QMessageBox,
)

from services.university_message_store import UniversityMessageStore
from services.university_email_filter import (
    INCOMING_CATEGORIES,
    SENT_CATEGORIES,
    DRAFT_CATEGORIES,
)


class EmailCorrespondencePage(QWidget):
    """Browse, inspect, and categorize university email correspondence."""

    DIRECTIONS = ("incoming", "sent", "draft")

    TAB_INFO = {
        "incoming": ("Incoming", INCOMING_CATEGORIES),
        "sent": ("Sent", SENT_CATEGORIES),
        "draft": ("Drafts", DRAFT_CATEGORIES),
    }

    def __init__(self, database, parent=None):
        super().__init__(parent)

        self.database = database
        self.store = UniversityMessageStore(database)

        self.messages = {
            direction: []
            for direction in self.DIRECTIONS
        }

        self.current_messages = []
        self.current_message = None
        self.current_direction = "incoming"

        self.tables = {}
        self.search_inputs = {}
        self.category_filters = {}
        self.tab_widgets = {}

        self._build_ui()
        self.refresh()

    # ---------------------------------------------------------
    # UI
    # ---------------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(13)

        toolbar = QHBoxLayout()

        heading_layout = QVBoxLayout()
        heading_layout.setSpacing(3)

        heading = QLabel("Email Correspondence")
        heading.setStyleSheet("""
            color: #EAF3FC;
            font-size: 20px;
            font-weight: 700;
        """)

        subtitle = QLabel(
            "Review university emails, AI classifications, "
            "and correspondence history."
        )
        subtitle.setStyleSheet("""
            color: #91A6BD;
            font-size: 12px;
        """)

        heading_layout.addWidget(heading)
        heading_layout.addWidget(subtitle)

        toolbar.addLayout(heading_layout)
        toolbar.addStretch()

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.refresh_button.setMinimumHeight(36)
        self.refresh_button.setStyleSheet(self._button_style())
        self.refresh_button.clicked.connect(self.refresh)

        toolbar.addWidget(self.refresh_button)

        root.addLayout(toolbar)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #293B50;
                border-radius: 9px;
                background: #101C2A;
                top: -1px;
            }

            QTabBar::tab {
                background: #172536;
                color: #91A6BD;
                padding: 11px 25px;
                margin-right: 5px;
                border: 1px solid #293B50;
                border-bottom: none;
                border-top-left-radius: 7px;
                border-top-right-radius: 7px;
                font-size: 13px;
                font-weight: 600;
            }

            QTabBar::tab:selected {
                background: #173653;
                color: #70D1FF;
                border-color: #285B80;
            }

            QTabBar::tab:hover {
                color: #70D1FF;
            }
        """)

        for direction in self.DIRECTIONS:
            title, categories = self.TAB_INFO[direction]
            tab = self._build_direction_tab(direction, categories)
            self.tab_widgets[direction] = tab
            self.tabs.addTab(tab, title)

        self.tabs.currentChanged.connect(self._on_tab_changed)

        root.addWidget(self.tabs, 1)

    def _build_direction_tab(self, direction, categories):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(13, 13, 13, 13)
        layout.setSpacing(11)

        filter_layout = QHBoxLayout()
        filter_layout.setSpacing(9)

        search = QLineEdit()
        search.setPlaceholderText(
            "Search sender, subject, university, or email content..."
        )
        search.setMinimumHeight(37)
        search.setStyleSheet(self._input_style())
        search.textChanged.connect(
            lambda _value, d=direction: self._apply_filters(d)
        )

        category_filter = QComboBox()
        category_filter.setMinimumWidth(205)
        category_filter.setMinimumHeight(37)
        category_filter.setStyleSheet(self._input_style())
        category_filter.addItem("All Categories")

        for category in categories:
            category_filter.addItem(category)

        category_filter.currentTextChanged.connect(
            lambda _value, d=direction: self._apply_filters(d)
        )

        filter_layout.addWidget(search, 1)
        filter_layout.addWidget(category_filter)

        layout.addLayout(filter_layout)

        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(5)

        table = QTableWidget(0, 5)
        table.setHorizontalHeaderLabels([
            "Date",
            "University",
            "Sender",
            "Subject",
            "Category",
        ])

        table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        table.setAlternatingRowColors(False)
        table.setShowGrid(False)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(43)

        header = table.horizontalHeader()
        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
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

        table.setStyleSheet("""
            QTableWidget {
                background: #101C2A;
                alternate-background-color: #142234;
                color: #DCE8F5;
                border: 1px solid #293B50;
                border-radius: 7px;
                selection-background-color: #214B6D;
                selection-color: #FFFFFF;
                font-size: 12px;
            }

            QTableWidget::item {
                padding: 7px;
                border: none;
            }

            QTableWidget::item:selected {
                background: #214B6D;
                color: #FFFFFF;
            }

            QHeaderView::section {
                background: #192B3E;
                color: #9EB5CE;
                padding: 10px 7px;
                border: none;
                border-bottom: 1px solid #344B63;
                font-size: 11px;
                font-weight: 700;
            }

            QTableCornerButton::section {
                background: #192B3E;
                border: none;
            }
        """)

        table.itemSelectionChanged.connect(
            lambda d=direction: self._on_message_selected(d)
        )

        splitter.addWidget(table)

        detail_panel = self._build_detail_panel(direction)
        splitter.addWidget(detail_panel)

        splitter.setSizes([280, 330])

        layout.addWidget(splitter, 1)

        self.tables[direction] = table
        self.search_inputs[direction] = search
        self.category_filters[direction] = category_filter

        return container

    def _build_detail_panel(self, direction):
        panel = QFrame()
        panel.setObjectName("EmailDetailPanel")
        panel.setStyleSheet("""
            QFrame#EmailDetailPanel {
                background: #142234;
                border: 1px solid #293B50;
                border-radius: 8px;
            }
        """)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(9)

        title = QLabel("EMAIL DETAILS")
        title.setStyleSheet("""
            color: #70D1FF;
            font-size: 11px;
            font-weight: 700;
        """)

        layout.addWidget(title)

        metadata = QVBoxLayout()
        metadata.setSpacing(5)

        self.detail_labels = getattr(self, "detail_labels", {})
        self.detail_labels[direction] = {}

        for key, label_text in (
            ("sender", "From"),
            ("recipients", "To"),
            ("date", "Date"),
            ("university", "University"),
            ("subject", "Subject"),
            ("category", "Category"),
            ("confidence", "AI Confidence"),
            ("rationale", "AI Rationale"),
        ):
            row = QHBoxLayout()
            row.setSpacing(10)

            label = QLabel(f"{label_text}:")
            label.setFixedWidth(105)
            label.setStyleSheet("""
                color: #91A6BD;
                font-size: 11px;
                font-weight: 600;
            """)

            value = QLabel("—")
            value.setWordWrap(True)
            value.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            value.setStyleSheet("""
                color: #DCE8F5;
                font-size: 11px;
            """)

            row.addWidget(label)
            row.addWidget(value, 1)
            metadata.addLayout(row)

            self.detail_labels[direction][key] = value

        layout.addLayout(metadata)

        body_heading = QLabel("MESSAGE BODY")
        body_heading.setStyleSheet("""
            color: #91A6BD;
            font-size: 11px;
            font-weight: 700;
        """)

        layout.addWidget(body_heading)

        body = QTextEdit()
        body.setReadOnly(True)
        body.setPlaceholderText(
            "Select an email to inspect its original message."
        )
        body.setMinimumHeight(95)
        body.setStyleSheet("""
            QTextEdit {
                background: #0D1723;
                color: #DCE8F5;
                border: 1px solid #293B50;
                border-radius: 6px;
                padding: 9px;
                font-size: 12px;
                selection-background-color: #285B80;
            }
        """)

        layout.addWidget(body, 1)

        self.detail_bodies = getattr(self, "detail_bodies", {})
        self.detail_bodies[direction] = body

        correction_layout = QHBoxLayout()
        correction_layout.setSpacing(8)

        correction_label = QLabel("Manual category:")
        correction_label.setStyleSheet("""
            color: #91A6BD;
            font-size: 11px;
            font-weight: 600;
        """)

        correction_combo = QComboBox()
        correction_combo.setMinimumHeight(35)
        correction_combo.setStyleSheet(self._input_style())
        correction_combo.addItem("Use AI classification", "")

        for category in self.TAB_INFO[direction][1]:
            correction_combo.addItem(category, category)

        save_button = QPushButton("Save Correction")
        save_button.setMinimumHeight(35)
        save_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        save_button.setStyleSheet(self._button_style())

        save_button.clicked.connect(
            lambda _checked=False, d=direction:
            self._save_manual_category(d)
        )

        correction_layout.addWidget(correction_label)
        correction_layout.addWidget(correction_combo, 1)
        correction_layout.addWidget(save_button)

        layout.addLayout(correction_layout)

        self.category_corrections = getattr(
            self, "category_corrections", {}
        )
        self.category_corrections[direction] = correction_combo

        return panel

    # ---------------------------------------------------------
    # STYLES
    # ---------------------------------------------------------

    @staticmethod
    def _input_style():
        return """
            QLineEdit, QComboBox {
                background: #0D1926;
                color: #DCE8F5;
                border: 1px solid #344B63;
                border-radius: 6px;
                padding: 7px 10px;
                font-size: 12px;
            }

            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #4C9BC8;
            }

            QComboBox QAbstractItemView {
                background: #142234;
                color: #DCE8F5;
                selection-background-color: #285B80;
                border: 1px solid #344B63;
            }
        """

    @staticmethod
    def _button_style():
        return """
            QPushButton {
                background: #173653;
                color: #70D1FF;
                border: 1px solid #285B80;
                border-radius: 6px;
                padding: 7px 13px;
                font-size: 11px;
                font-weight: 700;
            }

            QPushButton:hover {
                background: #214B6D;
                border-color: #4385B0;
            }

            QPushButton:pressed {
                background: #102B43;
            }

            QPushButton:disabled {
                color: #607187;
                background: #192536;
                border-color: #293B50;
            }
        """

    # ---------------------------------------------------------
    # DATA
    # ---------------------------------------------------------

    def refresh(self):
        """Reload all correspondence records from SQLite."""

        try:
            for direction in self.DIRECTIONS:
                self.messages[direction] = (
                    self.store.get_messages(direction)
                )
                self._populate_table(direction)

        except Exception as error:
            QMessageBox.critical(
                self,
                "Correspondence Error",
                f"Could not load email correspondence:\n\n{error}",
            )

    def _populate_table(self, direction):
        table = self.tables[direction]
        messages = self.messages[direction]

        table.setRowCount(0)

        search = self.search_inputs[direction].text().strip().lower()
        selected_category = (
            self.category_filters[direction].currentText()
        )

        filtered = []

        for message in messages:
            category = message.get("display_category") or "Unclassified"

            if (
                selected_category != "All Categories"
                and category != selected_category
            ):
                continue

            searchable = " ".join(str(message.get(field) or "") for field in (
                "sender",
                "to_recipients",
                "cc_recipients",
                "bcc_recipients",
                "subject",
                "body",
                "snippet",
                "university_names",
                "display_category",
            )).lower()

            if search and search not in searchable:
                continue

            filtered.append(message)

        self.current_messages = filtered

        for message in filtered:
            row = table.rowCount()
            table.insertRow(row)

            values = (
                self._format_date(message),
                message.get("university_names") or "Unmatched",
                message.get("sender") or "—",
                message.get("subject") or "(No subject)",
                message.get("display_category") or "Unclassified",
            )

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setData(
                    Qt.ItemDataRole.UserRole,
                    message["gmail_message_id"],
                )

                if column in (0, 4):
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                table.setItem(row, column, item)

        table.clearSelection()

        self._clear_details(direction)

    @staticmethod
    def _format_date(message):
        value = (
            message.get("date_header")
            or message.get("internal_date")
            or ""
        )

        if not value:
            return "—"

        return str(value)

    # ---------------------------------------------------------
    # FILTERS AND SELECTION
    # ---------------------------------------------------------

    def _apply_filters(self, direction):
        self._populate_table(direction)

    def _on_tab_changed(self, index):
        if index < 0 or index >= len(self.DIRECTIONS):
            return

        self.current_direction = self.DIRECTIONS[index]

    def _on_message_selected(self, direction):
        table = self.tables[direction]
        selected = table.selectionModel().selectedRows()

        if not selected:
            self._clear_details(direction)
            return

        row = selected[0].row()
        item = table.item(row, 0)

        if item is None:
            return

        message_id = item.data(Qt.ItemDataRole.UserRole)

        try:
            message = self.store.get_message(message_id)

        except Exception as error:
            QMessageBox.warning(
                self,
                "Email Error",
                f"Could not retrieve the selected email:\n\n{error}",
            )
            return

        if message is None:
            return

        self.current_message = message
        self.current_direction = direction

        labels = self.detail_labels[direction]

        labels["sender"].setText(
            message.get("sender") or "—"
        )
        labels["recipients"].setText(
            message.get("to_recipients") or "—"
        )
        labels["date"].setText(
            self._format_date(message)
        )
        labels["university"].setText(
            message.get("university_names") or "Unmatched"
        )
        labels["subject"].setText(
            message.get("subject") or "(No subject)"
        )
        labels["category"].setText(
            message.get("display_category") or "Unclassified"
        )

        confidence = message.get("ai_confidence")

        labels["confidence"].setText(
            f"{confidence * 100:.1f}%"
            if confidence is not None
            else "Not available"
        )

        labels["rationale"].setText(
            message.get("ai_rationale") or "No AI rationale available."
        )

        body = (
            message.get("body")
            or message.get("snippet")
            or "No message body was stored."
        )

        self.detail_bodies[direction].setPlainText(body)

        combo = self.category_corrections[direction]
        current_manual = message.get("manual_category") or ""

        index = combo.findData(current_manual)

        if index < 0:
            index = 0

        combo.setCurrentIndex(index)

    def _clear_details(self, direction):
        if direction not in self.detail_labels:
            return

        for label in self.detail_labels[direction].values():
            label.setText("—")

        self.detail_bodies[direction].clear()
        self.category_corrections[direction].setCurrentIndex(0)

        if (
            self.current_message
            and self.current_message.get("direction") == direction
        ):
            self.current_message = None

    # ---------------------------------------------------------
    # MANUAL CLASSIFICATION
    # ---------------------------------------------------------

    def _save_manual_category(self, direction):
        if (
            self.current_message is None
            or self.current_message.get("direction") != direction
        ):
            QMessageBox.information(
                self,
                "No Email Selected",
                "Select an email before changing its category.",
            )
            return

        message_id = self.current_message["gmail_message_id"]
        combo = self.category_corrections[direction]
        category = combo.currentData()

        try:
            self.store.set_manual_category(
                gmail_message_id=message_id,
                category=category,
            )

            QMessageBox.information(
                self,
                "Category Updated",
                (
                    "Manual category correction saved."
                    if category
                    else "Manual correction cleared. "
                         "The AI category is now used for display."
                ),
            )

            self.refresh()
            self._restore_selection(direction, message_id)

        except Exception as error:
            QMessageBox.critical(
                self,
                "Category Update Failed",
                str(error),
            )

    def _restore_selection(self, direction, message_id):
        table = self.tables[direction]

        for row in range(table.rowCount()):
            item = table.item(row, 0)

            if (
                item is not None
                and item.data(Qt.ItemDataRole.UserRole) == message_id
            ):
                table.selectRow(row)
                table.scrollToItem(item)
                return
