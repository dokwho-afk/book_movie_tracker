import io
import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QDialog, QDialogButtonBox, QMenu, QSizePolicy, QFrame
)
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QPixmap, QPainter, QColor, QBrush, QPen, QFont

from i18n import tr

COVER_W = 120
COVER_H = 160
CARD_MIN_WIDTH = 200


def install_context_menu(widget):
    widget.setContextMenuPolicy(Qt.CustomContextMenu)

    def _show(pos):
        menu = QMenu(widget)
        is_editable = not widget.isReadOnly()

        undo = menu.addAction(tr("ctx_undo"), widget.undo)
        redo = menu.addAction(tr("ctx_redo"), widget.redo)
        menu.addSeparator()
        cut = menu.addAction(tr("ctx_cut"), widget.cut)
        copy = menu.addAction(tr("ctx_copy"), widget.copy)
        paste = menu.addAction(tr("ctx_paste"), widget.paste)
        delete = menu.addAction(tr("ctx_delete"))
        menu.addSeparator()
        menu.addAction(tr("ctx_select_all"), widget.selectAll)

        undo.setEnabled(is_editable and widget.document().isUndoAvailable())
        redo.setEnabled(is_editable and widget.document().isRedoAvailable())
        cut.setEnabled(is_editable and widget.hasSelectedText())
        copy.setEnabled(widget.hasSelectedText())
        paste.setEnabled(is_editable)
        delete.setEnabled(is_editable and widget.hasSelectedText())

        def _delete_selected():
            if widget.hasSelectedText():
                widget.textCursor().removeSelectedText()

        delete.triggered.connect(_delete_selected)
        menu.exec(widget.mapToGlobal(pos))

    widget.customContextMenuRequested.connect(_show)


