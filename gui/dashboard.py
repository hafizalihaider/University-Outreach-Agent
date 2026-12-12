from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from PySide6.QtCore import Qt, QRectF, QVariantAnimation, QEasingCurve, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QFont
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
)

from gui.icons import make_icon


STATUS_ORDER = (
    "Not Contacted",
    "Draft Created",
    "Approved",
    "Sent",
    "Awaiting Reply",
    "Replied",
    "Accepted",
    "Declined",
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

KPI_COLORS = {
    "Universities": "#66C7F4",
    "Drafts Created": "#B69AFF",
    "Emails Sent": "#4DABFF",
    "Responses": "#55D6A3",
}

# These are university-stage counts, not lifetime email-event counts.
SENT_STAGES = {
    "Sent",
    "Awaiting Reply",
    "Replied",
    "Accepted",
    "Declined",
}
RESPONSE_STAGES = {"Replied", "Accepted", "Declined"}


class DashboardHeader(QWidget):
    """Shared, full-width page header used by MainWindow."""

    def __init__(self):
        super().__init__()
        self.setObjectName("DashboardHeader")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumHeight(126)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        root = QHBoxLayout(self)
        root.setContentsMargins(22, 17, 22, 17)
        root.setSpacing(24)

        text_column = QVBoxLayout()
        text_column.setSpacing(5)

        self.eyebrow = QLabel("UNIVERSITY OUTREACH")
        self.eyebrow.setObjectName("HeaderEyebrow")

        self.title_label = QLabel("Dashboard")
        self.title_label.setObjectName("HeaderTitle")

        self.subtitle_label = QLabel(
            "Overview of university outreach activity."
        )
        self.subtitle_label.setObjectName("HeaderSubtitle")
        self.subtitle_label.setWordWrap(True)

        text_column.addWidget(self.eyebrow)
        text_column.addWidget(self.title_label)
        text_column.addWidget(self.subtitle_label)
        root.addLayout(text_column, 1)

        right_column = QVBoxLayout()
        right_column.setSpacing(7)
        right_column.setAlignment(Qt.AlignmentFlag.AlignRight)

        self.date_label = QLabel()
        self.date_label.setObjectName("HeaderDate")
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignRight)

        self.time_label = QLabel()
        self.time_label.setObjectName("HeaderTime")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignRight)

        status_row = QHBoxLayout()
        status_row.setContentsMargins(0, 2, 0, 0)
        status_row.setSpacing(7)
        status_row.setAlignment(Qt.AlignmentFlag.AlignRight)

        self.status_dot = QLabel("●")
        self.status_dot.setObjectName("SystemStatusDot")
        status_text = QLabel("SYSTEM ONLINE")
        status_text.setObjectName("SystemStatusText")
        status_row.addWidget(self.status_dot)
        status_row.addWidget(status_text)

        right_column.addWidget(self.date_label)
        right_column.addWidget(self.time_label)
        right_column.addLayout(status_row)
        root.addLayout(right_column, 0)

        self._status_dot_visible = True
        self._status_blink_timer = QTimer(self)
        self._status_blink_timer.setInterval(650)
        self._status_blink_timer.timeout.connect(self._blink_status_dot)
        self._status_blink_timer.start()

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self.update_clock)
        self.update_clock()
        self._clock_timer.start()

        self.setStyleSheet("""
            QWidget#DashboardHeader {
                background: #111D2B;
                border: 1px solid #26384D;
                border-radius: 12px;
            }
            QLabel#HeaderEyebrow {
                background: transparent;
                color: #70CFFF;
                font-size: 9pt;
                font-weight: 700;
                letter-spacing: 1.4px;
                border: none;
            }
            QLabel#HeaderTitle {
                background: transparent;
                color: #F0F5FC;
                font-size: 25pt;
                font-weight: 800;
                border: none;
            }
            QLabel#HeaderSubtitle {
                background: transparent;
                color: #91A3B9;
                font-size: 10pt;
                border: none;
            }
            QLabel#HeaderDate {
                background: transparent;
                color: #DCE7F4;
                font-size: 9pt;
                font-weight: 600;
                border: none;
            }
            QLabel#HeaderTime {
                background: transparent;
                color: #70CFFF;
                font-size: 12pt;
                font-weight: 700;
                border: none;
            }
            QLabel#SystemStatusDot {
                background: transparent;
                color: #55D6A3;
                font-size: 9pt;
                border: none;
            }
            QLabel#SystemStatusText {
                background: transparent;
                color: #83E0B9;
                font-size: 8pt;
                font-weight: 700;
                letter-spacing: 0.8px;
                border: none;
            }
        """)

    def update_clock(self):
        now = datetime.now().astimezone()
        self.date_label.setText(now.strftime("%A, %d %B %Y"))
        self.time_label.setText(now.strftime("%I:%M:%S %p"))

    def _blink_status_dot(self):
        self._status_dot_visible = not self._status_dot_visible
        color = "#55D6A3" if self._status_dot_visible else "#285B4B"
        self.status_dot.setStyleSheet(f"color: {color}; border: none;")

    def set_page_info(self, title, subtitle, eyebrow):
        self.title_label.setText(title)
        self.subtitle_label.setText(subtitle)
        self.eyebrow.setText(eyebrow)


