
from datetime import datetime

from PySide6.QtCore import Qt, QVariantAnimation, QEasingCurve, QRectF, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QGridLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QProgressBar, QSizePolicy,
)

from gui.icons import IconWidget


STATUS_ORDER = (
    "Not Contacted", "Draft Created", "Approved", "Sent",
    "Awaiting Reply", "Replied", "Accepted", "Declined",
)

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

ACTIVITY_COLORS = {
    "CREATED": "#55D6A3",
    "DELETED": "#FF788B",
    "ADDED": "#55D6A3",
    "Sent": "#4DABFF",
    "Draft Created": "#B69AFF",
    "Approved": "#55C8FF",
    "Awaiting Reply": "#F4BD65",
    "Replied": "#65C7D9",
    "Accepted": "#55D6A3",
    "Declined": "#FF788B",
}


class DashboardHeader(QFrame):
    """Single shared header used by every application page."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("DashboardHeader")
        self.setMinimumHeight(118)
        self.setMaximumHeight(128)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        self.light_visible = True
        self._build_ui()

        self.header_timer = QTimer(self)
        self.header_timer.setInterval(500)
        self.header_timer.timeout.connect(self._update_header)
        self.header_timer.start()

        self.update_clock()

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(18, 12, 18, 12)
        root.setSpacing(13)

        icon_frame = QFrame()
        icon_frame.setFixedSize(54, 54)
        icon_frame.setStyleSheet("""
            QFrame {
                background-color: #173B59;
                border: 1px solid #2A6389;
                border-radius: 14px;
            }
        """)

        icon_layout = QVBoxLayout(icon_frame)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_layout.addWidget(
            IconWidget("outreach", "#69D3FF", 30),
            0,
            Qt.AlignmentFlag.AlignCenter,
        )

        text_layout = QVBoxLayout()
        text_layout.setSpacing(4)

        self.eyebrow = QLabel("UNIVERSITY OUTREACH COMMAND CENTER")
        self.eyebrow.setStyleSheet("""
            color: #67CFFF;
            background: transparent;
            border: none;
            padding: 0;
            font-size: 9px;
            font-weight: 800;
            letter-spacing: 1.6px;
        """)

        self.title = QLabel("Dashboard Overview")
        self.title.setStyleSheet("""
            color: #F5F8FF;
            background: transparent;
            border: none;
            padding: 0;
            font-size: 23px;
            font-weight: 800;
        """)

        self.subtitle = QLabel(
            "Monitor institutional outreach, email activity, "
            "and application outcomes."
        )
        self.subtitle.setWordWrap(True)
        self.subtitle.setStyleSheet("""
            color: #A4B8D0;
            background: transparent;
            border: none;
            padding: 0;
            font-size: 12px;
        """)

        text_layout.addWidget(self.eyebrow)
        text_layout.addWidget(self.title)
        text_layout.addWidget(self.subtitle)

        root.addWidget(icon_frame, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(text_layout, 1)

        right_layout = QVBoxLayout()
        right_layout.setSpacing(8)
        right_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        self.date_label = QLabel()
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.date_label.setStyleSheet("""
            color: #E7F1FF;
            background: transparent;
            border: none;
            padding: 0;
            font-size: 12px;
            font-weight: 700;
        """)

        self.time_label = QLabel()
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.time_label.setStyleSheet("""
            color: #8FA9C5;
            background: transparent;
            border: none;
            padding: 0;
            font-size: 11px;
        """)

        self.system_panel = QFrame()
        self.system_panel.setObjectName("SystemStatusPanel")
        self.system_panel.setFixedHeight(31)
        self.system_panel.setStyleSheet("""
            QFrame#SystemStatusPanel {
                background-color: #16372F;
                border: 1px solid #28634F;
                border-radius: 8px;
            }
        """)

        system_layout = QHBoxLayout(self.system_panel)
        system_layout.setContentsMargins(11, 5, 11, 5)
        system_layout.setSpacing(7)

        self.system_dot = QLabel("●")
        self.system_dot.setObjectName("SystemStatusDot")
        self.system_dot.setStyleSheet("""
            QLabel#SystemStatusDot {
                color: #55D6A3;
                background: transparent;
                border: none;
                padding: 0;
                margin: 0;
                font-size: 10px;
            }
        """)

        self.system_text = QLabel("SYSTEM ONLINE")
        self.system_text.setObjectName("SystemStatusText")
        self.system_text.setStyleSheet("""
            QLabel#SystemStatusText {
                color: #79E0B5;
                background: transparent;
                border: none;
                padding: 0;
                margin: 0;
                font-size: 9px;
                font-weight: 800;
                letter-spacing: 1px;
            }
        """)

        system_layout.addWidget(self.system_dot)
        system_layout.addWidget(self.system_text)

        right_layout.addWidget(self.date_label)
        right_layout.addWidget(self.time_label)
        right_layout.addWidget(
            self.system_panel,
            0,
            Qt.AlignmentFlag.AlignRight,
        )

        root.addLayout(right_layout)

    def set_page_info(self, title, subtitle, eyebrow=None):
        self.title.setText(title)
        self.subtitle.setText(subtitle)

        if eyebrow is not None:
            self.eyebrow.setText(eyebrow)

    def _update_header(self):
        self.light_visible = not self.light_visible
        color = "#55D6A3" if self.light_visible else "#245B49"

        self.system_dot.setStyleSheet(f"""
            QLabel#SystemStatusDot {{
                color: {color};
                background: transparent;
                border: none;
                padding: 0;
                margin: 0;
                font-size: 10px;
            }}
        """)

        self.update_clock()

    def update_clock(self):
        now = datetime.now().astimezone()
        self.date_label.setText(now.strftime("%A, %d %B %Y"))
        self.time_label.setText(now.strftime("%I:%M:%S %p"))


class DonutChart(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(190, 190)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.values = []
        self.total = 0

    def set_data(self, values):
        self.values = values
        self.total = sum(value for _, value, _ in values)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        side = min(self.width(), self.height()) - 24
        rect = QRectF(
            (self.width() - side) / 2,
            (self.height() - side) / 2,
            side,
            side,
        )

        painter.setPen(QPen(QColor("#263A52"), 17))
        painter.drawArc(rect, 0, 360 * 16)

        if self.total > 0:
            start_angle = 90 * 16

            for _, value, color in self.values:
                if value <= 0:
                    continue

                span_angle = int((value / self.total) * 360 * 16)
                pen = QPen(QColor(color), 17)
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setPen(pen)
                painter.drawArc(rect, start_angle, -span_angle)
                start_angle -= span_angle

        painter.setPen(QColor("#F5F8FF"))
        painter.setFont(QFont("Segoe UI", 23, QFont.Weight.Bold))
        painter.drawText(
            QRectF(
                rect.left(),
                rect.top() + 3,
                rect.width(),
                rect.height() - 6,
            ),
            Qt.AlignmentFlag.AlignCenter,
            f"{self.total:,}",
        )

        painter.setPen(QColor("#8FA5BF"))
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        painter.drawText(
            QRectF(
                rect.left(),
                rect.center().y() + 25,
                rect.width(),
                22,
            ),
            Qt.AlignmentFlag.AlignHCenter,
            "UNIVERSITIES",
        )


class MetricCard(QFrame):
    def __init__(self, title, key, icon_name, accent, icon_background):
        super().__init__()

        self.setObjectName("MetricCard")
        self.setMinimumHeight(92)
        self.setMaximumHeight(108)

        self.current_value = 0
        self.animation = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 12, 15, 12)
        layout.setSpacing(12)

        icon_frame = QFrame()
        icon_frame.setObjectName("MetricIcon")
        icon_frame.setFixedSize(46, 46)
        icon_frame.setStyleSheet(
            f"background-color: {icon_background};"
        )

        icon_layout = QVBoxLayout(icon_frame)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_layout.addWidget(
            IconWidget(icon_name, accent, 25),
            0,
            Qt.AlignmentFlag.AlignCenter,
        )

        title_label = QLabel(title)
        title_label.setObjectName("MetricTitle")
        title_label.setWordWrap(True)

        self.value_label = QLabel("0")
        self.value_label.setObjectName("MetricValue")
        self.value_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.value_label.setStyleSheet(
            f"color: {accent}; font-size: 29px; font-weight: 800;"
        )
        self.value_label.setMinimumWidth(48)

        layout.addWidget(icon_frame)
        layout.addWidget(title_label, 1)
        layout.addWidget(self.value_label, 0, Qt.AlignmentFlag.AlignRight)

    def update_value(self, target_value, animate=True):
        target_value = int(target_value)

        if self.animation is not None:
            self.animation.stop()
            self.animation = None

        if not animate:
            self.current_value = target_value
            self.value_label.setText(f"{target_value:,}")
            return

        start_value = self.current_value
        if start_value == target_value:
            return

        self.animation = QVariantAnimation(self)
        self.animation.setStartValue(start_value)
        self.animation.setEndValue(target_value)
        self.animation.setDuration(1000)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(self._update_animated_number)
        self.animation.finished.connect(self._finish_animation)
        self.animation.start()

    def _update_animated_number(self, value):
        self.value_label.setText(f"{int(value):,}")

    def _finish_animation(self):
        if self.animation is None:
            return

        self.current_value = int(self.animation.endValue())
        self.value_label.setText(f"{self.current_value:,}")
        self.animation = None


class Dashboard(QWidget):
    def __init__(self, database):
        super().__init__()

        self.database = database
        self.metrics = {}
        self.status_labels = {}
        self.status_bars = {}

        self.build_ui()
        self.refresh()

    def build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 12, 0, 0)
        root.setSpacing(19)

        cards_layout = QGridLayout()
        cards_layout.setSpacing(15)

        card_definitions = [
            (
                "TOTAL UNIVERSITIES",
                "total_universities",
                "university",
                "#F0F5FF",
                "#23364F",
            ),
            (
                "DRAFTS CREATED",
                "drafts_created",
                "mail",
                "#B69AFF",
                "#30284B",
            ),
            (
                "ACCEPTED",
                "accepted",
                "check",
                "#55D6A3",
                "#1D403B",
            ),
            (
                "DECLINED",
                "declined",
                "cross",
                "#FF788B",
                "#482B3A",
            ),
        ]

        for index, definition in enumerate(card_definitions):
            card = MetricCard(*definition)
            self.metrics[definition[1]] = card
            cards_layout.addWidget(card, 0, index)

        root.addLayout(cards_layout)

        content = QHBoxLayout()
        content.setSpacing(16)
        content.addWidget(self._build_status_panel(), 1)
        content.addWidget(self._build_activity_panel(), 2)
        root.addLayout(content, 1)

    def _build_status_panel(self):
        panel = QFrame()
        panel.setObjectName("Panel")
        panel.setMinimumWidth(340)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(21, 20, 21, 19)
        layout.setSpacing(10)

        title = QLabel("Application Status")
        title.setObjectName("SectionTitle")

        description = QLabel(
            "Distribution of your university outreach pipeline."
        )
        description.setObjectName("SectionDescription")
        description.setWordWrap(True)

        layout.addWidget(title)
        layout.addWidget(description)

        chart_container = QHBoxLayout()
        chart_container.setContentsMargins(0, 5, 0, 2)

        self.donut_chart = DonutChart()
        chart_container.addWidget(self.donut_chart, 1)
        layout.addLayout(chart_container, 1)

        separator = QFrame()
        separator.setFixedHeight(1)
        separator.setStyleSheet("background-color: #263A52;")
        layout.addWidget(separator)

        for status in STATUS_ORDER:
            row_widget = QWidget()
            row_widget.setStyleSheet("background: transparent;")

            row = QVBoxLayout(row_widget)
            row.setContentsMargins(0, 4, 0, 4)
            row.setSpacing(5)

            top = QHBoxLayout()
            color = STATUS_COLORS[status]

            dot = QLabel("●")
            dot.setStyleSheet(
                f"color: {color}; font-size: 11px; background: transparent;"
            )

            name = QLabel(status)
            name.setObjectName("StatusName")

            count = QLabel("0")
            count.setObjectName("StatusCount")
            count.setAlignment(Qt.AlignmentFlag.AlignRight)

            top.addWidget(dot)
            top.addWidget(name, 1)
            top.addWidget(count)

            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setTextVisible(False)
            bar.setFixedHeight(6)
            bar.setStyleSheet(f"""
                QProgressBar {{
                    background-color: #26364A;
                    border: none;
                    border-radius: 3px;
                }}
                QProgressBar::chunk {{
                    background-color: {color};
                    border-radius: 3px;
                }}
            """)

            row.addLayout(top)
            row.addWidget(bar)
            layout.addWidget(row_widget)

            self.status_labels[status] = count
            self.status_bars[status] = bar

        return panel

    def _build_activity_panel(self):
        panel = QFrame()
        panel.setObjectName("Panel")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(21, 20, 21, 18)
        layout.setSpacing(12)

        heading = QHBoxLayout()

        title = QLabel("Recent Activity")
        title.setObjectName("SectionTitle")

        latest = QLabel("LATEST UPDATES")
        latest.setStyleSheet("""
            color: #68CFFF;
            background-color: #173650;
            border-radius: 7px;
            padding: 6px 9px;
            font-size: 9px;
            font-weight: 800;
            letter-spacing: 1px;
        """)

        heading.addWidget(title)
        heading.addStretch()
        heading.addWidget(latest)

        description = QLabel(
            "Chronological record of university outreach activities."
        )
        description.setObjectName("SectionDescription")

        layout.addLayout(heading)
        layout.addWidget(description)

        self.activity_table = QTableWidget(0, 5)
        self.activity_table.setHorizontalHeaderLabels([
            "UNIVERSITY",
            "COUNTRY",
            "EMAIL",
            "ACTIVITY",
            "DATE & TIME",
        ])

        header = self.activity_table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setSectionsMovable(False)
        header.setMinimumSectionSize(90)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(
            4, QHeaderView.ResizeMode.ResizeToContents
        )

        self.activity_table.setSortingEnabled(False)
        self.activity_table.setWordWrap(False)
        self.activity_table.verticalHeader().setVisible(False)
        self.activity_table.setShowGrid(False)
        self.activity_table.setAlternatingRowColors(True)
        self.activity_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.activity_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.activity_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.activity_table.setFrameShape(QFrame.Shape.NoFrame)
        self.activity_table.setMinimumHeight(400)

        layout.addWidget(self.activity_table, 1)
        return panel

    @staticmethod
    def _activity_timestamp_sort_key(event):
        """
        Convert each event's own timestamp to a numeric sorting key.

        Newest timestamps receive the highest values and appear first.
        """
        event_data = dict(event)
        timestamp = event_data.get("event_timestamp")

        if not timestamp:
            return float("-inf")

        try:
            parsed = datetime.fromisoformat(
                str(timestamp).replace("Z", "+00:00")
            )

            if parsed.tzinfo is None:
                parsed = parsed.astimezone()

            return parsed.timestamp()

        except (TypeError, ValueError, OverflowError):
            return float("-inf")

    @staticmethod
    def _format_activity_timestamp(timestamp):
        if not timestamp:
            return "—"

        try:
            parsed = datetime.fromisoformat(
                str(timestamp).replace("Z", "+00:00")
            )

            if parsed.tzinfo:
                parsed = parsed.astimezone()

            return parsed.strftime("%d %b %Y, %I:%M:%S %p")

        except (TypeError, ValueError, OverflowError):
            return str(timestamp)

    @staticmethod
    def _get_activity_label(event_data, university_data):
        """
        Determine the label for one specific event.

        An archive event is DELETED, but earlier events retain
        their own activity labels.
        """
        event_type = str(event_data.get("event_type") or "").strip()

        normalized_event = event_type.lower()

        if normalized_event in {
            "university archived",
            "university deleted",
            "deleted",
        }:
            return "DELETED"

        if normalized_event in {
            "university added",
            "university created",
            "created",
        }:
            return "CREATED"

        if normalized_event == "added":
            return "ADDED"

        event_status = (
            event_data.get("status")
            or event_data.get("new_status")
            or event_data.get("to_status")
            or event_data.get("current_status")
        )

        if event_status:
            return str(event_status)

        if event_type in STATUS_ORDER:
            return event_type

        current_status = university_data.get("current_status")

        if current_status:
            return str(current_status)

        return event_type or "—"

    def _populate_activity_table(self):
        # Each activity is sorted using its own event timestamp.
        history = self.database.get_activity_history()

        history = sorted(
            history,
            key=self._activity_timestamp_sort_key,
            reverse=True,
        )

        self.activity_table.setRowCount(0)

        university_cache = {}

        for event in history[:15]:
            event_data = dict(event)
            university_id = event_data.get("university_id")

            if university_id is not None:
                try:
                    normalized_id = int(university_id)
                except (TypeError, ValueError):
                    normalized_id = None
            else:
                normalized_id = None

            if normalized_id is not None:
                if normalized_id not in university_cache:
                    record = self.database.get_university(normalized_id)

                    university_cache[normalized_id] = (
                        dict(record) if record is not None else {}
                    )

                university_data = university_cache[normalized_id]
            else:
                university_data = {}

            university_name = (
                event_data.get("university_name")
                or university_data.get("university_name")
                or "Unknown university"
            )

            country = (
                event_data.get("country")
                or university_data.get("country")
                or "—"
            )

            email = (
                event_data.get("email")
                or university_data.get("email")
                or "—"
            )

            activity = self._get_activity_label(
                event_data,
                university_data,
            )

            timestamp = event_data.get("event_timestamp")
            timestamp_text = self._format_activity_timestamp(timestamp)

            values = [
                university_name,
                country,
                email,
                activity,
                timestamp_text,
            ]

            row = self.activity_table.rowCount()
            self.activity_table.insertRow(row)

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))

                item.setFlags(
                    item.flags() & ~Qt.ItemFlag.ItemIsEditable
                )

                item.setToolTip(str(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

                if column == 3:
                    color = ACTIVITY_COLORS.get(activity)

                    if color is None:
                        color = STATUS_COLORS.get(activity)

                    if color:
                        foreground = QColor(color)
                        background = QColor(color)
                        background.setAlpha(35)

                        item.setForeground(foreground)
                        item.setBackground(background)

                        item.setFont(
                            QFont("Segoe UI", 9, QFont.Weight.Bold)
                        )

                self.activity_table.setItem(row, column, item)

            self.activity_table.setRowHeight(row, 50)

    def refresh(self):
        statistics = self.database.get_dashboard_statistics()

        for key, card in self.metrics.items():
            card.update_value(
                statistics.get(key, 0),
                animate=True,
            )

        status_counts = statistics.get("status_counts", {})

        total = sum(
            int(status_counts.get(status, 0))
            for status in STATUS_ORDER
        )

        chart_values = []

        for status in STATUS_ORDER:
            count = int(status_counts.get(status, 0))

            self.status_labels[status].setText(f"{count:,}")

            percentage = (
                round((count / total) * 100)
                if total
                else 0
            )

            self.status_bars[status].setValue(percentage)

            chart_values.append((
                status,
                count,
                STATUS_COLORS[status],
            ))

        self.donut_chart.set_data(chart_values)

        self._populate_activity_table()