class RuTextEdit(QTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        install_context_menu(self)


def _load_pixmap_qt(path):
    pix = QPixmap(path)
    if not pix.isNull():
        return pix
    return None


def _load_pixmap_pillow(path):
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(path) as img:
            img = img.convert("RGBA")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            data = buf.getvalue()
        pix = QPixmap()
        if pix.loadFromData(data, "PNG"):
            return pix
    except Exception:
        return None
    return None


def _load_cover_pixmap(base_dir, cover_path, box_w=COVER_W, box_h=COVER_H):
    if not cover_path:
        return None
    p = str(cover_path).replace("\\", "/").strip()
    if not os.path.isabs(p):
        p = os.path.join(base_dir, p)
    if not os.path.isfile(p):
        p = os.path.join(base_dir, os.path.basename(cover_path))
    if not os.path.isfile(p):
        return None

    pix = _load_pixmap_qt(p)
    if pix is None and p.lower().endswith(".webp"):
        pix = _load_pixmap_pillow(p)
    if pix is None:
        return None
    return pix.scaled(box_w, box_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)


def _make_placeholder_pixmap(box_w, box_h, is_book=True):
    """Симпатичная заглушка обложки: скруглённый фон, иконка и подпись."""
    pix = QPixmap(box_w, box_h)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)

    # Фон-плашка
    painter.setBrush(QBrush(QColor("#EEF1F8")))
    painter.setPen(QPen(QColor("#D5DBEA"), 1))
    painter.drawRoundedRect(1, 1, box_w - 2, box_h - 2, 10, 10)

    cx = box_w // 2
    icon_cy = int(box_h * 0.40)

    if is_book:
        # Книга: обложка + корешок + строки + закладка
        bw, bh = 46, 58
        x0 = cx - bw // 2
        y0 = icon_cy - bh // 2

        painter.setBrush(QBrush(QColor("#C5CEE8")))
        painter.setPen(QPen(QColor("#8E9AC2"), 1))
        painter.drawRoundedRect(x0, y0, bw, bh, 4, 4)

        # корешок
        painter.setBrush(QBrush(QColor("#AEB9DB")))
        painter.drawRoundedRect(x0, y0, 10, bh, 4, 4)
        painter.drawRect(x0 + 6, y0, 4, bh)

        # строки
        painter.setPen(QPen(QColor("#8E9AC2"), 2))
        for i in range(3):
            yy = y0 + 16 + i * 10
            painter.drawLine(x0 + 16, yy, x0 + bw - 8, yy)

        # закладка
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor("#EF9A9A")))
        bx = x0 + bw - 16
        painter.drawPolygon([
            QPointF(bx, y0),
            QPointF(bx + 10, y0),
            QPointF(bx + 10, y0 + 20),
            QPointF(bx + 5, y0 + 14),
            QPointF(bx, y0 + 20),
        ])
    else:
        # Кинохлопушка
        cw, ch = 54, 44
        x0 = cx - cw // 2
        y0 = icon_cy - ch // 2

        painter.setBrush(QBrush(QColor("#3D4666")))
        painter.setPen(QPen(QColor("#2A3148"), 1))
        painter.drawRoundedRect(x0, y0 + 10, cw, ch - 10, 4, 4)

        painter.setBrush(QBrush(QColor("#5B668C")))
        painter.drawRoundedRect(x0 - 2, y0, cw + 4, 12, 3, 3)

        # полосы
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor("#E8ECF8")))
        xx = x0 + 4
        while xx < x0 + cw - 6:
            painter.drawRect(xx, y0 + 3, 5, 7)
            xx += 10

        # play
        painter.setBrush(QBrush(QColor("#5C6BC0")))
        painter.drawEllipse(cx - 11, icon_cy - 4, 22, 22)
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        painter.drawPolygon([
            QPointF(cx - 4, icon_cy + 2),
            QPointF(cx + 7, icon_cy + 7),
            QPointF(cx - 4, icon_cy + 12),
        ])

    # Подпись
    painter.setPen(QPen(QColor("#7A84A3")))
    font = QFont()
    font.setPointSize(8)
    painter.setFont(font)
    text = tr("no_cover")
    painter.drawText(
        0, int(box_h * 0.66), box_w, int(box_h * 0.24),
        Qt.AlignHCenter | Qt.AlignTop, text
    )
    painter.end()
    return pix


def _make_cover_label(base_dir, cover_path, is_book=True,
                      box_w=COVER_W, box_h=COVER_H):
    lbl = QLabel()
    lbl.setFixedSize(box_w, box_h)
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setStyleSheet("background: transparent; border: none;")
    pix = _load_cover_pixmap(base_dir, cover_path, box_w, box_h)
    if pix is not None:
        lbl.setPixmap(pix)
    else:
        lbl.setPixmap(_make_placeholder_pixmap(box_w, box_h, is_book=is_book))
    return lbl


