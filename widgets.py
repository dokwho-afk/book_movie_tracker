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
from models import status_display_key

COVER_W = 120
COVER_H = 165
CARD_MIN_WIDTH = 220
PLOT_PREVIEW_LEN = 180


def normalize_path(path, base_dir):
    """Безопасный абсолютный путь к обложке внутри base_dir/covers."""
    if not path:
        return ""
    
    # Нормализуем разделители
    path = str(path).replace("\\", "/")
    
    # Определяем базовые пути
    base_abs = os.path.abspath(base_dir)
    covers_abs = os.path.abspath(os.path.join(base_abs, "covers"))
    
    # Если путь уже абсолютный, проверяем его напрямую
    if os.path.isabs(path):
        candidate = os.path.abspath(path)
    else:
        # Собираем путь относительно base_dir
        candidate = os.path.abspath(os.path.join(base_abs, path))
    
    # Проверка безопасности: путь должен начинаться с covers_abs
    # Используем startswith для надежности вместо commonpath
    if not candidate.startswith(covers_abs + os.sep) and candidate != covers_abs:
        return ""
        
    # Проверяем существование файла
    if not os.path.isfile(candidate):
        return ""
        
    return candidate


def _load_cover(path, base_dir, logical_w=COVER_W, logical_h=COVER_H, dpr=2):
    """Загружает реальную обложку, масштабирует с учётом dpr."""
    abs_path = normalize_path(path, base_dir)
    if not abs_path:
        return QPixmap()
    raw = QPixmap(abs_path)
    if raw.isNull():
        return QPixmap()
    target_w = logical_w * dpr
    target_h = logical_h * dpr
    scaled = raw.scaled(
        target_w, target_h,
        Qt.KeepAspectRatio, Qt.SmoothTransformation
    )
    scaled.setDevicePixelRatio(dpr)
    return scaled


