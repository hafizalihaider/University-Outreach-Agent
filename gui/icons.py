
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import (
    QPainter,
    QPen,
    QColor,
    QPixmap,
    QIcon,
    QPolygonF,
    QPainterPath,
)
from PySide6.QtWidgets import QWidget


ICON_NAMES = {
    "dashboard",
    "university",
    "mail",
    "send",
    "history",
    "activity",
    "check",
    "cross",
    "outreach",
    "filter",
    "x",
    "refresh-cw",
    "edit",
    "plus",
    "trash-2",
    "file-input",
    "file-output",
    "chevron-left",
    "chevron-right",
    "arrow-up",
    "house",
    "file-text",
    "file-spreadsheet",
    "file-pdf",
    "folder-open",
    "save",
    "search",
    "download",
    "upload",
    "check-circle",
    "settings",
}


def _line(painter, x1, y1, x2, y2):
    painter.drawLine(
        QPointF(x1, y1),
        QPointF(x2, y2)
    )


def _polyline(painter, points):
    path = QPainterPath()
    path.moveTo(points[0][0], points[0][1])

    for x, y in points[1:]:
        path.lineTo(x, y)

    painter.drawPath(path)


def draw_icon(painter, name, color, rect):
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    scale = min(rect.width(), rect.height()) / 24

    painter.translate(rect.x(), rect.y())
    painter.scale(scale, scale)

    pen = QPen(QColor(color), 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    # ---------------------------------------------------------
    # NAVIGATION
    # ---------------------------------------------------------

    if name == "dashboard":
        painter.drawRoundedRect(QRectF(3, 3, 8, 8), 1.5, 1.5)
        painter.drawRoundedRect(QRectF(13, 3, 8, 8), 1.5, 1.5)
        painter.drawRoundedRect(QRectF(3, 13, 8, 8), 1.5, 1.5)
        painter.drawRoundedRect(QRectF(13, 13, 8, 8), 1.5, 1.5)

    elif name == "university":
        _polyline(painter, [
            (3, 8), (12, 3), (21, 8)
        ])
        _line(painter, 3, 8, 21, 8)
        _line(painter, 4, 20, 20, 20)
        _line(painter, 3, 22, 21, 22)

        for x in (6, 10, 14, 18):
            _line(painter, x, 9, x, 19)

    elif name == "mail":
        painter.drawRoundedRect(QRectF(2.5, 5, 19, 14), 2, 2)
        _line(painter, 3.5, 7, 12, 13.5)
        _line(painter, 20.5, 7, 12, 13.5)

    elif name == "send":
        painter.drawPolygon(QPolygonF([
            QPointF(2, 11),
            QPointF(21.5, 2.5),
            QPointF(15, 21.5),
            QPointF(11, 13),
        ]))
        _line(painter, 11, 13, 21.5, 2.5)

    elif name == "history":
        painter.drawEllipse(QRectF(3, 3, 18, 18))
        _line(painter, 12, 6.5, 12, 12)
        _line(painter, 12, 12, 16, 14.5)

    elif name == "activity":
        _polyline(painter, [
            (2, 13), (6, 13), (9, 6),
            (13, 18), (16, 11), (22, 11)
        ])

    elif name == "outreach":
        _line(painter, 6, 7, 17, 5)
        _line(painter, 6, 7, 12, 18)
        _line(painter, 17, 5, 12, 18)

        painter.drawEllipse(QRectF(3.5, 4.5, 5, 5))
        painter.drawEllipse(QRectF(14.5, 2.5, 5, 5))
        painter.drawEllipse(QRectF(9.5, 15.5, 5, 5))

    # ---------------------------------------------------------
    # ACTIONS
    # ---------------------------------------------------------

    elif name == "plus":
        _line(painter, 12, 4, 12, 20)
        _line(painter, 4, 12, 20, 12)

    elif name in ("x", "cross"):
        if name == "cross":
            painter.drawEllipse(QRectF(2.5, 2.5, 19, 19))

        _line(painter, 7, 7, 17, 17)
        _line(painter, 17, 7, 7, 17)

    elif name == "check":
        painter.drawEllipse(QRectF(2.5, 2.5, 19, 19))
        _polyline(painter, [
            (7, 12), (10.5, 15.5), (17.5, 8)
        ])

    elif name == "check-circle":
        painter.drawEllipse(QRectF(2.5, 2.5, 19, 19))
        _polyline(painter, [
            (7, 12), (10.5, 15.5), (17.5, 8)
        ])

    elif name == "edit":
        _polyline(painter, [
            (4, 17), (3, 21), (7, 20), (19, 8)
        ])
        painter.drawPolygon(QPolygonF([
            QPointF(16, 5),
            QPointF(19, 2),
            QPointF(22, 5),
            QPointF(19, 8),
        ]))
        _line(painter, 4, 17, 7, 20)

    elif name == "trash-2":
        _line(painter, 4, 6, 20, 6)
        _line(painter, 9, 6, 9, 3)
        _line(painter, 9, 3, 15, 3)
        _line(painter, 15, 3, 15, 6)

        painter.drawRoundedRect(QRectF(6, 7, 12, 14), 1.5, 1.5)

        _line(painter, 10, 10, 10, 18)
        _line(painter, 14, 10, 14, 18)

    elif name == "filter":
        _polyline(painter, [
            (3, 5), (21, 5), (14, 12),
            (14, 19), (10, 21), (10, 12), (3, 5)
        ])

    elif name == "refresh-cw":
        painter.drawArc(
            QRectF(4, 4, 16, 16),
            35 * 16,
            285 * 16
        )
        _polyline(painter, [
            (16, 3), (21, 4), (20, 9)
        ])
        _polyline(painter, [
            (8, 21), (3, 20), (4, 15)
        ])

    elif name == "search":
        painter.drawEllipse(QRectF(3, 3, 13, 13))
        _line(painter, 14, 14, 21, 21)

    elif name == "settings":
        painter.drawEllipse(QRectF(8, 8, 8, 8))
        painter.drawEllipse(QRectF(3, 3, 18, 18))

        for angle in range(0, 360, 45):
            import math
            radians = math.radians(angle)
            x1 = 12 + 8 * math.cos(radians)
            y1 = 12 + 8 * math.sin(radians)
            x2 = 12 + 10 * math.cos(radians)
            y2 = 12 + 10 * math.sin(radians)
            _line(painter, x1, y1, x2, y2)

    # ---------------------------------------------------------
    # NAVIGATION ARROWS
    # ---------------------------------------------------------

    elif name == "chevron-left":
        _polyline(painter, [
            (15, 4), (7, 12), (15, 20)
        ])

    elif name == "chevron-right":
        _polyline(painter, [
            (9, 4), (17, 12), (9, 20)
        ])

    elif name == "arrow-up":
        _line(painter, 12, 20, 12, 4)
        _polyline(painter, [
            (5, 11), (12, 4), (19, 11)
        ])

    elif name == "house":
        _polyline(painter, [
            (3, 11), (12, 3), (21, 11)
        ])
        painter.drawRoundedRect(QRectF(5, 10, 14, 11), 1, 1)
        painter.drawRect(QRectF(10, 14, 4, 7))

    # ---------------------------------------------------------
    # FILE OPERATIONS
    # ---------------------------------------------------------

    elif name in ("file-input", "upload"):
        painter.drawRoundedRect(QRectF(4, 3, 16, 18), 2, 2)
        _line(painter, 8, 7, 15, 7)
        _line(painter, 8, 10, 15, 10)

        _line(painter, 12, 20, 12, 13)
        _polyline(painter, [
            (9, 16), (12, 13), (15, 16)
        ])

    elif name in ("file-output", "download"):
        painter.drawRoundedRect(QRectF(4, 3, 16, 18), 2, 2)
        _line(painter, 8, 7, 15, 7)
        _line(painter, 8, 10, 15, 10)

        _line(painter, 12, 13, 12, 20)
        _polyline(painter, [
            (9, 17), (12, 20), (15, 17)
        ])

    elif name == "file-text":
        _polyline(painter, [
            (5, 2), (15, 2), (20, 7),
            (20, 22), (5, 22), (5, 2)
        ])
        _line(painter, 15, 2, 15, 7)
        _line(painter, 15, 7, 20, 7)
        _line(painter, 8, 12, 17, 12)
        _line(painter, 8, 16, 17, 16)
        _line(painter, 8, 19, 14, 19)

    elif name == "file-spreadsheet":
        _polyline(painter, [
            (5, 2), (15, 2), (20, 7),
            (20, 22), (5, 22), (5, 2)
        ])
        _line(painter, 15, 2, 15, 7)
        _line(painter, 15, 7, 20, 7)

        painter.drawRect(QRectF(8, 11, 9, 7))
        _line(painter, 8, 14.5, 17, 14.5)
        _line(painter, 12.5, 11, 12.5, 18)

    elif name == "file-pdf":
        _polyline(painter, [
            (5, 2), (15, 2), (20, 7),
            (20, 22), (5, 22), (5, 2)
        ])
        _line(painter, 15, 2, 15, 7)
        _line(painter, 15, 7, 20, 7)
        _line(painter, 8, 12, 17, 12)
        _line(painter, 8, 16, 17, 16)
        _line(painter, 8, 19, 14, 19)

    elif name == "folder-open":
        _polyline(painter, [
            (2, 7), (9, 7), (11, 10),
            (22, 10), (19, 20), (3, 20), (2, 7)
        ])
        _line(painter, 2, 10, 22, 10)

    elif name == "save":
        painter.drawRoundedRect(QRectF(3, 3, 18, 18), 2, 2)
        painter.drawRect(QRectF(7, 3, 10, 7))
        painter.drawRect(QRectF(7, 14, 10, 7))
        _line(painter, 9, 5, 9, 8)
        _line(painter, 15, 5, 15, 8)

    else:
        # Never silently produce a blank icon for an unsupported name.
        painter.drawEllipse(QRectF(2, 2, 20, 20))
        painter.drawText(
            QRectF(2, 2, 20, 20),
            Qt.AlignmentFlag.AlignCenter,
            "?"
        )

    painter.restore()


class IconWidget(QWidget):

    def __init__(
        self,
        name,
        color="#65CFFF",
        size=24,
        parent=None
    ):
        super().__init__(parent)

        self.name = name
        self.color = color
        self.setFixedSize(size, size)

    def paintEvent(self, event):
        painter = QPainter(self)

        draw_icon(
            painter,
            self.name,
            self.color,
            QRectF(
                1,
                1,
                self.width() - 2,
                self.height() - 2
            )
        )


def make_icon(name, color="#65CFFF", size=24):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)

    draw_icon(
        painter,
        name,
        color,
        QRectF(1, 1, size - 2, size - 2)
    )

    painter.end()

    return QIcon(pixmap)
