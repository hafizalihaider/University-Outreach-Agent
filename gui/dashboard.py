
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from PySide6.QtCore import (
    Qt,
    QRectF,
    QVariantAnimation,
    QEasingCurve,
    QTimer,
    QPropertyAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QPainter, QPen, QFont
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QToolButton,
    QVBoxLayout,
    QHBoxLayout,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
)

from gui.icons import make_icon


# ============================================================
# UNIVERSITY LIFECYCLE STATUSES
# ============================================================

STATUS_ORDER = (
    "Not Contacted",
    "Draft Created",
    "Sent",
    "Replied",
    "Accepted",
    "Declined",
)

LEGACY_STATUS_MAP = {
    "Awaiting Reply": "Sent",
}

_STATUS_PALETTE = {
    "Not Contacted": "#8294AA",
    "Draft Created": "#B69AFF",
    "Sent": "#4DABFF",
    "Replied": "#65C7D9",
    "Accepted": "#55D6A3",
    "Declined": "#FF788B",
}

STATUS_COLORS = {
    status: _STATUS_PALETTE[status]
    for status in STATUS_ORDER
}

KPI_COLORS = {
    "Universities": "#66C7F4",
    "Drafts Created": "#B69AFF",
    "Emails Sent": "#4DABFF",
    "Responses": "#55D6A3",
}

RESPONSE_ELIGIBLE_STATUSES = (
    "Sent",
    "Awaiting Reply",
    "Replied",
    "Accepted",
    "Declined",
)

DRAFT_KPI_WINDOW_HOURS = 24


def normalize_status(status):
    """Convert legacy status values to the current lifecycle model."""
    status = str(status or "").strip()
    return LEGACY_STATUS_MAP.get(status, status)


def parse_datetime(value):
    """
    Parse a stored ISO datetime safely.

    Naive timestamps are interpreted in the computer's local timezone.
    Timezone-aware timestamps retain their original timezone.
    """
    if not value:
        return None

    try:
        parsed = datetime.fromisoformat(
            str(value).strip().replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.astimezone()

        return parsed

    except (TypeError, ValueError, OverflowError):
        return None


def is_within_previous_24_hours(timestamp, now=None):
    """Return True when a timestamp falls within the previous 24 hours."""
    parsed = parse_datetime(timestamp)

    if parsed is None:
        return False

    now = now or datetime.now().astimezone()

    if now.tzinfo is None:
        now = now.astimezone()

    parsed = parsed.astimezone(now.tzinfo)

    cutoff = now - timedelta(hours=DRAFT_KPI_WINDOW_HOURS)

    return cutoff <= parsed <= now


# ============================================================
# DASHBOARD HEADER
# ============================================================

class DashboardHeader(QWidget):
    """Shared page header used by MainWindow."""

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

        root.addLayout(right_column)

        self._status_dot_visible = True

        self._status_blink_timer = QTimer(self)
        self._status_blink_timer.setInterval(650)
        self._status_blink_timer.timeout.connect(
            self._blink_status_dot
        )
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
        color = (
            "#55D6A3"
            if self._status_dot_visible
            else "#285B4B"
        )
        self.status_dot.setStyleSheet(
            f"color: {color}; border: none;"
        )

    def set_page_info(self, title, subtitle, eyebrow):
        self.title_label.setText(title)
        self.subtitle_label.setText(subtitle)
        self.eyebrow.setText(eyebrow)


# ============================================================
# ANIMATED NUMBER
# ============================================================

class AnimatedNumber(QLabel):
    """Reusable animated integer label."""

    def __init__(self, value=0, parent=None):
        value = int(value)
        super().__init__(f"{value:,}", parent)

        self._value = value
        self._target_value = value
        self._animation = None

        self.setAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter
        )

    @property
    def current_value(self):
        return self._value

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
        animation.setDuration(900)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(self._update_value)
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


# ============================================================
# KPI CARD
# ============================================================

