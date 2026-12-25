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


def _draw_fallback_icon(size=256):
    """Fallback-иконка, повторяющая композицию convert_icon.py:
    книга + кинохлопушка + звезда на градиентном скруглённом фоне."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    s = size / 256.0

    def P(x, y):
        return QPointF(x * s, y * s)

    def rect(x1, y1, x2, y2, radius, fill, pen=None):
        painter.setBrush(QBrush(QColor(*fill)))
        if pen is None:
            painter.setPen(Qt.NoPen)
        else:
            painter.setPen(QPen(QColor(*pen), max(1, int(2 * s))))
        painter.drawRoundedRect(
            int(x1 * s), int(y1 * s),
            int((x2 - x1) * s), int((y2 - y1) * s),
            int(radius * s), int(radius * s)
        )

    # Фон: градиентные полосы + маска скругления
    bg_top = (74, 85, 162)
    bg_bot = (46, 54, 110)
    for y in range(size):
        t = y / max(1, size - 1)
        r = int(bg_top[0] * (1 - t) + bg_bot[0] * t)
        g = int(bg_top[1] * (1 - t) + bg_bot[1] * t)
        b = int(bg_top[2] * (1 - t) + bg_bot[2] * t)
        painter.setPen(QPen(QColor(r, g, b)))
        painter.drawLine(0, y, size, y)

    # Скругление: затираем углы прозрачным
    painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    painter.setBrush(QBrush(QColor(0, 0, 0, 255)))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(
        int(8 * s), int(8 * s),
        int(240 * s), int(240 * s),
        int(52 * s), int(52 * s)
    )
    painter.setCompositionMode(QPainter.CompositionMode_SourceOver)

    # Книга (слева)
    rect(44, 58, 176, 214, 10, (20, 24, 48, 90))          # тень
    rect(40, 54, 172, 210, 10, (250, 251, 255), (195, 202, 224))  # обложка
    rect(40, 54, 68, 210, 10, (226, 230, 240))            # корешок
    painter.setBrush(QBrush(QColor(226, 230, 240)))
    painter.setPen(Qt.NoPen)
    painter.drawRect(int(52 * s), int(54 * s), int(16 * s), int(156 * s))
    painter.setPen(QPen(QColor(185, 193, 219), max(1, int(2 * s))))
    painter.drawLine(int(68 * s), int(56 * s), int(68 * s), int(208 * s))

    # Строки текста
    painter.setPen(QPen(QColor(142, 153, 190), max(1, int(4 * s))))
    for i, y in enumerate(range(82, 190, 20)):
        x_end = 152 if i % 2 == 0 else 138
        painter.drawLine(int(84 * s), int(y * s), int(x_end * s), int(y * s))

    # Закладка
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(QColor(239, 83, 80)))
    painter.drawPolygon([
        P(134, 54), P(154, 54), P(154, 106),
        P(144, 94), P(134, 106),
    ])

    # Кинохлопушка (справа, поверх книги)
    cx1, cy1, cx2, cy2 = 150, 96, 228, 206
    rect(cx1 + 4, cy1 + 6, cx2 + 4, cy2 + 6, 8, (20, 24, 48, 80))  # тень
    rect(cx1, cy1 + 26, cx2, cy2, 8, (29, 35, 54), (74, 85, 120))   # корпус
    rect(cx1 - 2, cy1, cx2 + 2, cy1 + 26, 6, (61, 70, 102), (30, 34, 52))  # планка
    # Полосы на планке
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(QColor(232, 236, 248)))
    x = cx1 + 4
    while x < cx2 - 6:
        painter.drawRect(
            int(x * s), int((cy1 + 5) * s),
            int(7 * s), int(16 * s)
        )
        x += 13
    # Play-кнопка
    pcx, pcy, pr = 194, 150, 20
    painter.setBrush(QBrush(QColor(92, 107, 192)))
    painter.drawEllipse(
        int((pcx - pr) * s), int((pcy - pr) * s),
        int(2 * pr * s), int(2 * pr * s)
    )
    painter.setBrush(QBrush(QColor(255, 255, 255)))
    painter.drawPolygon([
        P(pcx - 7, pcy - 10), P(pcx + 11, pcy), P(pcx - 7, pcy + 10),
    ])

    # Звезда (внизу справа)
    star_cx, star_cy, star_r = 214, 214, 20
    pts = []
    for i in range(10):
        angle = math.pi / 5 * i - math.pi / 2
        rr = star_r if i % 2 == 0 else star_r * 0.45
        pts.append(P(star_cx + rr * math.cos(angle),
                     star_cy + rr * math.sin(angle)))
    painter.setBrush(QBrush(QColor(255, 202, 40)))
    painter.setPen(QPen(QColor(230, 170, 20), max(1, int(1 * s))))
    painter.drawPolygon(pts)

    painter.end()
    return pixmap


def create_app_icon():
    if os.path.isfile(ICON_PATH):
        icon = QIcon(ICON_PATH)
        if not icon.isNull():
            return icon

    pixmap = _draw_fallback_icon(256)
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