class _BaseCard(QFrame):
    IS_BOOK = True

    def __init__(self, item, base_dir, on_details, on_edit, on_delete):
        super().__init__()
        self.item = item
        self.base_dir = base_dir
        self.on_details = on_details
        self.on_edit = on_edit
        self.on_delete = on_delete
        self.setMinimumWidth(CARD_MIN_WIDTH)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setProperty("card", True)
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(10)

        cover_lbl = _make_cover_label(
            self.base_dir, self.item.cover_path, is_book=self.IS_BOOK
        )
        top.addWidget(cover_lbl, 0, Qt.AlignTop)

        info = QVBoxLayout()
        info.setSpacing(3)

        title_lbl = QLabel(self.item.title)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet("font-weight: bold; font-size: 13px;")
        info.addWidget(title_lbl)

        person_lbl = QLabel(self.item.person)
        person_lbl.setWordWrap(True)
        person_lbl.setStyleSheet("font-size: 12px; color: #555;")
        info.addWidget(person_lbl)

        meta = []
        if self.item.year:
            meta.append(str(self.item.year))
        if self.item.genre:
            meta.append(", ".join(self.item.genre))
        if getattr(self.item, "duration", 0):
            meta.append(f"{self.item.duration} {tr('duration_short')}")
        if meta:
            meta_lbl = QLabel(" · ".join(meta))
            meta_lbl.setWordWrap(True)
            meta_lbl.setStyleSheet("font-size: 11px; color: #777;")
            info.addWidget(meta_lbl)

        rating_lbl = QLabel(self._rating_text())
        rating_lbl.setStyleSheet("font-size: 12px; color: #E65100;")
        info.addWidget(rating_lbl)

        info.addStretch()
        top.addLayout(info, 1)
        root.addLayout(top)

        btns = QHBoxLayout()
        btns.setSpacing(4)
        btn_details = QPushButton(tr("details_title"))
        btn_details.clicked.connect(lambda: self.on_details(self.item))
        btn_edit = QPushButton(tr("edit"))
        btn_edit.clicked.connect(lambda: self.on_edit(self.item))
        btn_del = QPushButton(tr("delete"))
        btn_del.clicked.connect(lambda: self.on_delete(self.item))
        btns.addWidget(btn_details)
        btns.addWidget(btn_edit)
        btns.addWidget(btn_del)
        root.addLayout(btns)

    def _rating_text(self):
        r = self.item.rating
        if not r:
            return tr("no_rating")
        return f"★ {r}"


class BookCard(_BaseCard):
    IS_BOOK = True

    def _rating_text(self):
        r = self.item.rating
        if not r:
            return tr("no_rating")
        return "★" * r + "☆" * (5 - r)


class MovieCard(_BaseCard):
    IS_BOOK = False

    def _rating_text(self):
        r = self.item.rating
        if not r:
            return tr("no_rating")
        return f"★ {r}/10"


def show_item_details_dialog(parent, item, base_dir):
    dlg = QDialog(parent)
    dlg.setWindowTitle(tr("details_title"))
    dlg.resize(520, 520)

    layout = QVBoxLayout(dlg)
    layout.setSpacing(8)

    top = QHBoxLayout()
    is_book = getattr(item, "KIND", "book") == "book"
    cover_lbl = _make_cover_label(
        base_dir, item.cover_path, is_book=is_book,
        box_w=COVER_W, box_h=COVER_H
    )
    top.addWidget(cover_lbl, 0, Qt.AlignTop)

    info = QVBoxLayout()
    title_lbl = QLabel(item.title)
    title_lbl.setWordWrap(True)
    title_lbl.setStyleSheet("font-weight: bold; font-size: 15px;")
    info.addWidget(title_lbl)

    person_lbl = QLabel(item.person)
    person_lbl.setWordWrap(True)
    info.addWidget(person_lbl)

    if item.year:
        info.addWidget(QLabel(f"{tr('year_short')}: {item.year}"))
    if item.genre:
        info.addWidget(QLabel(", ".join(item.genre)))
    if item.rating:
        info.addWidget(QLabel(f"{tr('rating_short')}: {item.rating}"))
    if getattr(item, "duration", 0):
        info.addWidget(QLabel(f"{item.duration} {tr('duration_short')}"))
    if item.status:
        info.addWidget(QLabel(f"{tr('status')} {item.status}"))
    info.addStretch()
    top.addLayout(info, 1)
    layout.addLayout(top)

    plot_title = QLabel(tr("plot_title"))
    plot_title.setStyleSheet("font-weight: bold;")
    layout.addWidget(plot_title)

    plot_text = QTextEdit()
    plot_text.setReadOnly(True)
    plot_text.setPlainText(item.plot or tr("no_plot"))
    layout.addWidget(plot_text, 1)

    buttons = QDialogButtonBox(QDialogButtonBox.Close)
    buttons.button(QDialogButtonBox.Close).setText(tr("close"))
    buttons.rejected.connect(dlg.reject)
    layout.addWidget(buttons)

    dlg.exec()