class AnimatedNumber(QLabel):
    """A numeric label that animates from its previous value to its new value."""

    def __init__(self, value=0, parent=None):
        super().__init__(str(value), parent)
        self._value = int(value)
        self._animation = None
        self.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

    def set_animated_value(self, target):
        target = max(0, int(target))
        if self._animation is not None:
            self._animation.stop()

        start = self._value
        animation = QVariantAnimation(self)
        animation.setStartValue(start)
        animation.setEndValue(target)
        animation.setDuration(650)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(self._update_value)
        animation.finished.connect(
            lambda target_value=target: self._finish_value(target_value)
        )
        self._animation = animation
        animation.start()

    def _update_value(self, value):
        self._value = int(value)
        self.setText(f"{self._value:,}")

    def _finish_value(self, value):
        self._value = int(value)
        self.setText(f"{self._value:,}")


class KpiCard(QFrame):
    """Distinct KPI tile with an accent rail, descriptor, and animated value."""

    def __init__(self, title, icon_name, accent, descriptor):
        super().__init__()
        self.setObjectName("KpiCard")
        self.setMinimumHeight(122)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        accent_rail = QFrame()
        accent_rail.setFixedHeight(3)
        accent_rail.setStyleSheet(f"background: {accent}; border: none;")
        outer.addWidget(accent_rail)

        row = QHBoxLayout()
        row.setContentsMargins(17, 12, 18, 12)
        row.setSpacing(10)
        row.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        icon = QLabel()
        icon.setFixedSize(30, 30)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(make_icon(icon_name, accent, 27).pixmap(27, 27))
        icon.setStyleSheet("background: transparent; border: none; padding: 0;")

        text_column = QVBoxLayout()
        text_column.setContentsMargins(0, 0, 0, 0)
        text_column.setSpacing(4)
        heading = QLabel(title)
        heading.setObjectName("KpiHeading")
        heading.setWordWrap(True)
        detail = QLabel(descriptor)
        detail.setObjectName("KpiDescriptor")
        detail.setWordWrap(True)
        text_column.addWidget(heading)
        text_column.addWidget(detail)

        self.value_label = AnimatedNumber(0)
        self.value_label.setObjectName("KpiValue")
        self.value_label.setMinimumWidth(58)
        self.value_label.setStyleSheet(
            f"color: {accent}; background: transparent; border: none;"
        )

        row.addWidget(icon, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addLayout(text_column, 1)
        row.addWidget(
            self.value_label, 0,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
        )
        outer.addLayout(row, 1)

        self.setStyleSheet("""
            QFrame#KpiCard {
                background: #172334;
                border: 1px solid #26384D;
                border-radius: 12px;
            }
            QLabel#KpiHeading {
                color: #F1F5FC;
                font-family: "Segoe UI";
                font-size: 14pt;
                font-weight: 800;
                background: transparent;
                border: none;
                padding: 0;
            }
            QLabel#KpiDescriptor {
                color: #91A3B9;
                font-family: "Segoe UI";
                font-size: 8pt;
                background: transparent;
                border: none;
                padding: 0;
            }
            QLabel#KpiValue {
                color: #F2F6FC;
                font-family: "Segoe UI";
                font-size: 27pt;
                font-weight: 800;
                background: transparent;
                border: none;
                padding: 0;
            }
        """)

    def set_value(self, value):
        self.value_label.set_animated_value(value)


class StatusDonut(QWidget):
    """Custom-painted segmented donut chart."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.counts = {status: 0 for status in STATUS_ORDER}
        self.total = 0
        self.reveal = 1.0
        self.display_total = 0
        self.setFixedSize(176, 176)
        self.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed,
        )
        self._animation = None
        self._total_animation = None

    def set_data(self, counts):
        self.counts = {
            status: max(0, int(counts.get(status, 0)))
            for status in STATUS_ORDER
        }
        self.total = sum(self.counts.values())
        self.reveal = 0.0

        if self._total_animation is not None:
            self._total_animation.stop()
        total_animation = QVariantAnimation(self)
        total_animation.setStartValue(self.display_total)
        total_animation.setEndValue(self.total)
        total_animation.setDuration(750)
        total_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        total_animation.valueChanged.connect(self._set_display_total)
        self._total_animation = total_animation
        total_animation.start()

        if self._animation is not None:
            self._animation.stop()

        animation = QVariantAnimation(self)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setDuration(850)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(self._set_reveal)
        self._animation = animation
        animation.start()
        self.update()

    def _set_reveal(self, value):
        self.reveal = float(value)
        self.update()

    def _set_display_total(self, value):
        self.display_total = int(value)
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

        base_pen = QPen(QColor("#29394D"), 17)
        base_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(base_pen)
        painter.drawArc(rect, 0, 360 * 16)

        if self.total > 0:
            start_angle = 90.0
            gap_degrees = 2.2
            for status in STATUS_ORDER:
                count = self.counts.get(status, 0)
                if count <= 0:
                    continue

                full_span = (count / self.total) * 360.0
                visible_span = max(0.0, full_span - gap_degrees)
                visible_span *= self.reveal

                pen = QPen(QColor(STATUS_COLORS[status]), 17)
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setPen(pen)
                painter.drawArc(
                    rect,
                    int(start_angle * 16),
                    -int(visible_span * 16),
                )
                start_angle -= full_span

        painter.setPen(QColor("#F0F5FC"))
        font = QFont("Segoe UI", 23, QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(
            self.rect().adjusted(0, -4, 0, -4),
            Qt.AlignmentFlag.AlignCenter,
            f"{self.display_total:,}",
        )

        painter.setPen(QColor("#91A5BC"))
        small_font = QFont("Segoe UI", 8)
        painter.setFont(small_font)
        painter.drawText(
            self.rect().adjusted(0, 37, 0, 0),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
            "UNIVERSITIES",
        )
        painter.end()


class StatusRow(QWidget):
    def __init__(self, status):
        super().__init__()
        self.status = status

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 1, 0, 1)
        layout.setSpacing(5)

        top = QHBoxLayout()
        top.setSpacing(8)

        self.name_label = QLabel(status)
        self.name_label.setObjectName("StatusName")

        self.count_label = AnimatedNumber(0)
        self.count_label.setObjectName("StatusCount")
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.count_label.setMinimumWidth(28)
        self.count_label.setStyleSheet(
            "color: #EDF3FA; background: transparent; border: none; font-size: 9pt; font-weight: 700;"
        )

        top.addWidget(self.name_label, 1)
        top.addWidget(self.count_label)

        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(7)
        self.bar.setStyleSheet(f"""
            QProgressBar {{
                background: #26374A;
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background: {STATUS_COLORS[status]};
                border-radius: 3px;
            }}
        """)

        layout.addLayout(top)
        layout.addWidget(self.bar)

        self._animation = None
        self.setStyleSheet("""
            QLabel#StatusName {
                color: #B8C7D9;
                font-size: 9pt;
            }
            QLabel#StatusCount {
                color: #EDF3FA;
                font-size: 9pt;
                font-weight: 700;
            }
        """)

    def set_data(self, count, fraction):
        self.count_label.set_animated_value(count)
        target = max(0, min(1000, int(fraction * 1000)))

        if self._animation is not None:
            self._animation.stop()

        animation = QVariantAnimation(self)
        animation.setStartValue(self.bar.value())
        animation.setEndValue(target)
        animation.setDuration(700)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(self.bar.setValue)
        self._animation = animation
        animation.start()


class PipelineGroup(QWidget):
    """Flat expandable status row; university details are plain text, not cards."""

    def __init__(self, status, universities):
        super().__init__()
        self.status = status
        self.setObjectName("PipelineGroup")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("background: transparent; border: none;")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(3)

        header = QWidget()
        header.setStyleSheet("background: transparent; border: none;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 3, 0, 3)
        header_layout.setSpacing(9)

        self.toggle = QToolButton()
        self.toggle.setObjectName("PipelineToggle")
        self.toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.toggle.setText(status)
        self.toggle.setCheckable(True)
        self.toggle.setChecked(False)
        self.toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle.setStyleSheet(f"""
            QToolButton#PipelineToggle {{
                color: {STATUS_COLORS[status]};
                background: transparent;
                border: none;
                text-align: left;
                font-size: 10pt;
                font-weight: 650;
                padding: 5px 0;
            }}
            QToolButton#PipelineToggle:hover {{ color: #F0F5FC; }}
        """)

        count = AnimatedNumber(0)
        count.setObjectName("PipelineCount")
        count.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        count.setMinimumWidth(28)
        count.setStyleSheet("color: #EAF1F9; background: transparent; border: none; font-size: 9pt; font-weight: 700;")
        count.set_animated_value(len(universities))

        header_layout.addWidget(self.toggle, 1)
        header_layout.addWidget(count, 0)
        outer.addWidget(header)

        self.children_panel = QWidget()
        self.children_panel.setStyleSheet("background: transparent; border: none;")
        child_layout = QVBoxLayout(self.children_panel)
        child_layout.setContentsMargins(28, 2, 4, 7)
        child_layout.setSpacing(7)

        for university in universities:
            name = str(university.get("university_name") or "Unnamed university").strip()
            country = str(university.get("country") or "Country not specified").strip()

            entry = QWidget()
            entry.setStyleSheet("background: transparent; border: none;")
            entry_layout = QVBoxLayout(entry)
            entry_layout.setContentsMargins(0, 0, 0, 0)
            entry_layout.setSpacing(1)

            name_label = QLabel(name)
            name_label.setWordWrap(True)
            name_label.setStyleSheet("color: #E6EEF8; background: transparent; border: none; font-size: 9pt; font-weight: 600; padding: 0;")

            country_label = QLabel(country)
            country_label.setWordWrap(True)
            country_label.setStyleSheet("color: #8297AF; background: transparent; border: none; font-size: 8pt; padding: 0;")

            entry_layout.addWidget(name_label)
            entry_layout.addWidget(country_label)
            child_layout.addWidget(entry)

        if not universities:
            empty = QLabel("No universities in this status.")
            empty.setStyleSheet("color: #8297AF; background: transparent; border: none; font-size: 8.5pt; padding: 3px 0;")
            child_layout.addWidget(empty)

        self.children_panel.setVisible(False)
        outer.addWidget(self.children_panel)
        self.toggle.toggled.connect(self._toggle_children)

    def _toggle_children(self, checked):
        self.toggle.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)
        self.children_panel.setVisible(checked)


class Dashboard(QWidget):
    """Live dashboard backed by the application's SQLite database."""

    def __init__(self, database):
        super().__init__()
        self.database = database
        self.kpi_cards = {}
        self.status_rows = {}
        self.pipeline_groups = []

        self._build_ui()
        self.refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(17)

        # Four approved KPI cards.
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(13)

        card_specs = (
            ("Universities", "university", "Institutions in your directory"),
            ("Drafts Created", "mail", "Generated email drafts"),
            ("Emails Sent", "send", "Universities in the sent pipeline"),
            ("Responses", "check", "Replies, acceptances and declines"),
        )

        for title, icon_name, descriptor in card_specs:
            card = KpiCard(title, icon_name, KPI_COLORS[title], descriptor)
            self.kpi_cards[title] = card
            kpi_row.addWidget(card, 1)

        root.addLayout(kpi_row)

        # Main dashboard panels.
        panels_row = QHBoxLayout()
        panels_row.setSpacing(15)

        status_panel = QFrame()
        status_panel.setObjectName("DashboardPanel")
        status_panel.setMinimumWidth(0)
        status_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        status_layout = QVBoxLayout(status_panel)
        status_layout.setContentsMargins(19, 17, 19, 18)
        status_layout.setSpacing(14)

        status_heading = QHBoxLayout()
        status_heading.setSpacing(10)
        status_icon = QLabel()
        status_icon.setFixedSize(25, 25)
        status_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status_icon.setPixmap(make_icon("dashboard", "#70CFFF", 23).pixmap(23, 23))
        status_title = QLabel("Application Status")
        status_title.setObjectName("PanelTitle")
        status_heading.addWidget(status_icon)
        status_heading.addWidget(status_title)
        status_heading.addStretch(1)

        status_subtitle = QLabel(
            "Distribution of active universities across the outreach pipeline."
        )
        status_subtitle.setObjectName("PanelSubtitle")
        status_subtitle.setWordWrap(True)

        status_layout.addLayout(status_heading)
        status_layout.addWidget(status_subtitle)

        status_content = QHBoxLayout()
        status_content.setSpacing(12)

        self.donut = StatusDonut()
        status_content.addWidget(
            self.donut,
            0,
            Qt.AlignmentFlag.AlignVCenter,
        )

        rows_column = QVBoxLayout()
        rows_column.setSpacing(8)

        for status in STATUS_ORDER:
            row = StatusRow(status)
            self.status_rows[status] = row
            rows_column.addWidget(row)

        rows_column.addStretch(1)
        status_content.addLayout(rows_column, 1)
        status_layout.addLayout(status_content, 1)

        pipeline_panel = QFrame()
        pipeline_panel.setObjectName("DashboardPanel")
        pipeline_panel.setMinimumWidth(0)
        pipeline_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        pipeline_layout = QVBoxLayout(pipeline_panel)
        pipeline_layout.setContentsMargins(19, 17, 19, 18)
        pipeline_layout.setSpacing(7)

        pipeline_heading = QHBoxLayout()
        pipeline_heading.setSpacing(10)
        pipeline_icon = QLabel()
        pipeline_icon.setFixedSize(25, 25)
        pipeline_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pipeline_icon.setPixmap(make_icon("history", "#70CFFF", 23).pixmap(23, 23))
        pipeline_title = QLabel("University Pipeline")
        pipeline_title.setObjectName("PanelTitle")
        pipeline_heading.addWidget(pipeline_icon)
        pipeline_heading.addWidget(pipeline_title)
        pipeline_heading.addStretch(1)

        pipeline_subtitle = QLabel(
            "Expand a status to inspect its universities."
        )
        pipeline_subtitle.setObjectName("PanelSubtitle")
        pipeline_subtitle.setWordWrap(True)

        pipeline_layout.addLayout(pipeline_heading)
        pipeline_layout.addWidget(pipeline_subtitle)

        self.pipeline_scroll = QScrollArea()
        self.pipeline_scroll.setObjectName("PipelineScroll")
        self.pipeline_scroll.setWidgetResizable(True)
        self.pipeline_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.pipeline_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.pipeline_content = QWidget()
        self.pipeline_content_layout = QVBoxLayout(self.pipeline_content)
        self.pipeline_content_layout.setContentsMargins(0, 5, 2, 3)
        self.pipeline_content_layout.setSpacing(8)
        self.pipeline_scroll.setWidget(self.pipeline_content)

        pipeline_layout.addWidget(self.pipeline_scroll, 1)

        panels_row.addWidget(status_panel, 1)
        panels_row.addWidget(pipeline_panel, 1)
        root.addLayout(panels_row, 1)

        self.setStyleSheet("""
            QWidget {
                color: #EAF1F9;
                font-family: "Segoe UI";
            }
            QLabel {
                background: transparent;
                border: none;
            }
            QFrame#DashboardPanel {
                background: #111D2B;
                border: 1px solid #26384D;
                border-radius: 14px;
            }
            QLabel#PanelTitle {
                color: #F0F5FC;
                font-size: 17pt;
                font-weight: 800;
                background: transparent;
                border: none;
                padding: 0;
            }
            QLabel#PanelSubtitle {
                color: #8FA3BA;
                font-size: 9pt;
            }
            QScrollArea#PipelineScroll {
                background: transparent;
                border: none;
            }
            QScrollArea#PipelineScroll QWidget {
                background: transparent;
            }
            QScrollBar:vertical {
                background: #111D2B;
                width: 7px;
                margin: 2px;
                border: none;
            }
            QScrollBar::handle:vertical {
                background: #40546B;
                min-height: 24px;
                border-radius: 3px;
            }
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0;
            }
        """)

    def _get_draft_count(self):
        # The database API does not currently expose a total-drafts method.
        # Query the existing table through the database's own connection
        # context manager; no schema or data is modified.
        with self.database.connect() as connection:
            row = connection.execute("""
                SELECT COUNT(*) AS total
                FROM generated_email_drafts
            """).fetchone()
            return int(row["total"] if row else 0)

    def _get_dashboard_data(self):
        statistics = self.database.get_dashboard_statistics()
        universities = self.database.get_universities()

        status_counts = {
            status: int(statistics.get("status_counts", {}).get(status, 0))
            for status in STATUS_ORDER
        }

        total = int(statistics.get("total_universities", len(universities)))
        drafts = self._get_draft_count()

        sent_universities = sum(
            status_counts[status] for status in SENT_STAGES
        )
        response_universities = sum(
            status_counts[status] for status in RESPONSE_STAGES
        )

        return {
            "total": total,
            "drafts": drafts,
            "sent": sent_universities,
            "responses": response_universities,
            "status_counts": status_counts,
            "universities": universities,
        }

    def refresh(self):
        """Reload all dashboard values from SQLite."""
        try:
            data = self._get_dashboard_data()
        except Exception as error:
            # Keep the UI usable if a database read fails; do not display
            # fabricated values or silently replace them with sample data.
            print(f"Dashboard refresh failed: {error}")
            return

        self.kpi_cards["Universities"].set_value(data["total"])
        self.kpi_cards["Drafts Created"].set_value(data["drafts"])
        self.kpi_cards["Emails Sent"].set_value(data["sent"])
        self.kpi_cards["Responses"].set_value(data["responses"])

        counts = data["status_counts"]
        total = sum(counts.values())

        self.donut.set_data(counts)

        for status, row in self.status_rows.items():
            fraction = counts[status] / total if total else 0.0
            row.set_data(counts[status], fraction)

        self._refresh_pipeline(data["universities"], counts)

    def _refresh_pipeline(self, universities, status_counts):
        self.pipeline_groups.clear()
        while self.pipeline_content_layout.count():
            item = self.pipeline_content_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        grouped = defaultdict(list)
        for university in universities:
            status = university.get("current_status")
            if status in STATUS_ORDER:
                grouped[status].append(university)

        # Descending university count; STATUS_ORDER breaks ties consistently.
        ordered_statuses = sorted(
            STATUS_ORDER,
            key=lambda status: (
                -len(grouped.get(status, [])),
                STATUS_ORDER.index(status),
            ),
        )

        for status in ordered_statuses:
            records = sorted(
                grouped.get(status, []),
                key=lambda record: (
                    str(record.get("university_name") or "").casefold(),
                    int(record.get("id") or 0),
                ),
            )
            group = PipelineGroup(status, records)
            self.pipeline_groups.append(group)
            self.pipeline_content_layout.addWidget(group)

        if not universities:
            empty = QLabel("No active universities have been added yet.")
            empty.setObjectName("PipelineEmpty")
            empty.setWordWrap(True)
            empty.setStyleSheet(
                "color: #8FA3BA; padding: 12px 5px; font-size: 9pt;"
            )
            self.pipeline_content_layout.addWidget(empty)

        self.pipeline_content_layout.addStretch(1)


    def update_dashboard(self):
        """Compatibility alias used by the main application."""
        self.refresh()
