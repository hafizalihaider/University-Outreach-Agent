
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import (
    QPainter,
    QPen,
    QBrush,
    QColor,
    QPixmap,
    QIcon,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget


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

    # Dashboard: four panels
    if name == "dashboard":
        painter.drawRoundedRect(QRectF(3, 3, 8, 8), 1.5, 1.5)
        painter.drawRoundedRect(QRectF(13, 3, 8, 8), 1.5, 1.5)
        painter.drawRoundedRect(QRectF(3, 13, 8, 8), 1.5, 1.5)
        painter.drawRoundedRect(QRectF(13, 13, 8, 8), 1.5, 1.5)

    # University: building and columns
    elif name == "university":
        painter.drawLine(QPointF(3, 8), QPointF(12, 3))
        painter.drawLine(QPointF(12, 3), QPointF(21, 8))
        painter.drawLine(QPointF(3, 8), QPointF(21, 8))
        painter.drawLine(QPointF(4, 20), QPointF(20, 20))
        painter.drawLine(QPointF(3, 22), QPointF(21, 22))

        for x in (6, 10, 14, 18):
            painter.drawLine(QPointF(x, 9), QPointF(x, 19))

    # Email: envelope
    elif name == "mail":
        painter.drawRoundedRect(QRectF(2.5, 5, 19, 14), 2, 2)
        painter.drawLine(QPointF(3.5, 7), QPointF(12, 13.5))
        painter.drawLine(QPointF(20.5, 7), QPointF(12, 13.5))

    # Send: paper plane
    elif name == "send":
        plane = QPolygonF([
            QPointF(2, 11),
            QPointF(21.5, 2.5),
            QPointF(15, 21.5),
            QPointF(11, 13),
        ])
        painter.drawPolygon(plane)
        painter.drawLine(QPointF(11, 13), QPointF(21.5, 2.5))

    # History: clock
    elif name == "history":
        painter.drawEllipse(QRectF(3, 3, 18, 18))
        painter.drawLine(QPointF(12, 6.5), QPointF(12, 12))
        painter.drawLine(QPointF(12, 12), QPointF(16, 14.5))

    # Activity: pulse line
    elif name == "activity":
        painter.drawLine(QPointF(2, 13), QPointF(6, 13))
        painter.drawLine(QPointF(6, 13), QPointF(9, 6))
        painter.drawLine(QPointF(9, 6), QPointF(13, 18))
        painter.drawLine(QPointF(13, 18), QPointF(16, 11))
        painter.drawLine(QPointF(16, 11), QPointF(22, 11))

    # Check: accepted
    elif name == "check":
        painter.drawEllipse(QRectF(2.5, 2.5, 19, 19))
        painter.drawLine(QPointF(7, 12), QPointF(10.5, 15.5))
        painter.drawLine(QPointF(10.5, 15.5), QPointF(17.5, 8))

    # Declined: cross
    elif name == "cross":
        painter.drawEllipse(QRectF(2.5, 2.5, 19, 19))
        painter.drawLine(QPointF(8, 8), QPointF(16, 16))
        painter.drawLine(QPointF(16, 8), QPointF(8, 16))

    # Outreach logo: connected nodes
    elif name == "outreach":
        painter.drawLine(QPointF(6, 7), QPointF(17, 5))
        painter.drawLine(QPointF(6, 7), QPointF(12, 18))
        painter.drawLine(QPointF(17, 5), QPointF(12, 18))
        painter.drawEllipse(QRectF(3.5, 4.5, 5, 5))
        painter.drawEllipse(QRectF(14.5, 2.5, 5, 5))
        painter.drawEllipse(QRectF(9.5, 15.5, 5, 5))

    painter.restore()


class IconWidget(QWidget):
    def __init__(self, name, color="#65CFFF", size=24, parent=None):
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
            QRectF(1, 1, self.width() - 2, self.height() - 2),
        )


def make_icon(name, color="#65CFFF", size=24):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    draw_icon(
        painter,
        name,
        color,
        QRectF(1, 1, size - 2, size - 2),
    )
    painter.end()

    return QIcon(pixmap)
