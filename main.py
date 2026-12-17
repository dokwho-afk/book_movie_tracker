import sys
import os
import math

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QBrush, QPen
from PySide6.QtCore import Qt, QPointF

from theme import apply_light_theme
from gui import BookTrackerApp
from i18n import set_lang

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ICON_PATH = os.path.join(BASE_DIR, "icon.png")


def create_app_icon():
    if os.path.isfile(ICON_PATH):
        icon = QIcon(ICON_PATH)
        if not icon.isNull():
            return icon

    size = 256
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    painter.setBrush(QBrush(QColor("#4A55A2")))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(8, 8, 240, 240, 45, 45)

    painter.setBrush(QBrush(QColor(255, 255, 255, 30)))
    painter.drawRoundedRect(8, 8, 240, 120, 45, 45)

    painter.setBrush(QBrush(QColor("#FDFDFD")))
    painter.setPen(QPen(QColor("#D0D5E0"), 3))
    painter.drawRoundedRect(58, 46, 140, 164, 10, 10)

    painter.setBrush(QBrush(QColor("#E2E6F0")))
    painter.drawRoundedRect(58, 46, 30, 164, 10, 10)
    painter.drawRect(75, 46, 15, 164)

    painter.setPen(QPen(QColor("#B0B8CC"), 2))
    painter.drawLine(88, 46, 88, 210)

    painter.setPen(QPen(QColor("#A0AABF"), 6, Qt.SolidLine, Qt.RoundCap))
    for y in range(75, 185, 22):
        painter.drawLine(106, y, 180, y)

    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(QColor("#EF5350")))
    painter.drawPolygon([
        QPointF(160, 46), QPointF(180, 46), QPointF(180, 105),
        QPointF(170, 92), QPointF(160, 105),
    ])

    painter.setBrush(QBrush(QColor("#FFCA28")))
    star_center = QPointF(192, 192)
    star_points = []
    for i in range(10):
        angle = math.pi / 5 * i - math.pi / 2
        r = 18 if i % 2 == 0 else 8
        star_points.append(QPointF(
            star_center.x() + r * math.cos(angle),
            star_center.y() + r * math.sin(angle)
        ))
    painter.drawPolygon(star_points)
    painter.end()

    try:
        pixmap.save(ICON_PATH, "PNG")
    except OSError:
        pass
    return QIcon(pixmap)


if __name__ == "__main__":
    set_lang("ru")
    app = QApplication(sys.argv)
    apply_light_theme(app)
    app.setWindowIcon(create_app_icon())
    window = BookTrackerApp()
    window.setWindowIcon(app.windowIcon())
    window.show()
    sys.exit(app.exec())