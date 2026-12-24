import math
import os
from PySide6.QtWidgets import (
    QFrame, QLabel, QVBoxLayout, QHBoxLayout, QPushButton,
    QSizePolicy, QDialog, QDialogButtonBox, QTextEdit, QMenu
)
from PySide6.QtGui import (
    QPixmap, QPainter, QColor, QAction, QLinearGradient,
    QPen, QBrush, QPolygonF, QFont
)
from PySide6.QtCore import Qt, QPointF, QRectF

from i18n import tr
from models import status_display_key, Book, Movie

COVER_W = 120
COVER_H = 165
CARD_MIN_WIDTH = 220
PLOT_PREVIEW_LEN = 180


def normalize_path(path, base_dir, covers_subdir="covers"):
    if not path:
        return ""
    path = str(path).strip().replace("\\", "/")
    base_abs = os.path.abspath(base_dir)
    covers_abs = os.path.abspath(os.path.join(base_abs, covers_subdir))
    if os.path.isabs(path):
        candidate = os.path.abspath(path)
    else:
        candidate = os.path.abspath(os.path.join(base_abs, path))
    norm_candidate = candidate.replace("\\", "/")
    norm_covers = covers_abs.replace("\\", "/")
    if not (norm_candidate.startswith(norm_covers + "/") or
            norm_candidate == norm_covers):
        return ""
    if not os.path.isfile(candidate):
        return ""
    return candidate


