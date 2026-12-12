
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
    QPolygon,
)
from PySide6.QtWidgets import QWidget


ICON_NAMES = {
    "dashboard", "home", "house",
    "university", "building", "outreach",
    "mail", "email",
    "file-text", "file", "template",
    "edit", "pen-line", "sparkles", "wand-sparkles",
    "search", "plus", "minus",
    "trash", "trash-2", "delete",
    "refresh", "refresh-cw",
    "download", "upload", "file-input", "file-output",
    "filter", "settings",
    "clock", "history",
    "check", "check-circle",
    "x", "close",
    "chevron-down", "chevron-up",
    "chevron-left", "chevron-right",
    "arrow-left", "arrow-right", "arrow-up",
    "send", "eye", "eye-off", "copy", "save",
    "folder", "folder-open",
    "more-horizontal", "more-vertical", "menu",
    "users", "user", "globe", "link", "external-link",
    "alert-circle", "info", "help-circle",
    "cpu", "database", "activity",
    "play", "pause", "stop",
    "calendar", "list", "grid", "pie-chart",
    "message-circle", "message-square",
    "star", "lock", "unlock",
    "wifi", "wifi-off",
}


def _line(painter, x1, y1, x2, y2):
    painter.drawLine(
        int(x1), int(y1),
        int(x2), int(y2),
    )


def _polyline(painter, points):
    polygon = QPolygon()

    for x, y in points:
        polygon.append(QPoint(int(x), int(y)))

    painter.drawPolyline(polygon)


def _circle(painter, x, y, width, height):
    painter.drawEllipse(
        int(x), int(y),
        int(width), int(height),
    )


def _rect(painter, x, y, width, height):
    painter.drawRect(
        int(x), int(y),
        int(width), int(height),
    )


def _rounded_rect(painter, x, y, width, height, radius=3):
    painter.drawRoundedRect(
        int(x), int(y),
        int(width), int(height),
        radius, radius,
    )