def make_placeholder_cover(logical_w=COVER_W, logical_h=COVER_H, dpr=2):
    """Векторная заглушка обложки."""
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
    
    # --- Фон: мягкий вертикальный градиент ---
    bg = QLinearGradient(0, 0, 0, H)
    bg.setColorAt(0.0, QColor("#EEF1FB"))
    bg.setColorAt(0.55, QColor("#E3E8F7"))
    bg.setColorAt(1.0, QColor("#D6DDF2"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(bg))
    p.drawRoundedRect(QRectF(0, 0, W, H), 6, 6)
    
    # --- Внешняя тонкая рамка ---
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#C3CAE0"), 1))
    p.drawRoundedRect(QRectF(0.5, 0.5, W - 1, H - 1), 6, 6)
    
    # --- Корешок слева ---
    spine_w = 12.0
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#CFD6EC"))
    p.drawRoundedRect(QRectF(0, 0, spine_w, H), 6, 6)
    p.drawRect(QRectF(spine_w / 2, 0, spine_w / 2, H))
    p.setPen(QPen(QColor("#B9C1DB"), 1))
    p.drawLine(QPointF(spine_w, 1), QPointF(spine_w, H - 1))
    
    # --- Лист книги внутри ---
    pad_l = spine_w + 8
    pad_r = 8
    pad_t = 12
    pad_b = 16
    page_rect = QRectF(pad_l, pad_t, W - pad_l - pad_r, H - pad_t - pad_b)
    p.setPen(QPen(QColor("#C3CAE0"), 1))
    p.setBrush(QColor("#FBFCFE"))
    p.drawRoundedRect(page_rect, 4, 4)
    
    # --- Строки текста ---
    line_x0 = page_rect.left() + 8
    line_x1 = page_rect.right() - 8
    y = page_rect.top() + 14
    
    # Заголовок (2 короткие строки)
    p.setPen(QPen(QColor("#8E99BE"), 3.0, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(line_x0, y), QPointF(line_x1 - 18, y))
    y += 8
    p.drawLine(QPointF(line_x0, y), QPointF(line_x1 - 40, y))
    y += 12
    
    # Основной текст
    p.setPen(QPen(QColor("#B7C0DA"), 2.2, Qt.SolidLine, Qt.RoundCap))
    while y < page_rect.bottom() - 14:
        p.drawLine(QPointF(line_x0, y), QPointF(line_x1, y))
        y += 9
        
    # --- Закладка-лента сверху справа ---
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
    
    # --- Звезда внизу справа ---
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
    
    # --- Подпись «НЕТ ОБЛОЖКИ» внизу ---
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


def cover_pixmap_for_label(book, base_dir, logical_w, logical_h, dpr=2):
    """Возвращает готовый QPixmap (реальная обложка или заглушка)."""
    pix = _load_cover(book.cover_path, base_dir, logical_w, logical_h, dpr)
    if not pix.isNull():
        return pix
    return make_placeholder_cover(logical_w, logical_h, dpr)


class RuTextEdit(QTextEdit):
    """QTextEdit с русским контекстным меню."""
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


class BookCard(QFrame):
    def __init__(self, book, base_dir, on_details=None,
                 on_edit=None, on_delete=None, parent=None):
        super().__init__(parent)
        self.book = book
        self.base_dir = base_dir
        self._on_details = on_details
        self._on_edit = on_edit
        self._on_delete = on_delete
        self.setProperty("card", True)
        self.setFrameShape(QFrame.StyledPanel)
        self.setMinimumWidth(CARD_MIN_WIDTH)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setStyleSheet(
            "BookCard { background: #FFFFFF; border: 1px solid #D0D5E0; "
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
            self.book, self.base_dir, COVER_W, COVER_H, dpr
        )
        cover_lbl.setPixmap(pix)
        layout.addWidget(cover_lbl, alignment=Qt.AlignHCenter)
        
        title_lbl = QLabel(self.book.title)
        title_lbl.setWordWrap(True)
        title_lbl.setStyleSheet(
            "font-weight: bold; font-size: 13px; color: #1A1A1A; "
            "background: transparent; border: none;"
        )
        layout.addWidget(title_lbl)
        
        author_lbl = QLabel(self.book.author)
        author_lbl.setWordWrap(True)
        author_lbl.setStyleSheet(
            "font-size: 12px; color: #555; background: transparent; border: none;"
        )
        layout.addWidget(author_lbl)
        
        meta = []
        if self.book.year:
            meta.append(str(self.book.year))
        if self.book.rating:
            meta.append("★" * self.book.rating + "☆" * (5 - self.book.rating))
        else:
            meta.append(tr("no_rating"))
        meta_lbl = QLabel(" · ".join(meta))
        meta_lbl.setStyleSheet(
            "font-size: 12px; color: #666; background: transparent; border: none;"
        )
        layout.addWidget(meta_lbl)
        
        status_lbl = QLabel(tr(status_display_key(self.book.status)))
        status_lbl.setStyleSheet(
            "font-size: 11px; color: #1A237E; background: #E8EAF6; "
            "padding: 2px 6px; border-radius: 3px; border: none;"
        )
        status_lbl.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        layout.addWidget(status_lbl)
        
        plot = (self.book.plot or "").strip()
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
            self._on_details(self.book)

    def _edit(self):
        if self._on_edit:
            self._on_edit(self.book)

    def _delete(self):
        if self._on_delete:
            self._on_delete(self.book)


def show_book_details_dialog(parent, book, base_dir):
    dlg = QDialog(parent)
    dlg.setWindowTitle(book.title)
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
    pix = cover_pixmap_for_label(book, base_dir, big_w, big_h, dpr)
    cover_lbl.setPixmap(pix)
    top.addWidget(cover_lbl)
    
    info = QVBoxLayout()
    title_lbl = QLabel(f"<b>{book.title}</b>")
    title_lbl.setStyleSheet("font-size: 14px; color: #1A1A1A;")
    info.addWidget(title_lbl)
    info.addWidget(QLabel(book.author))
    
    year_text = str(book.year) if book.year else "—"
    rating_text = (
        "★" * book.rating + "☆" * (5 - book.rating)
        if book.rating else tr("no_rating")
    )
    info.addWidget(QLabel(f"{tr('year')} {year_text}"))
    info.addWidget(QLabel(f"{tr('rating')} {rating_text}"))
    info.addWidget(QLabel(
        f"{tr('status')} {tr(status_display_key(book.status))}"
    ))
    if book.genre:
        info.addWidget(QLabel(f"{tr('genre')} {', '.join(book.genre)}"))
    info.addStretch()
    top.addLayout(info, stretch=1)
    layout.addLayout(top)
    
    layout.addWidget(QLabel(tr("plot_title")))
    plot_edit = RuTextEdit()
    plot_edit.setReadOnly(True)
    plot_edit.setPlainText(book.plot or tr("no_plot"))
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