def _load_cover(path, base_dir, covers_subdir="covers",
                logical_w=COVER_W, logical_h=COVER_H, dpr=2):
    abs_path = normalize_path(path, base_dir, covers_subdir)
    if not abs_path:
        return QPixmap()
    raw = QPixmap(abs_path)
    if raw.isNull():
        return QPixmap()
    target_w = logical_w * dpr
    target_h = logical_h * dpr
    scaled = raw.scaled(target_w, target_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    scaled.setDevicePixelRatio(dpr)
    return scaled


def make_book_placeholder(logical_w=COVER_W, logical_h=COVER_H, dpr=2):
    phys_w = logical_w * dpr
    phys_h = logical_h * dpr
    pix = QPixmap(phys_w, phys_h)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    p.scale(dpr, dpr)
    W = float(logical_w)
    H = float(logical_h)

    bg = QLinearGradient(0, 0, 0, H)
    bg.setColorAt(0.0, QColor("#EEF1FB"))
    bg.setColorAt(0.55, QColor("#E3E8F7"))
    bg.setColorAt(1.0, QColor("#D6DDF2"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(bg))
    p.drawRoundedRect(QRectF(0, 0, W, H), 6, 6)

    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#C3CAE0"), 1))
    p.drawRoundedRect(QRectF(0.5, 0.5, W - 1, H - 1), 6, 6)

    spine_w = 12.0
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#CFD6EC"))
    p.drawRoundedRect(QRectF(0, 0, spine_w, H), 6, 6)
    p.drawRect(QRectF(spine_w / 2, 0, spine_w / 2, H))
    p.setPen(QPen(QColor("#B9C1DB"), 1))
    p.drawLine(QPointF(spine_w, 1), QPointF(spine_w, H - 1))

    pad_l = spine_w + 8
    pad_r = 8
    pad_t = 12
    pad_b = 16
    page_rect = QRectF(pad_l, pad_t, W - pad_l - pad_r, H - pad_t - pad_b)
    p.setPen(QPen(QColor("#C3CAE0"), 1))
    p.setBrush(QColor("#FBFCFE"))
    p.drawRoundedRect(page_rect, 4, 4)

    line_x0 = page_rect.left() + 8
    line_x1 = page_rect.right() - 8
    y = page_rect.top() + 14

    p.setPen(QPen(QColor("#8E99BE"), 3.0, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(line_x0, y), QPointF(line_x1 - 18, y))
    y += 8
    p.drawLine(QPointF(line_x0, y), QPointF(line_x1 - 40, y))
    y += 12

    p.setPen(QPen(QColor("#B7C0DA"), 2.2, Qt.SolidLine, Qt.RoundCap))
    while y < page_rect.bottom() - 14:
        p.drawLine(QPointF(line_x0, y), QPointF(line_x1, y))
        y += 9

    ribbon_x = page_rect.right() - 14
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#EF5350"))
    p.drawPolygon(QPolygonF([
        QPointF(ribbon_x, page_rect.top() - 1),
        QPointF(ribbon_x + 10, page_rect.top() - 1),
        QPointF(ribbon_x + 10, page_rect.top() + 24),
        QPointF(ribbon_x + 5, page_rect.top() + 18),
        QPointF(ribbon_x, page_rect.top() + 24),
    ]))

    star_center = QPointF(page_rect.right() - 10, page_rect.bottom() - 8)
    star_points = []
    for i in range(10):
        angle = math.pi / 5 * i - math.pi / 2
        r = 7.5 if i % 2 == 0 else 3.5
        star_points.append(QPointF(
            star_center.x() + r * math.cos(angle),
            star_center.y() + r * math.sin(angle)
        ))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#FFCA28"))
    p.drawPolygon(QPolygonF(star_points))

    if logical_h >= 120:
        p.setPen(QColor("#8E99BE"))
        font = QFont()
        font.setPointSize(6)
        font.setBold(True)
        p.setFont(font)
        text_rect = QRectF(14, H - 14, W - 28, 12)
        p.drawText(text_rect, Qt.AlignHCenter | Qt.AlignVCenter, "НЕТ ОБЛОЖКИ")

    p.end()
    pix.setDevicePixelRatio(dpr)
    return pix


def make_movie_placeholder(logical_w=COVER_W, logical_h=COVER_H, dpr=2):
    phys_w = logical_w * dpr
    phys_h = logical_h * dpr
    pix = QPixmap(phys_w, phys_h)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    p.scale(dpr, dpr)
    W = float(logical_w)
    H = float(logical_h)

    bg = QLinearGradient(0, 0, 0, H)
    bg.setColorAt(0.0, QColor("#1F2433"))
    bg.setColorAt(1.0, QColor("#2E3548"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(bg))
    p.drawRoundedRect(QRectF(0, 0, W, H), 8, 8)

    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#4A5578"), 1.5))
    p.drawRoundedRect(QRectF(1, 1, W - 2, H - 2), 8, 8)

    screen_rect = QRectF(12, 26, W - 24, H * 0.42)
    p.setPen(QPen(QColor("#AAB4D4"), 2))
    p.setBrush(QColor("#121622"))
    p.drawRoundedRect(screen_rect, 5, 5)

    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 28))
    p.drawPolygon(QPolygonF([
        QPointF(screen_rect.left() + 4, screen_rect.top() + 4),
        QPointF(screen_rect.right() - 30, screen_rect.top() + 4),
        QPointF(screen_rect.left() + 4, screen_rect.bottom() - 20),
    ]))

    clap_y = 8.0
    clap_h = 14.0
    clap_rect = QRectF(12, clap_y, W - 24, clap_h)
    p.setPen(QPen(QColor("#10131C"), 1))
    p.setBrush(QColor("#3D4666"))
    p.drawRoundedRect(clap_rect, 3, 3)

    stripe_w = 10.0
    x = clap_rect.left() + 4
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#E8ECF8"))
    while x < clap_rect.right() - 4:
        p.drawRect(QRectF(x, clap_y + 2, 5, clap_h - 4))
        x += stripe_w

    cx = screen_rect.center().x()
    cy = screen_rect.center().y()
    r = min(screen_rect.width(), screen_rect.height()) * 0.22
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#5C6BC0"))
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.setBrush(QColor("#FFFFFF"))
    p.drawPolygon(QPolygonF([
        QPointF(cx - r * 0.35, cy - r * 0.45),
        QPointF(cx + r * 0.55, cy),
        QPointF(cx - r * 0.35, cy + r * 0.45),
    ]))

    p.setBrush(QColor("#FFCA28"))
    star_center = QPointF(screen_rect.right() - 12, screen_rect.bottom() - 10)
    star_points = []
    for i in range(10):
        angle = math.pi / 5 * i - math.pi / 2
        sr = 6.0 if i % 2 == 0 else 2.8
        star_points.append(QPointF(
            star_center.x() + sr * math.cos(angle),
            star_center.y() + sr * math.sin(angle)
        ))
    p.drawPolygon(QPolygonF(star_points))

    if logical_h >= 120:
        p.setPen(QColor("#D7DDF0"))
        font = QFont()
        font.setPointSize(7)
        font.setBold(True)
        p.setFont(font)
        text_rect = QRectF(10, H - 52, W - 20, 18)
        p.drawText(text_rect, Qt.AlignHCenter | Qt.AlignVCenter, "НЕТ ОБЛОЖКИ")

        p.setPen(QColor("#8D97B8"))
        font2 = QFont()
        font2.setPointSize(6)
        p.setFont(font2)
        text_rect2 = QRectF(10, H - 32, W - 20, 14)
        p.drawText(text_rect2, Qt.AlignHCenter | Qt.AlignVCenter, "КИНО")

    p.end()
    pix.setDevicePixelRatio(dpr)
    return pix


def make_placeholder_cover(logical_w=COVER_W, logical_h=COVER_H, dpr=2,
                           is_movie=False):
    if is_movie:
        return make_movie_placeholder(logical_w, logical_h, dpr)
    return make_book_placeholder(logical_w, logical_h, dpr)


def cover_pixmap_for_label(item, base_dir, logical_w, logical_h, dpr=2):
    is_movie = isinstance(item, Movie)
    subdir = "movie_covers" if is_movie else "covers"
    pix = _load_cover(item.cover_path, base_dir, subdir,
                      logical_w, logical_h, dpr)
    if not pix.isNull():
        return pix
    return make_placeholder_cover(logical_w, logical_h, dpr,
                                  is_movie=is_movie)


class RuTextEdit(QTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_menu)

    def _show_menu(self, pos):
        menu = QMenu(self)
        has_sel = self.textCursor().hasSelection()
        has_text = bool(self.toPlainText())
        is_ro = self.isReadOnly()

        act_copy = QAction("Копировать", self)
        act_copy.setShortcut("Ctrl+C")
        act_copy.setEnabled(has_sel)
        act_copy.triggered.connect(self.copy)
        menu.addAction(act_copy)

        act_cut = QAction("Вырезать", self)
        act_cut.setShortcut("Ctrl+X")
        act_cut.setEnabled(has_sel and not is_ro)
        act_cut.triggered.connect(self.cut)
        menu.addAction(act_cut)

        act_paste = QAction("Вставить", self)
        act_paste.setShortcut("Ctrl+V")
        act_paste.setEnabled((not is_ro) and self.canPaste())
        act_paste.triggered.connect(self.paste)
        menu.addAction(act_paste)

        menu.addSeparator()

        act_undo = QAction("Отменить", self)
        act_undo.setShortcut("Ctrl+Z")
        act_undo.setEnabled((not is_ro) and self.document().isUndoAvailable())
        act_undo.triggered.connect(self.undo)
        menu.addAction(act_undo)

        act_redo = QAction("Повторить", self)
        act_redo.setShortcut("Ctrl+Y")
        act_redo.setEnabled((not is_ro) and self.document().isRedoAvailable())
        act_redo.triggered.connect(self.redo)
        menu.addAction(act_redo)

        menu.addSeparator()

        act_all = QAction("Выделить всё", self)
        act_all.setShortcut("Ctrl+A")
        act_all.setEnabled(has_text)
        act_all.triggered.connect(self.selectAll)
        menu.addAction(act_all)

        menu.exec(self.mapToGlobal(pos))


class MediaCard(QFrame):
    def __init__(self, item, base_dir, on_details=None,
                 on_edit=None, on_delete=None, parent=None):
        super().__init__(parent)
        self.item = item
        self.base_dir = base_dir
        self._on_details = on_details
        self._on_edit = on_edit
        self._on_delete = on_delete
        self.setProperty("card", True)
        self.setFrameShape(QFrame.StyledPanel)
        self.setMinimumWidth(CARD_MIN_WIDTH)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setStyleSheet(
            "MediaCard { background: #FFFFFF; border: 1px solid #D0D5E0; "
            "border-radius: 6px; }"
        )
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        cover_lbl = QLabel()
        cover_lbl.setAlignment(Qt.AlignCenter)
        cover_lbl.setStyleSheet("background: transparent; border: none;")
        cover_lbl.setFixedSize(COVER_W, COVER_H)
        dpr = 2
        pix = cover_pixmap_for_label(
            self.item, self.base_dir, COVER_W, COVER_H, dpr
        )
        cover_lbl.setPixmap(pix)
        layout.addWidget(cover_lbl, alignment=Qt.AlignHCenter)

        title_lbl = QLabel(self.item.title)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet(
            "font-weight: bold; font-size: 13px; color: #1A1A1A; "
            "background: transparent; border: none;"
        )
        layout.addWidget(title_lbl)

        person_lbl = QLabel(self.item.person)
        person_lbl.setWordWrap(True)
        person_lbl.setStyleSheet(
            "font-size: 12px; color: #555; background: transparent; border: none;"
        )
        layout.addWidget(person_lbl)

        meta = []
        if self.item.year:
            meta.append(str(self.item.year))
        if self.item.rating:
            if isinstance(self.item, Book):
                meta.append("★" * self.item.rating + "☆" * (5 - self.item.rating))
            else:
                meta.append(f"★ {self.item.rating}/10")
        else:
            meta.append(tr("no_rating"))
        if isinstance(self.item, Movie) and self.item.duration:
            meta.append(f"{self.item.duration} мин")
        meta_lbl = QLabel(" · ".join(meta))
        meta_lbl.setStyleSheet(
            "font-size: 12px; color: #666; background: transparent; border: none;"
        )
        layout.addWidget(meta_lbl)

        status_lbl = QLabel(tr(status_display_key(self.item.status,
                                                  type(self.item))))
        status_lbl.setStyleSheet(
            "font-size: 11px; color: #1A237E; background: #E8EAF6; "
            "padding: 2px 6px; border-radius: 3px; border: none;"
        )
        status_lbl.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        layout.addWidget(status_lbl)

        plot = (self.item.plot or "").strip()
        if plot:
            if len(plot) > PLOT_PREVIEW_LEN:
                plot = plot[:PLOT_PREVIEW_LEN].rstrip() + "…"
            plot_lbl = QLabel(plot)
            plot_lbl.setWordWrap(True)
            plot_lbl.setStyleSheet(
                "font-size: 11px; color: #666; background: transparent; border: none;"
            )
            layout.addWidget(plot_lbl)
        else:
            plot_lbl = QLabel(tr("no_plot"))
            plot_lbl.setStyleSheet(
                "font-size: 11px; color: #999; font-style: italic; "
                "background: transparent; border: none;"
            )
            layout.addWidget(plot_lbl)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(4)
        btn_details = QPushButton(tr("plot_title").rstrip(":"))
        btn_details.setFixedHeight(24)
        btn_details.clicked.connect(self._details)
        btn_edit = QPushButton(tr("edit"))
        btn_edit.setFixedHeight(24)
        btn_edit.clicked.connect(self._edit)
        btn_delete = QPushButton(tr("delete"))
        btn_delete.setFixedHeight(24)
        btn_delete.clicked.connect(self._delete)
        btn_row.addWidget(btn_details)
        btn_row.addWidget(btn_edit)
        btn_row.addWidget(btn_delete)
        layout.addLayout(btn_row)

    def _details(self):
        if self._on_details:
            self._on_details(self.item)

    def _edit(self):
        if self._on_edit:
            self._on_edit(self.item)

    def _delete(self):
        if self._on_delete:
            self._on_delete(self.item)


class BookCard(MediaCard):
    pass


class MovieCard(MediaCard):
    pass


def show_item_details_dialog(parent, item, base_dir):
    dlg = QDialog(parent)
    dlg.setWindowTitle(item.title)
    dlg.resize(600, 560)
    layout = QVBoxLayout(dlg)

    top = QHBoxLayout()
    cover_lbl = QLabel()
    cover_lbl.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
    cover_lbl.setStyleSheet("background: transparent; border: none;")
    big_w = COVER_W * 2
    big_h = COVER_H * 2
    cover_lbl.setFixedSize(big_w, big_h)
    dpr = 2
    pix = cover_pixmap_for_label(item, base_dir, big_w, big_h, dpr)
    cover_lbl.setPixmap(pix)
    top.addWidget(cover_lbl)

    info = QVBoxLayout()
    title_lbl = QLabel(f"<b>{item.title}</b>")
    title_lbl.setStyleSheet("font-size: 14px; color: #1A1A1A;")
    info.addWidget(title_lbl)
    person_key = ("author_lbl" if isinstance(item, Book) else "director_lbl")
    info.addWidget(QLabel(f"{tr(person_key)} {item.person}"))

    year_text = str(item.year) if item.year else "—"
    if item.rating:
        if isinstance(item, Book):
            rating_text = "★" * item.rating + "☆" * (5 - item.rating)
        else:
            rating_text = f"{item.rating}/10"
    else:
        rating_text = tr("no_rating")
    info.addWidget(QLabel(f"{tr('year')} {year_text}"))
    info.addWidget(QLabel(f"{tr('rating')} {rating_text}"))
    info.addWidget(QLabel(
        f"{tr('status')} {tr(status_display_key(item.status, type(item)))}"
    ))
    if isinstance(item, Movie) and item.duration:
        info.addWidget(QLabel(f"{tr('duration_lbl')} {item.duration}"))
    if item.genre:
        info.addWidget(QLabel(f"{tr('genre')} {', '.join(item.genre)}"))
    info.addStretch()
    top.addLayout(info, stretch=1)
    layout.addLayout(top)

    layout.addWidget(QLabel(tr("plot_title")))
    plot_edit = RuTextEdit()
    plot_edit.setReadOnly(True)
    plot_edit.setPlainText(item.plot or tr("no_plot"))
    layout.addWidget(plot_edit, stretch=1)

    buttons = QDialogButtonBox()
    btn_close = buttons.addButton("Закрыть", QDialogButtonBox.RejectRole)
    btn_close.clicked.connect(dlg.reject)
    buttons.rejected.connect(dlg.reject)
    layout.addWidget(buttons)

    dlg.setTabOrder(plot_edit, btn_close)
    plot_edit.setFocusPolicy(Qt.ClickFocus)
    cursor = plot_edit.textCursor()
    cursor.movePosition(cursor.MoveOperation.Start)
    plot_edit.setTextCursor(cursor)
    plot_edit.verticalScrollBar().setValue(0)
    dlg.exec()


def show_book_details_dialog(parent, book, base_dir):
    show_item_details_dialog(parent, book, base_dir)