def draw_icon(name, color="#AAB8CC", size=24):
    """Render a named vector icon into a transparent QPixmap."""

    if name not in ICON_NAMES:
        raise ValueError(
            f"Unsupported icon name: '{name}'. "
            f"Add it to ICON_NAMES and implement its drawing."
        )

    size = max(1, int(size))

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    pen = QPen(QColor(color))
    pen.setWidthF(max(1.5, size / 16))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    scale = size / 24
    painter.scale(scale, scale)

    # ---------------------------------------------------------
    # NAVIGATION AND BRANDING
    # ---------------------------------------------------------

    if name == "dashboard":
        # Four-panel dashboard grid.
        for x in (4, 13):
            for y in (4, 13):
                _rounded_rect(painter, x, y, 7, 7, 1)

    elif name in ("home", "house"):
        _polyline(painter, [(3, 10), (12, 3), (21, 10)])
        _polyline(painter, [(5, 9), (5, 21), (19, 21), (19, 9)])
        _rect(painter, 9, 14, 6, 7)

    elif name in ("university", "building"):
        _polyline(painter, [(3, 8), (12, 3), (21, 8)])
        _line(painter, 4, 9, 20, 9)
        _line(painter, 4, 20, 20, 20)

        for x in (6, 10, 14, 18):
            _line(painter, x, 10, x, 19)

    elif name == "outreach":
        # Connected nodes representing institutional outreach.
        _line(painter, 12, 8, 6, 15)
        _line(painter, 12, 8, 18, 15)
        _line(painter, 8, 18, 16, 18)

        _circle(painter, 9, 3, 6, 6)
        _circle(painter, 3, 15, 6, 6)
        _circle(painter, 15, 15, 6, 6)

    # ---------------------------------------------------------
    # EMAIL AND DOCUMENTS
    # ---------------------------------------------------------

    elif name in ("mail", "email"):
        _rounded_rect(painter, 3, 5, 18, 14)
        _polyline(painter, [(4, 7), (12, 13), (20, 7)])

    elif name in ("file-text", "file", "template"):
        _polyline(
            painter,
            [(6, 3), (15, 3), (19, 7), (19, 21), (6, 21), (6, 3)],
        )
        _polyline(painter, [(15, 3), (15, 7), (19, 7)])
        _line(painter, 9, 12, 16, 12)
        _line(painter, 9, 16, 16, 16)

    elif name == "file-input":
        _polyline(
            painter,
            [(6, 3), (15, 3), (19, 7), (19, 21), (6, 21), (6, 3)],
        )
        _polyline(painter, [(15, 3), (15, 7), (19, 7)])
        _line(painter, 3, 13, 13, 13)
        _polyline(painter, [(9, 9), (13, 13), (9, 17)])

    elif name == "file-output":
        _polyline(
            painter,
            [(6, 3), (15, 3), (19, 7), (19, 21), (6, 21), (6, 3)],
        )
        _polyline(painter, [(15, 3), (15, 7), (19, 7)])
        _line(painter, 3, 13, 13, 13)
        _polyline(painter, [(7, 9), (3, 13), (7, 17)])

    # ---------------------------------------------------------
    # EDITING AND AI
    # ---------------------------------------------------------

    elif name == "edit":
        _line(painter, 4, 20, 18, 6)
        _line(painter, 15, 5, 19, 9)
        _line(painter, 4, 20, 3, 22)
        _line(painter, 3, 22, 9, 21)

    elif name == "pen-line":
        _line(painter, 4, 20, 20, 4)
        _line(painter, 15, 4, 20, 9)
        _line(painter, 4, 20, 3, 22)
        _line(painter, 3, 22, 9, 21)
        _line(painter, 9, 21, 20, 10)

    elif name in ("sparkles", "wand-sparkles"):
        if name == "sparkles":
            _polyline(
                painter,
                [
                    (12, 2), (14.5, 9.5), (22, 12),
                    (14.5, 14.5), (12, 22), (9.5, 14.5),
                    (2, 12), (9.5, 9.5), (12, 2),
                ],
            )
            _polyline(
                painter,
                [
                    (19, 2), (20, 5), (23, 6),
                    (20, 7), (19, 10), (18, 7),
                    (15, 6), (18, 5), (19, 2),
                ],
            )
        else:
            # Magic wand with separate sparkles.
            _line(painter, 4, 20, 15, 9)
            _line(painter, 3, 5, 6, 8)
            _line(painter, 6, 3, 6, 7)
            _line(painter, 3, 6, 7, 6)
            _line(painter, 17, 3, 17, 9)
            _line(painter, 14, 6, 20, 6)
            _line(painter, 16, 14, 19, 17)
            _line(painter, 19, 14, 19, 17)
            _line(painter, 17, 16, 21, 16)

    # ---------------------------------------------------------
    # SEARCH AND ACTIONS
    # ---------------------------------------------------------

    elif name == "search":
        _circle(painter, 3, 3, 13, 13)
        _line(painter, 15, 15, 21, 21)

    elif name == "plus":
        _line(painter, 12, 4, 12, 20)
        _line(painter, 4, 12, 20, 12)

    elif name == "minus":
        _line(painter, 4, 12, 20, 12)

    elif name in ("trash", "delete", "trash-2"):
        _line(painter, 4, 6, 20, 6)
        _line(painter, 9, 6, 9, 4)
        _line(painter, 9, 4, 15, 4)
        _line(painter, 15, 4, 15, 6)

        _polyline(
            painter,
            [(6, 7), (7, 20), (17, 20), (18, 7)],
        )

        _line(painter, 10, 10, 10, 17)
        _line(painter, 14, 10, 14, 17)

    elif name in ("refresh", "refresh-cw"):
        _polyline(painter, [(20, 8), (20, 3), (15, 3)])
        _polyline(painter, [(20, 4), (16, 8), (12, 10)])
        _polyline(painter, [(4, 16), (4, 21), (9, 21)])
        _polyline(painter, [(4, 20), (8, 16), (12, 14)])

    elif name == "download":
        _line(painter, 12, 3, 12, 15)
        _polyline(painter, [(7, 11), (12, 16), (17, 11)])
        _line(painter, 4, 20, 20, 20)

    elif name == "upload":
        _line(painter, 12, 16, 12, 4)
        _polyline(painter, [(7, 9), (12, 4), (17, 9)])
        _line(painter, 4, 20, 20, 20)

    elif name == "filter":
        _polyline(
            painter,
            [(3, 5), (21, 5), (14, 13), (14, 20),
             (10, 18), (10, 13), (3, 5)],
        )

    elif name == "settings":
        _circle(painter, 8, 8, 8, 8)
        _circle(painter, 10, 10, 4, 4)

        for x1, y1, x2, y2 in (
            (12, 2, 12, 5),
            (12, 19, 12, 22),
            (2, 12, 5, 12),
            (19, 12, 22, 12),
            (5, 5, 7, 7),
            (17, 17, 19, 19),
            (5, 19, 7, 17),
            (17, 7, 19, 5),
        ):
            _line(painter, x1, y1, x2, y2)

    # ---------------------------------------------------------
    # TIME AND HISTORY
    # ---------------------------------------------------------

    elif name == "clock":
        _circle(painter, 3, 3, 18, 18)
        _line(painter, 12, 6, 12, 12)
        _line(painter, 12, 12, 17, 15)

    elif name == "history":
        _polyline(painter, [(3, 8), (3, 3), (8, 3)])
        _polyline(painter, [(3, 3), (8, 8), (12, 10)])
        _circle(painter, 5, 5, 16, 16)
        _line(painter, 12, 9, 12, 13)
        _line(painter, 12, 13, 16, 15)

    # ---------------------------------------------------------
    # STATUS AND NAVIGATION
    # ---------------------------------------------------------

    elif name in ("check", "check-circle"):
        if name == "check-circle":
            _circle(painter, 3, 3, 18, 18)

        _polyline(painter, [(6, 12), (10, 16), (18, 8)])

    elif name in ("x", "close"):
        _line(painter, 5, 5, 19, 19)
        _line(painter, 19, 5, 5, 19)

    elif name == "chevron-down":
        _polyline(painter, [(5, 9), (12, 16), (19, 9)])

    elif name == "chevron-up":
        _polyline(painter, [(5, 15), (12, 8), (19, 15)])

    elif name == "chevron-left":
        _polyline(painter, [(15, 5), (8, 12), (15, 19)])

    elif name == "chevron-right":
        _polyline(painter, [(9, 5), (16, 12), (9, 19)])

    elif name == "arrow-left":
        _line(painter, 20, 12, 4, 12)
        _polyline(painter, [(10, 6), (4, 12), (10, 18)])

    elif name == "arrow-right":
        _line(painter, 4, 12, 20, 12)
        _polyline(painter, [(14, 6), (20, 12), (14, 18)])

    elif name == "arrow-up":
        _line(painter, 12, 20, 12, 4)
        _polyline(painter, [(6, 10), (12, 4), (18, 10)])

    elif name == "send":
        _polyline(
            painter,
            [(3, 4), (21, 12), (3, 20), (7, 12), (3, 4)],
        )
        _line(painter, 7, 12, 21, 12)

    # ---------------------------------------------------------
    # VISIBILITY AND FILE OPERATIONS
    # ---------------------------------------------------------

    elif name == "eye":
        _polyline(
            painter,
            [(2, 12), (7, 6), (12, 4), (17, 6),
             (22, 12), (17, 18), (12, 20), (7, 18), (2, 12)],
        )
        _circle(painter, 9, 9, 6, 6)

    elif name == "eye-off":
        _polyline(painter, [(3, 12), (7, 7), (12, 5), (17, 7), (21, 12)])
        _line(painter, 3, 3, 21, 21)
        _polyline(painter, [(5, 16), (9, 19), (14, 19)])

    elif name == "copy":
        _rounded_rect(painter, 8, 8, 12, 13)
        _rounded_rect(painter, 4, 3, 12, 13)

    elif name == "save":
        _polyline(
            painter,
            [(4, 3), (17, 3), (20, 6), (20, 21), (4, 21), (4, 3)],
        )
        _rect(painter, 8, 3, 8, 7)
        _rect(painter, 8, 14, 8, 7)

    elif name in ("folder", "folder-open"):
        _polyline(
            painter,
            [(3, 6), (10, 6), (12, 9), (21, 9),
             (19, 19), (3, 19), (3, 6)],
        )

        if name == "folder-open":
            _line(painter, 3, 13, 21, 13)

    # ---------------------------------------------------------
    # MENUS AND USERS
    # ---------------------------------------------------------

    elif name == "more-horizontal":
        for x in (5, 11, 17):
            _circle(painter, x, 10, 3, 3)

    elif name == "more-vertical":
        for y in (5, 11, 17):
            _circle(painter, 10, y, 3, 3)

    elif name == "menu":
        for y in (6, 11, 16):
            _line(painter, 4, y, 20, y)

    elif name == "users":
        _circle(painter, 8, 3, 7, 7)
        _circle(painter, 16, 5, 5, 5)

        _polyline(
            painter,
            [(3, 21), (3, 17), (5, 14), (9, 13),
             (13, 14), (15, 17), (15, 21)],
        )

        _polyline(painter, [(15, 14), (19, 15), (21, 18), (21, 21)])

    elif name == "user":
        _circle(painter, 8, 3, 8, 8)
        _polyline(
            painter,
            [(4, 21), (5, 17), (8, 14), (16, 14), (19, 17), (20, 21)],
        )

    elif name == "globe":
        _circle(painter, 3, 3, 18, 18)
        _line(painter, 3, 12, 21, 12)
        _polyline(painter, [(12, 3), (8, 7), (7, 12), (8, 17), (12, 21)])
        _polyline(painter, [(12, 3), (16, 7), (17, 12), (16, 17), (12, 21)])

    elif name == "link":
        _polyline(
            painter,
            [(10, 7), (7, 7), (4, 10), (4, 17),
             (7, 20), (14, 20), (17, 17)],
        )
        _polyline(
            painter,
            [(14, 4), (20, 4), (20, 10)],
        )
        _line(painter, 20, 4, 11, 13)

    elif name == "external-link":
        _polyline(
            painter,
            [(13, 4), (20, 4), (20, 11)],
        )
        _line(painter, 20, 4, 11, 13)
        _polyline(
            painter,
            [(17, 13), (17, 20), (4, 20), (4, 7), (11, 7)],
        )

    # ---------------------------------------------------------
    # INFORMATION
    # ---------------------------------------------------------

    elif name == "alert-circle":
        _circle(painter, 3, 3, 18, 18)
        _line(painter, 12, 7, 12, 13)
        _circle(painter, 11, 16, 2, 2)

    elif name == "info":
        _circle(painter, 3, 3, 18, 18)
        _line(painter, 12, 11, 12, 17)
        _circle(painter, 11, 6, 2, 2)

    elif name == "help-circle":
        _circle(painter, 3, 3, 18, 18)
        painter.drawText(8, 17, "?")

    # ---------------------------------------------------------
    # SYSTEM AND CONNECTIVITY
    # ---------------------------------------------------------

    elif name == "cpu":
        _rounded_rect(painter, 5, 5, 14, 14)
        _rect(painter, 9, 9, 6, 6)

        for x in (8, 12, 16):
            _line(painter, x, 2, x, 5)
            _line(painter, x, 19, x, 22)

        for y in (8, 12, 16):
            _line(painter, 2, y, 5, y)
            _line(painter, 19, y, 22, y)

    elif name == "database":
        _polyline(
            painter,
            [(4, 6), (5, 4), (12, 3), (19, 4),
             (20, 6), (19, 9), (12, 10), (5, 9), (4, 6)],
        )
        _polyline(
            painter,
            [(4, 6), (4, 18), (5, 20), (12, 21),
             (19, 20), (20, 18), (20, 6)],
        )
        _polyline(
            painter,
            [(4, 12), (5, 14), (12, 15), (19, 14), (20, 12)],
        )

    elif name == "activity":
        _polyline(
            painter,
            [(2, 12), (6, 12), (9, 5), (13, 19),
             (16, 9), (18, 12), (22, 12)],
        )

    elif name in ("wifi", "wifi-off"):
        _polyline(painter, [(3, 9), (7, 6), (12, 5), (17, 6), (21, 9)])
        _polyline(painter, [(7, 13), (10, 11), (14, 11), (17, 13)])
        _circle(painter, 11, 17, 2, 2)

        if name == "wifi-off":
            _line(painter, 3, 3, 21, 21)

    # ---------------------------------------------------------
    # MEDIA AND COMMUNICATION
    # ---------------------------------------------------------

    elif name == "play":
        painter.setBrush(QColor(color))
        painter.drawPolygon(
            QPolygon([
                QPoint(7, 4),
                QPoint(19, 12),
                QPoint(7, 20),
            ])
        )

    elif name == "pause":
        _rect(painter, 7, 5, 3, 14)
        _rect(painter, 14, 5, 3, 14)

    elif name == "stop":
        _rounded_rect(painter, 6, 6, 12, 12)

    elif name == "calendar":
        _rounded_rect(painter, 3, 5, 18, 16)
        _line(painter, 3, 10, 21, 10)
        _line(painter, 8, 3, 8, 7)
        _line(painter, 16, 3, 16, 7)

    elif name == "list":
        for y in (6, 12, 18):
            _circle(painter, 3, y - 1, 2, 2)
            _line(painter, 8, y, 21, y)

    elif name == "grid":
        for x in (4, 13):
            for y in (4, 13):
                _rounded_rect(painter, x, y, 7, 7, 1)

    elif name == "pie-chart":
        _polyline(painter, [(12, 3), (12, 12), (21, 12)])
        _polyline(painter, [(12, 3), (17, 5), (20, 9), (21, 12)])
        _polyline(
            painter,
            [(21, 14), (19, 18), (15, 20), (10, 21),
             (6, 19), (3, 15), (3, 10), (5, 6), (9, 4), (12, 3)],
        )

    elif name == "message-circle":
        _circle(painter, 3, 3, 18, 17)
        _polyline(painter, [(7, 18), (6, 22), (12, 19)])

    elif name == "message-square":
        _rounded_rect(painter, 3, 3, 18, 16)
        _polyline(painter, [(7, 19), (7, 22), (12, 19)])

    elif name == "star":
        _polyline(
            painter,
            [
                (12, 2), (15, 9), (22, 9), (16, 14),
                (18, 21), (12, 17), (6, 21), (8, 14),
                (2, 9), (9, 9), (12, 2),
            ],
        )

    elif name == "lock":
        _rounded_rect(painter, 5, 10, 14, 11)
        _polyline(painter, [(8, 10), (8, 7), (10, 4), (14, 4), (16, 7), (16, 10)])

    elif name == "unlock":
        _rounded_rect(painter, 5, 10, 14, 11)
        _polyline(painter, [(8, 10), (8, 7), (10, 4), (14, 4)])

    painter.end()
    return pixmap


def make_icon(name, color="#AAB8CC", size=24):
    """Create a QIcon from a custom-drawn icon."""
    return QIcon(draw_icon(name, color, size))


class IconWidget(QWidget):
    """Widget for displaying a custom icon."""

    def __init__(self, name, color="#AAB8CC", size=24, parent=None):
        super().__init__(parent)

        self.icon_name = name
        self.icon_color = color
        self.icon_size = size

        self.setFixedSize(size, size)

    def set_icon(self, name, color=None):
        self.icon_name = name

        if color is not None:
            self.icon_color = color

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        pixmap = draw_icon(
            self.icon_name,
            self.icon_color,
            self.icon_size,
        )

        painter.drawPixmap(0, 0, pixmap)
        painter.end()