class KpiCard(QFrame):
    """Dashboard KPI tile."""

    def __init__(self, title, icon_name, accent, descriptor):
        super().__init__()

        self.setObjectName("KpiCard")
        self.setMinimumHeight(122)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        accent_rail = QFrame()
        accent_rail.setFixedHeight(3)
        accent_rail.setStyleSheet(
            f"background: {accent}; border: none;"
        )
        outer.addWidget(accent_rail)

        row = QHBoxLayout()
        row.setContentsMargins(17, 12, 18, 12)
        row.setSpacing(10)
        row.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        icon = QLabel()
        icon.setFixedSize(30, 30)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(
            make_icon(icon_name, accent, 27).pixmap(27, 27)
        )
        icon.setStyleSheet(
            "background: transparent; border: none; padding: 0;"
        )

        text_column = QVBoxLayout()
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

        row.addWidget(icon)
        row.addLayout(text_column, 1)
        row.addWidget(
            self.value_label,
            0,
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


# ============================================================
# STATUS DONUT
# ============================================================

class StatusDonut(QWidget):
    """Animated application-status donut."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.counts = {status: 0 for status in STATUS_ORDER}
        self.total = 0
        self.display_total = 0
        self._total_target = 0
        self.reveal = 1.0

        self.setFixedSize(180, 180)
        self._animation = None
        self._total_animation = None

    def set_data(self, counts):
        new_counts = {
            status: max(0, int(counts.get(status, 0)))
            for status in STATUS_ORDER
        }

        changed = new_counts != self.counts
        self.counts = new_counts
        self.total = sum(new_counts.values())

        if self.total != self._total_target:
            if self._total_animation is not None:
                self._total_animation.stop()
                self._total_animation.deleteLater()

            self._total_target = self.total

            animation = QVariantAnimation(self)
            animation.setStartValue(self.display_total)
            animation.setEndValue(self.total)
            animation.setDuration(900)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            animation.valueChanged.connect(self._set_display_total)
            animation.finished.connect(
                lambda a=animation, t=self.total:
                    self._finish_total_animation(a, t)
            )

            self._total_animation = animation
            animation.start()

        if changed:
            if self._animation is not None:
                self._animation.stop()
                self._animation.deleteLater()

            self.reveal = 0.0

            animation = QVariantAnimation(self)
            animation.setStartValue(0.0)
            animation.setEndValue(1.0)
            animation.setDuration(950)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            animation.valueChanged.connect(self._set_reveal)

            self._animation = animation
            animation.start()

        self.update()

    def _set_display_total(self, value):
        self.display_total = int(value)
        self.update()

    def _finish_total_animation(self, animation, target):
        self.display_total = int(target)
        self.update()

        if self._total_animation is animation:
            self._total_animation = None

        animation.deleteLater()

    def _set_reveal(self, value):
        self.reveal = float(value)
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

        ring_width = 16

        base_pen = QPen(QColor("#29394D"), ring_width)
        base_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(base_pen)
        painter.drawArc(rect, 0, 360 * 16)

        if self.total > 0:
            start_angle = 90.0

            for status in STATUS_ORDER:
                count = self.counts[status]

                if count <= 0:
                    continue

                full_span = (count / self.total) * 360.0
                visible_span = max(0.0, full_span - 2.2)
                visible_span *= self.reveal

                pen = QPen(
                    QColor(STATUS_COLORS[status]),
                    ring_width,
                )
                pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setPen(pen)

                painter.drawArc(
                    rect,
                    int(start_angle * 16),
                    -int(visible_span * 16),
                )

                start_angle -= full_span

        center_y = self.height() / 2

        painter.setPen(QColor("#F0F5FC"))
        painter.setFont(QFont("Segoe UI", 24, QFont.Weight.Bold))
        painter.drawText(
            QRectF(0, center_y - 27, self.width(), 34),
            Qt.AlignmentFlag.AlignCenter,
            f"{self.display_total:,}",
        )

        painter.setPen(QColor("#91A5BC"))
        painter.setFont(
            QFont("Segoe UI", 8, QFont.Weight.DemiBold)
        )
        painter.drawText(
            QRectF(0, center_y + 8, self.width(), 19),
            Qt.AlignmentFlag.AlignCenter,
            "PIPELINE ITEMS",
        )

        painter.end()

    def reset_animation(self):
        for attribute in ("_animation", "_total_animation"):
            animation = getattr(self, attribute, None)

            if animation is not None:
                animation.stop()
                animation.deleteLater()
                setattr(self, attribute, None)

        self.counts = {status: 0 for status in STATUS_ORDER}
        self.total = 0
        self.display_total = 0
        self._total_target = 0
        self.reveal = 0.0
        self.update()


# ============================================================
# STATUS ROW
# ============================================================

class StatusRow(QWidget):
    """Status count, percentage and progress bar."""

    def __init__(self, status):
        super().__init__()

        self.status = status
        self.accent = STATUS_COLORS[status]

        self._display_percent = 0.0
        self._percent_target = 0.0
        self._bar_target = 0

        self._percent_animation = None
        self._bar_animation = None

        self.setObjectName("StatusRow")
        self.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        self.setStyleSheet("""
            QWidget#StatusRow {
                background: transparent;
                border: none;
            }
        """)

        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.setSpacing(7)
        layout.addStretch(1)

        top = QHBoxLayout()
        top.setSpacing(8)

        marker = QLabel("●")
        marker.setFixedWidth(13)
        marker.setStyleSheet(f"""
            color: {self.accent};
            background: transparent;
            border: none;
            font-size: 9pt;
        """)

        self.name_label = QLabel(status)
        self.name_label.setStyleSheet(f"""
            color: {self.accent};
            background: transparent;
            border: none;
            font-size: 9pt;
            font-weight: 700;
        """)

        self.count_label = AnimatedNumber(0)
        self.count_label.setMinimumWidth(35)
        self.count_label.setStyleSheet(f"""
            color: {self.accent};
            background: transparent;
            border: none;
            font-size: 9pt;
            font-weight: 800;
        """)

        self.percent_label = QLabel("0.0%")
        self.percent_label.setAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter
        )
        self.percent_label.setMinimumWidth(52)
        self.percent_label.setStyleSheet(f"""
            color: {self.accent};
            background: transparent;
            border: none;
            font-size: 9pt;
            font-weight: 700;
        """)

        top.addWidget(marker)
        top.addWidget(self.name_label, 1)
        top.addWidget(self.count_label)
        top.addWidget(self.percent_label)

        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.setStyleSheet(f"""
            QProgressBar {{
                background: #26374A;
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background: {self.accent};
                border: none;
                border-radius: 3px;
            }}
        """)

        layout.addLayout(top)
        layout.addWidget(self.bar)
        layout.addStretch(1)

    def set_data(self, count, fraction):
        fraction = max(0.0, min(1.0, float(fraction)))
        self.count_label.set_animated_value(count)

        target_percent = fraction * 100.0

        if target_percent != self._percent_target:
            if self._percent_animation is not None:
                self._percent_animation.stop()
                self._percent_animation.deleteLater()

            self._percent_target = target_percent

            animation = QVariantAnimation(self)
            animation.setStartValue(self._display_percent)
            animation.setEndValue(target_percent)
            animation.setDuration(950)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            animation.valueChanged.connect(self._update_percent)
            animation.finished.connect(
                lambda a=animation, t=target_percent:
                    self._finish_percent(a, t)
            )

            self._percent_animation = animation
            animation.start()

        target_bar = int(fraction * 1000)

        if target_bar != self._bar_target:
            if self._bar_animation is not None:
                self._bar_animation.stop()
                self._bar_animation.deleteLater()

            self._bar_target = target_bar

            animation = QVariantAnimation(self)
            animation.setStartValue(self.bar.value())
            animation.setEndValue(target_bar)
            animation.setDuration(950)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            animation.valueChanged.connect(
                lambda value: self.bar.setValue(int(value))
            )

            self._bar_animation = animation
            animation.start()

    def _update_percent(self, value):
        self._display_percent = float(value)
        self.percent_label.setText(
            f"{self._display_percent:.1f}%"
        )

    def _finish_percent(self, animation, target):
        self._display_percent = float(target)
        self.percent_label.setText(
            f"{self._display_percent:.1f}%"
        )

        if self._percent_animation is animation:
            self._percent_animation = None

        animation.deleteLater()

    def reset_animation(self):
        self.count_label.reset_to_zero()

        for attribute in ("_percent_animation", "_bar_animation"):
            animation = getattr(self, attribute, None)

            if animation is not None:
                animation.stop()
                animation.deleteLater()
                setattr(self, attribute, None)

        self._display_percent = 0.0
        self._percent_target = 0.0
        self.percent_label.setText("0.0%")

        self._bar_target = 0
        self.bar.setValue(0)


# ============================================================
# UNIVERSITY PIPELINE GROUP
# ============================================================

class PipelineGroup(QWidget):
    """Expandable university or individual-draft group."""

    expansion_changed = Signal(object, bool)

    def __init__(
        self,
        status,
        universities,
        start_count=0,
    ):
        super().__init__()

        self.status = status
        self.accent = STATUS_COLORS[status]
        self._children_animation = None

        self.is_draft_group = status == "Draft Created"

        self.setObjectName("PipelineGroup")
        self.setStyleSheet(
            "background: transparent; border: none;"
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(2)

        header = QWidget()
        header.setStyleSheet(
            "background: transparent; border: none;"
        )

        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 3, 0, 3)
        header_layout.setSpacing(10)

        self.toggle = QToolButton()
        self.toggle.setObjectName("PipelineToggle")
        self.toggle.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.toggle.setText(status)
        self.toggle.setCheckable(bool(universities))
        self.toggle.setEnabled(bool(universities))
        self.toggle.setChecked(False)
        self.toggle.setArrowType(
            Qt.ArrowType.RightArrow
            if universities
            else Qt.ArrowType.NoArrow
        )
        self.toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle.setStyleSheet(f"""
            QToolButton#PipelineToggle {{
                color: {self.accent};
                background: transparent;
                border: none;
                text-align: left;
                font-size: 10pt;
                font-weight: 700;
                padding: 7px 2px;
            }}
            QToolButton#PipelineToggle:hover {{
                color: #F0F5FC;
            }}
            QToolButton#PipelineToggle:disabled {{
                color: {self.accent};
            }}
        """)

        self.count_label = AnimatedNumber(start_count)
        self.count_label.setObjectName("PipelineCount")
        self.count_label.setMinimumWidth(30)
        self.count_label.setStyleSheet("""
            color: #EAF1F9;
            background: transparent;
            border: none;
            font-size: 9pt;
            font-weight: 800;
        """)

        header_layout.addWidget(self.toggle, 1)
        header_layout.addWidget(self.count_label)
        outer.addWidget(header)

        self.children_panel = QWidget()
        self.children_panel.setObjectName(
            "PipelineUniversityList"
        )
        self.children_panel.setStyleSheet("""
            QWidget#PipelineUniversityList {
                background: transparent;
                border: none;
            }
        """)

        self.children_layout = QVBoxLayout(self.children_panel)
        self.children_layout.setContentsMargins(28, 5, 5, 9)
        self.children_layout.setSpacing(7)

        section_label = QLabel(
            "INDIVIDUAL DRAFTS"
            if self.is_draft_group
            else "UNIVERSITIES"
        )
        section_label.setStyleSheet("""
            color: #8297AF;
            background: transparent;
            border: none;
            font-size: 8pt;
            font-weight: 750;
            letter-spacing: 1px;
            padding-bottom: 3px;
        """)
        self.children_layout.addWidget(section_label)

        for index, university in enumerate(universities):
            name = str(
                university.get("university_name")
                or "Unnamed university"
            ).strip()

            country = str(
                university.get("country")
                or "Country not specified"
            ).strip()

            entry = QWidget()
            entry.setStyleSheet(
                "background: transparent; border: none;"
            )

            entry_layout = QHBoxLayout(entry)
            entry_layout.setContentsMargins(0, 2, 0, 2)
            entry_layout.setSpacing(10)

            marker = QFrame()
            marker.setFixedWidth(3)
            marker.setMinimumHeight(34)
            marker.setStyleSheet(f"""
                background: {self.accent};
                border: none;
                border-radius: 1px;
            """)

            details = QVBoxLayout()
            details.setContentsMargins(0, 0, 0, 0)
            details.setSpacing(2)

            name_label = QLabel(name)
            name_label.setWordWrap(True)
            name_label.setStyleSheet("""
                color: #EAF1F9;
                background: transparent;
                border: none;
                font-size: 9.5pt;
                font-weight: 650;
                padding: 0;
            """)

            country_label = QLabel(country)
            country_label.setWordWrap(True)
            country_label.setStyleSheet("""
                color: #8297AF;
                background: transparent;
                border: none;
                font-size: 8pt;
                padding: 0;
            """)

            details.addWidget(name_label)
            details.addWidget(country_label)

            entry_layout.addWidget(marker)
            entry_layout.addLayout(details, 1)
            self.children_layout.addWidget(entry)

            if index < len(universities) - 1:
                separator = QFrame()
                separator.setFixedHeight(1)
                separator.setStyleSheet("""
                    background: #26374A;
                    border: none;
                """)
                self.children_layout.addWidget(separator)

        self.children_panel.setMaximumHeight(0)
        self.children_panel.setVisible(False)
        outer.addWidget(self.children_panel)

        self.toggle.toggled.connect(self._on_toggle)
        self.count_label.set_animated_value(start_count)

    def _on_toggle(self, expanded):
        self._toggle_children(expanded)
        self.expansion_changed.emit(self, expanded)

    def set_expanded(self, expanded):
        expanded = bool(expanded)

        if not self.toggle.isEnabled():
            return

        if self.toggle.isChecked() == expanded:
            return

        self.toggle.blockSignals(True)
        self.toggle.setChecked(expanded)
        self.toggle.blockSignals(False)

        self._toggle_children(expanded)

    def _toggle_children(self, expanded):
        self.toggle.setArrowType(
            Qt.ArrowType.DownArrow
            if expanded
            else Qt.ArrowType.RightArrow
        )

        if self._children_animation is not None:
            self._children_animation.stop()
            self._children_animation.deleteLater()
            self._children_animation = None

        if expanded:
            self.children_panel.setVisible(True)
            self.children_panel.setMaximumHeight(0)

            start_height = 0
            end_height = max(
                1,
                self.children_layout.sizeHint().height() + 4,
            )
        else:
            start_height = self.children_panel.height()
            end_height = 0
            self.children_panel.setMaximumHeight(
                max(0, start_height)
            )

        animation = QPropertyAnimation(
            self.children_panel,
            b"maximumHeight",
            self,
        )
        animation.setStartValue(start_height)
        animation.setEndValue(end_height)
        animation.setDuration(240)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.finished.connect(
            lambda a=animation, e=expanded:
                self._finish_children_animation(a, e)
        )

        self._children_animation = animation
        animation.start()

    def _finish_children_animation(self, animation, expanded):
        if self._children_animation is animation:
            self._children_animation = None

        if expanded:
            self.children_panel.setMaximumHeight(16777215)
        else:
            self.children_panel.setVisible(False)
            self.children_panel.setMaximumHeight(0)

        animation.deleteLater()


# ============================================================
# DASHBOARD
# ============================================================

class Dashboard(QWidget):
    """Dashboard backed by current SQLite records and activity."""

    def __init__(self, database):
        super().__init__()

        self.database = database
        self.kpi_cards = {}
        self.status_rows = {}
        self.pipeline_groups = []

        self._build_ui()

    # --------------------------------------------------------
    # BUILD UI
    # --------------------------------------------------------

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(15)

        # KPI cards

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(13)

        card_specs = (
            (
                "Universities",
                "university",
                "Institutions in your directory",
            ),
            (
                "Drafts Created",
                "mail",
                "Drafts created in the previous 24 hours",
            ),
            (
                "Emails Sent",
                "send",
                "Confirmed Gmail sent messages",
            ),
            (
                "Responses",
                "check",
                "Classified incoming university emails",
            ),
        )

        for title, icon_name, descriptor in card_specs:
            card = KpiCard(
                title,
                icon_name,
                KPI_COLORS[title],
                descriptor,
            )
            self.kpi_cards[title] = card
            kpi_row.addWidget(card, 1)

        root.addLayout(kpi_row)

        # Main panels

        panels_row = QHBoxLayout()
        panels_row.setSpacing(15)

        # Application status panel

        status_panel = QFrame()
        status_panel.setObjectName("DashboardPanel")
        status_panel.setMinimumWidth(0)
        status_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        status_layout = QVBoxLayout(status_panel)
        status_layout.setContentsMargins(19, 14, 19, 14)
        status_layout.setSpacing(5)

        status_heading = QHBoxLayout()
        status_heading.setSpacing(10)

        status_icon = QLabel()
        status_icon.setFixedSize(25, 25)
        status_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status_icon.setPixmap(
            make_icon("pie-chart", "#70CFFF", 23).pixmap(23, 23)
        )

        status_title = QLabel("Application Status")
        status_title.setObjectName("PanelTitle")

        status_heading.addWidget(status_icon)
        status_heading.addWidget(status_title)
        status_heading.addStretch(1)

        status_subtitle = QLabel(
            "Current distribution of your outreach pipeline."
        )
        status_subtitle.setObjectName("PanelSubtitle")
        status_subtitle.setWordWrap(True)

        status_layout.addLayout(status_heading)
        status_layout.addWidget(status_subtitle)

        donut_container = QWidget()
        donut_container.setStyleSheet(
            "background: transparent; border: none;"
        )

        donut_layout = QVBoxLayout(donut_container)
        donut_layout.setContentsMargins(0, 2, 0, 0)
        donut_layout.setSpacing(5)
        donut_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.donut = StatusDonut()
        donut_layout.addWidget(
            self.donut,
            0,
            Qt.AlignmentFlag.AlignHCenter,
        )

        total_applications = QLabel("CURRENT PIPELINE ITEMS")
        total_applications.setAlignment(
            Qt.AlignmentFlag.AlignHCenter
        )
        total_applications.setStyleSheet("""
            QLabel {
                color: #91A5BC;
                background: transparent;
                border: none;
                font-size: 8pt;
                font-weight: 750;
                letter-spacing: 1.2px;
            }
        """)

        donut_layout.addWidget(total_applications)
        status_layout.addWidget(donut_container)

        breakdown_heading = QHBoxLayout()
        breakdown_heading.setContentsMargins(0, 3, 0, 0)
        breakdown_heading.setSpacing(8)

        breakdown_icon = QLabel()
        breakdown_icon.setFixedSize(18, 18)
        breakdown_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        breakdown_icon.setPixmap(
            make_icon("list", "#8EA9C7", 17).pixmap(17, 17)
        )

        breakdown_title = QLabel("Status Breakdown")
        breakdown_title.setStyleSheet("""
            color: #DCE7F4;
            background: transparent;
            border: none;
            font-size: 10pt;
            font-weight: 750;
        """)

        breakdown_heading.addWidget(breakdown_icon)
        breakdown_heading.addWidget(breakdown_title)
        breakdown_heading.addStretch(1)
        status_layout.addLayout(breakdown_heading)

        rows_column = QVBoxLayout()
        rows_column.setContentsMargins(0, 3, 0, 3)
        rows_column.setSpacing(5)

        for status in STATUS_ORDER:
            row = StatusRow(status)
            self.status_rows[status] = row
            rows_column.addWidget(row, 1)

        status_layout.addLayout(rows_column, 1)

        # University pipeline panel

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
        pipeline_icon.setPixmap(
            make_icon("history", "#70CFFF", 23).pixmap(23, 23)
        )

        pipeline_title = QLabel("University Pipeline")
        pipeline_title.setObjectName("PanelTitle")

        pipeline_heading.addWidget(pipeline_icon)
        pipeline_heading.addWidget(pipeline_title)
        pipeline_heading.addStretch(1)

        pipeline_subtitle = QLabel(
            "All current records from your outreach history."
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
        self.pipeline_content_layout = QVBoxLayout(
            self.pipeline_content
        )
        self.pipeline_content_layout.setContentsMargins(
            0, 5, 2, 3
        )
        self.pipeline_content_layout.setSpacing(8)

        self.pipeline_scroll.setWidget(self.pipeline_content)
        pipeline_layout.addWidget(self.pipeline_scroll, 1)

        panels_row.addWidget(status_panel, 1)
        panels_row.addWidget(pipeline_panel, 1)
        root.addLayout(panels_row, 1)

        # Styling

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
                background: transparent;
                border: none;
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

    # --------------------------------------------------------
    # DATABASE ACCESS
    # --------------------------------------------------------

    def _get_draft_records(self):
        """
        Retrieve all draft records currently retained for active
        universities.

        This is the source for:
        - Application Status / Draft Created.
        - University Pipeline / Draft Created.

        There is deliberately no 24-hour filter here.
        """
        with self.database.connect() as connection:
            rows = connection.execute("""
                SELECT
                    d.id AS draft_id,
                    d.university_id,
                    d.campaign_id,
                    d.recipient_email,
                    d.subject,
                    d.review_status,
                    d.created_at,
                    u.university_name,
                    u.country
                FROM generated_email_drafts AS d
                INNER JOIN universities AS u
                    ON u.id = d.university_id
                WHERE u.archived_at IS NULL
                ORDER BY
                    d.created_at DESC,
                    d.id DESC
            """).fetchall()

        return [dict(row) for row in rows]

    def _get_draft_count(self, draft_records=None):
        """
        Count drafts created in the previous 24 hours.

        This method is used exclusively by the Drafts Created KPI.
        It does not determine the Draft Created pipeline count.
        """
        if draft_records is None:
            draft_records = self._get_draft_records()

        now = datetime.now().astimezone()

        return sum(
            1
            for draft in draft_records
            if is_within_previous_24_hours(
                draft.get("created_at"),
                now,
            )
        )

    def _get_sent_count(self):
        """
        Count all distinct Gmail-confirmed sent messages.

        This remains a cumulative count.
        """
        with self.database.connect() as connection:
            row = connection.execute("""
                SELECT COUNT(
                    DISTINCT NULLIF(TRIM(a.gmail_message_id), '')
                ) AS total
                FROM activity_history AS a
                INNER JOIN universities AS u
                    ON u.id = a.university_id
                WHERE u.archived_at IS NULL
                  AND a.event_type = 'Email Sent'
                  AND a.gmail_message_id IS NOT NULL
                  AND TRIM(a.gmail_message_id) != ''
            """).fetchone()

        return int(row["total"] if row else 0)

    def _get_response_count(self):
        """
        Count all distinct classified incoming university messages.

        The actual university status is determined by the saved
        classification: Replied, Accepted, or Declined.
        """
        placeholders = ",".join(
            "?" for _ in RESPONSE_ELIGIBLE_STATUSES
        )

        query = f"""
            SELECT COUNT(
                DISTINCT NULLIF(TRIM(a.gmail_message_id), '')
            ) AS total
            FROM activity_history AS a
            INNER JOIN universities AS u
                ON u.id = a.university_id
            WHERE u.archived_at IS NULL
              AND a.event_type = 'Incoming Email Classified'
              AND a.gmail_message_id IS NOT NULL
              AND TRIM(a.gmail_message_id) != ''
              AND a.previous_status IN ({placeholders})
        """

        with self.database.connect() as connection:
            row = connection.execute(
                query,
                RESPONSE_ELIGIBLE_STATUSES,
            ).fetchone()

        return int(row["total"] if row else 0)

    def _get_dashboard_data(self):
        """
        Build the dashboard snapshot.

        Drafts Created KPI:
            Drafts created during the previous 24 hours.

        Application Status / Draft Created:
            All individual draft records currently retained.

        University Pipeline / Draft Created:
            The same individual draft records.

        Other lifecycle categories:
            Active universities grouped by persisted current_status.
        """
        universities = self.database.get_universities()

        # Retrieve the full current draft collection once.
        draft_records = self._get_draft_records()

        status_counts = {
            status: 0
            for status in STATUS_ORDER
        }

        # University lifecycle categories.
        for university in universities:
            status = normalize_status(
                university.get("current_status")
            )

            # Draft Created is not counted from university rows.
            # It is counted from actual individual draft records.
            if status == "Draft Created":
                continue

            if status in status_counts:
                status_counts[status] += 1

        # Current Draft Created status: all draft records.
        status_counts["Draft Created"] = len(draft_records)

        # Recent Drafts KPI: only drafts created within 24 hours.
        recent_drafts = self._get_draft_count(draft_records)

        return {
            "total": len(universities),
            "drafts": recent_drafts,
            "sent": self._get_sent_count(),
            "responses": self._get_response_count(),
            "status_counts": status_counts,
            "universities": universities,
            "draft_records": draft_records,
        }

    # --------------------------------------------------------
    # REFRESH DASHBOARD
    # --------------------------------------------------------

    def refresh(self):
        """Reload the dashboard from SQLite."""

        try:
            data = self._get_dashboard_data()

        except Exception as error:
            print(f"Dashboard refresh failed: {error}")
            return

        self.kpi_cards["Universities"].set_value(data["total"])

        # This KPI is intentionally a rolling 24-hour count.
        self.kpi_cards["Drafts Created"].set_value(data["drafts"])

        self.kpi_cards["Emails Sent"].set_value(data["sent"])
        self.kpi_cards["Responses"].set_value(data["responses"])

        counts = data["status_counts"]

        # The donut represents pipeline items:
        # draft records plus universities in other statuses.
        total = sum(counts.values())

        self.donut.set_data(counts)

        for status, row in self.status_rows.items():
            fraction = (
                counts[status] / total
                if total
                else 0.0
            )
            row.set_data(counts[status], fraction)

        self._refresh_pipeline(
            data["universities"],
            data["draft_records"],
        )

    # --------------------------------------------------------
    # PIPELINE EXPANSION
    # --------------------------------------------------------

    def _handle_pipeline_expansion(self, active_group, expanded):
        """Allow only one pipeline status to remain expanded."""

        if not expanded:
            return

        for group in self.pipeline_groups:
            if group is not active_group:
                group.set_expanded(False)

    # --------------------------------------------------------
    # REFRESH UNIVERSITY PIPELINE
    # --------------------------------------------------------

    def _refresh_pipeline(self, universities, draft_records=None):
        """
        Display the current pipeline.

        Draft Created:
            One row per current individual draft record.

        Other statuses:
            One row per active university in its persisted status.

        The pipeline has no date restriction.
        """
        self.pipeline_groups.clear()

        while self.pipeline_content_layout.count():
            item = self.pipeline_content_layout.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

        draft_records = draft_records or []

        grouped = defaultdict(list)

        # Draft Created: individual draft records.
        for draft in draft_records:
            grouped["Draft Created"].append({
                "id": draft.get("draft_id"),
                "university_id": draft.get("university_id"),
                "university_name": draft.get("university_name"),
                "country": draft.get("country"),
                "recipient_email": draft.get("recipient_email"),
                "subject": draft.get("subject"),
                "review_status": draft.get("review_status"),
                "created_at": draft.get("created_at"),
                "campaign_id": draft.get("campaign_id"),
            })

        # Remaining statuses: university records.
        for university in universities:
            status = normalize_status(
                university.get("current_status")
            )

            if status == "Draft Created":
                continue

            if status in STATUS_ORDER:
                grouped[status].append(university)

        # Render all six categories in lifecycle order.
        for status in STATUS_ORDER:
            records = grouped.get(status, [])

            if status == "Draft Created":
                records = sorted(
                    records,
                    key=lambda record: (
                        str(
                            record.get("university_name") or ""
                        ).casefold(),
                        str(record.get("created_at") or ""),
                        int(record.get("id") or 0),
                    ),
                    reverse=True,
                )
            else:
                records = sorted(
                    records,
                    key=lambda record: (
                        str(
                            record.get("university_name") or ""
                        ).casefold(),
                        int(record.get("id") or 0),
                    ),
                )

            group = PipelineGroup(
                status,
                records,
                start_count=len(records),
            )

            group.expansion_changed.connect(
                self._handle_pipeline_expansion
            )

            self.pipeline_groups.append(group)
            self.pipeline_content_layout.addWidget(group)

        if not universities and not draft_records:
            empty = QLabel(
                "No university or draft records have been added yet."
            )
            empty.setObjectName("PipelineEmpty")
            empty.setWordWrap(True)
            empty.setStyleSheet("""
                color: #8FA3BA;
                padding: 12px 5px;
                font-size: 9pt;
            """)
            self.pipeline_content_layout.addWidget(empty)

        self.pipeline_content_layout.addStretch(1)

    # --------------------------------------------------------
    # RESET ANIMATIONS
    # --------------------------------------------------------

    def _reset_dashboard_animations(self):
        for card in self.kpi_cards.values():
            card.value_label.reset_to_zero()

        self.donut.reset_animation()

        for row in self.status_rows.values():
            row.reset_animation()

    # --------------------------------------------------------
    # PAGE EVENTS
    # --------------------------------------------------------

    def showEvent(self, event):
        """Restart dashboard animations whenever the page opens."""

        super().showEvent(event)
        self._reset_dashboard_animations()
        self.refresh()

    def update_dashboard(self):
        """Compatibility alias used by the main application."""

        self.refresh()
