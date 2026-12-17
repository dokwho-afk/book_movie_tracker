import os
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QLabel, QLineEdit, QTextEdit, QComboBox, QPushButton,
    QScrollArea, QGridLayout, QFileDialog, QCompleter,
    QSizePolicy, QApplication, QMenu
)
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction  # ← QAction в QtGui для Qt6
from tracker import Tracker, MAX_COVER_BYTES, SUPPORTED_COVER_EXTS
from widgets import (
    BookCard, show_book_details_dialog, RuTextEdit, COVER_W, CARD_MIN_WIDTH
)
from stats import StatsPage
from i18n import tr, set_lang, get_lang
from models import (
    VALID_STATUSES, DEFAULT_STATUS, status_display_key,
    MAX_TITLE_LEN, MAX_AUTHOR_LEN
)
from theme import question_yes_no, informational_ok, critical_ok, warning_ok

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COVERS_DIR = os.path.join(BASE_DIR, "covers")
SUPPORTED_EXTS = SUPPORTED_COVER_EXTS
COLUMNS = 4
PAGE_SIZE = COLUMNS * 6


def _mini_label(text):
    lbl = QLabel(text)
    lbl.setStyleSheet("font-size: 11px; color: #555; background: transparent;")
    return lbl


class BookTrackerApp(QMainWindow):
    books_changed = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("app_title"))
        self.resize(1400, 900)
        self.setMinimumSize(1000, 650)

        self.tracker = Tracker()
        os.makedirs(COVERS_DIR, exist_ok=True)
        self.tracker.cleanup_orphan_covers()

        self.editing_book = None
        self.cover_changed = False
        self._last_books_signature = None
        self.current_page = 0
        self.page_size = PAGE_SIZE
        self._filtered_books = []

        self._search_timer = QTimer()
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(250)
        self._search_timer.timeout.connect(self._on_search_timeout)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        self.main_page = QWidget()
        self.form_page = QWidget()
        self.stats_page = StatsPage()

        self.tabs.addTab(self.main_page, tr("tab_main"))
        self.tabs.addTab(self.form_page, tr("tab_form"))
        self.tabs.addTab(self.stats_page, tr("tab_stats"))

        # ===== Меню переключения языка =====
        self._build_menu()

        self._build_form_page()
        self._build_main_page()

        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.books_changed.connect(self._on_books_changed)
        self.refresh_main_page()

    # ============================================================
    # МЕНЮ ЯЗЫКА
    # ============================================================
    def _build_menu(self):
        """Создает меню переключения языка в верхней части окна."""
        lang_menu = self.menuBar().addMenu(tr("lang"))

        self.ru_action = QAction("Русский", self)
        self.ru_action.setCheckable(True)
        self.ru_action.setChecked(get_lang() == "ru")
        self.ru_action.triggered.connect(lambda: self._set_language("ru"))
        lang_menu.addAction(self.ru_action)

        self.en_action = QAction("English", self)
        self.en_action.setCheckable(True)
        self.en_action.setChecked(get_lang() == "en")
        self.en_action.triggered.connect(lambda: self._set_language("en"))
        lang_menu.addAction(self.en_action)

    def _set_language(self, lang_code):
        """Обновляет язык приложения и перерисовывает интерфейс."""
        set_lang(lang_code)

        # Обновляем чекбоксы в меню
        self.ru_action.setChecked(lang_code == "ru")
        self.en_action.setChecked(lang_code == "en")

        # Заголовок окна и вкладки
        self.setWindowTitle(tr("app_title"))
        self.tabs.setTabText(0, tr("tab_main"))
        self.tabs.setTabText(1, tr("tab_edit") if self.editing_book else tr("tab_form"))
        self.tabs.setTabText(2, tr("tab_stats"))

        # Кнопки формы
        self.btn_save.setText(tr("save_changes") if self.editing_book else tr("save_book"))
        self.btn_cancel.setText(tr("cancel"))

        # Метки формы — ищем по позициям в сетке
        labels_keys = [
            "title_lbl", "author_lbl", "year_lbl",
            "genre_lbl", "rating_lbl", "status_lbl", "plot_lbl"
        ]
        for row, key in enumerate(labels_keys):
            item = self.form_layout.itemAtPosition(row, 0)
            if item and item.widget():
                is_required = key in ("title_lbl", "author_lbl", "genre_lbl")
                text = tr(key)
                if is_required:
                    text += " <span style='color:red;'>*</span>"
                item.widget().setText(text)
                item.widget().setTextFormat(Qt.RichText)

        # Метка обложки
        cover_item = self.form_layout.itemAtPosition(7, 0)
        if cover_item and cover_item.widget():
            cover_item.widget().setText(tr("cover_lbl"))

        # Кнопка выбора файла
        # (она в QHBoxLayout, ищем по тексту)
        # Проще — сохранить ссылку при создании
        if hasattr(self, "btn_cover"):
            self.btn_cover.setText(tr("choose_file"))

        # Статусы в выпадающем списке формы
        current_status_data = self.inputs["status"].currentData()
        self.inputs["status"].blockSignals(True)
        self.inputs["status"].clear()
        for st in VALID_STATUSES:
            self.inputs["status"].addItem(tr(status_display_key(st)), st)
        idx = self.inputs["status"].findData(current_status_data)
        self.inputs["status"].setCurrentIndex(max(idx, 0))
        self.inputs["status"].blockSignals(False)

        # Главная страница: placeholder поиска
        self.search_input.setPlaceholderText(tr("search_ph"))

        # Фильтр жанров
        self.filter_genre.blockSignals(True)
        current_genre = self.filter_genre.currentText()
        self.filter_genre.clear()
        self.filter_genre.addItem("")
        genres = sorted({g for b in self.tracker.get_all_books() for g in b.genre})
        self.filter_genre.addItems(genres)
        idx = self.filter_genre.findText(current_genre)
        self.filter_genre.setCurrentIndex(max(idx, 0))
        self.filter_genre.blockSignals(False)

        # Фильтр статусов
        current_status_filter = self.filter_status.currentData()
        self.filter_status.blockSignals(True)
        self.filter_status.clear()
        self.filter_status.addItem(tr("all"), "")
        for st in VALID_STATUSES:
            self.filter_status.addItem(tr(status_display_key(st)), st)
        idx = self.filter_status.findData(current_status_filter)
        self.filter_status.setCurrentIndex(max(idx, 0))
        self.filter_status.blockSignals(False)

        # Сортировка — пересоздаём тексты
        sort_texts = [
            tr("sort_order_new"), tr("sort_order_old"), tr("sort_none"),
            tr("sort_title_up"), tr("sort_title_down"),
            tr("sort_author_up"), tr("sort_author_down"),
            tr("sort_year_up"), tr("sort_year_down"),
            tr("sort_rating_up"), tr("sort_rating_down"),
        ]
        current_sort_idx = self.sort_box.currentIndex()
        self.sort_box.blockSignals(True)
        self.sort_box.clear()
        self.sort_box.addItems(sort_texts)
        self.sort_box.setCurrentIndex(min(current_sort_idx, len(sort_texts) - 1))
        self.sort_box.blockSignals(False)

        # Кнопки панели
        self.btn_export.setText(tr("export"))
        self.btn_import.setText(tr("import"))
        self.btn_reset.setText(tr("reset"))

        # Пагинация
        self.btn_prev.setText(tr("prev_page"))
        self.btn_next.setText(tr("next_page"))
        self._update_pager()

        # Перерисовываем карточки книг
        self._render_page()

        # Статистика, если активна вкладка
        if self.tabs.currentWidget() == self.stats_page:
            self._refresh_stats()

    # ============================================================
    # Остальные методы (без изменений)
    # ============================================================
    def _on_tab_changed(self, index):
        focused = QApplication.focusWidget()
        if focused is not None:
            focused.clearFocus()
        if self.tabs.widget(index) == self.stats_page:
            self._refresh_stats()

    def _on_books_changed(self):
        self.current_page = 0
        self.refresh_main_page()
        if self.tabs.currentWidget() == self.stats_page:
            self._refresh_stats()

    # ============================================================
    # Форма
    # ============================================================
    def _build_form_page(self):
        layout = QVBoxLayout(self.form_page)
        self.form_layout = QGridLayout()
        self.form_layout.setColumnStretch(1, 1)
        self.inputs = {}
        labels = [
            ("title_lbl", "title", True),
            ("author_lbl", "author", True),
            ("year_lbl", "year", False),
            ("genre_lbl", "genre", True),
            ("rating_lbl", "rating", False),
            ("status_lbl", "status", False),
            ("plot_lbl", "plot", False),
        ]
        for i, (label_key, key, is_required) in enumerate(labels):
            lbl = QLabel(tr(label_key))
            if is_required:
                lbl.setText(f"{tr(label_key)} <span style='color:red;'>*</span>")
                lbl.setTextFormat(Qt.RichText)
            self.form_layout.addWidget(lbl, i, 0, Qt.AlignTop)
            if key == "plot":
                inp = RuTextEdit()
                inp.setFixedHeight(100)
            elif key == "status":
                inp = QComboBox()
                for st in VALID_STATUSES:
                    inp.addItem(tr(status_display_key(st)), st)
            else:
                inp = QLineEdit()
                if key == "genre":
                    completer = QCompleter(self._all_genres())
                    completer.setCaseSensitivity(Qt.CaseInsensitive)
                    completer.setFilterMode(Qt.MatchContains)
                    inp.setCompleter(completer)
            self.inputs[key] = inp
            self.form_layout.addWidget(inp, i, 1)

        cover_layout = QHBoxLayout()
        self.cover_path_input = QLineEdit()
        self.cover_path_input.setReadOnly(True)
        self.btn_cover = QPushButton(tr("choose_file"))  # ← сохраняем ссылку
        self.btn_cover.clicked.connect(self.select_cover)
        cover_layout.addWidget(self.cover_path_input)
        cover_layout.addWidget(self.btn_cover)
        self.form_layout.addWidget(QLabel(tr("cover_lbl")), 7, 0)
        self.form_layout.addLayout(cover_layout, 7, 1)

        layout.addLayout(self.form_layout)
        btn_layout = QHBoxLayout()
        self.btn_save = QPushButton(tr("save_book"))
        self.btn_save.clicked.connect(self.save_book)
        self.btn_cancel = QPushButton(tr("cancel"))
        self.btn_cancel.clicked.connect(self.cancel_edit)
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_save)
        btn_layout.addWidget(self.btn_cancel)
        btn_layout.addStretch()
        layout.addSpacing(20)
        layout.addLayout(btn_layout)
        layout.addStretch()

    def _all_genres(self):
        genres = set()
        for b in self.tracker.get_all_books():
            for g in b.genre:
                genres.add(g)
        return sorted(genres)

    def select_cover(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, tr("choose_file"), "",
            "Images (*.jpg *.jpeg *.png)"
        )
        if not file_path:
            return
        ext = os.path.splitext(file_path)[1].lower()
        if ext not in SUPPORTED_EXTS:
            critical_ok(self, tr("error"), tr("cover_unsupported"))
            return
        try:
            size = os.path.getsize(file_path)
        except OSError:
            size = 0
        if size > MAX_COVER_BYTES:
            critical_ok(self, tr("error"), tr("cover_too_big"))
            return
        self.cover_path_input.setText(file_path)
        self.cover_changed = True

    def _read_form(self):
        title = self.inputs["title"].text().strip()
        author = self.inputs["author"].text().strip()
        if not title or not author:
            critical_ok(self, tr("error"), tr("required"))
            return None
        if len(title) > MAX_TITLE_LEN or len(author) > MAX_AUTHOR_LEN:
            critical_ok(self, tr("error"), tr("too_long", MAX_TITLE_LEN))
            return None
        raw_genre = self.inputs["genre"].text()
        genre = []
        seen = set()
        for g in raw_genre.replace("\n", ",").split(","):
            g = g.strip()
            if g and g.lower() not in seen:
                seen.add(g.lower())
                genre.append(g)
        if not genre:
            critical_ok(self, tr("error"), tr("genre_required"))
            return None
        year_str = self.inputs["year"].text().strip()
        if year_str:
            try:
                year = int(year_str)
                if not (1 <= year <= 2100):
                    raise ValueError
            except ValueError:
                critical_ok(self, tr("error"), tr("year_invalid"))
                return None
        else:
            year = 0
        rating_str = self.inputs["rating"].text().strip()
        if rating_str:
            try:
                rating = int(rating_str)
                if not (1 <= rating <= 5):
                    raise ValueError
            except ValueError:
                critical_ok(self, tr("error"), tr("rating_invalid"))
                return None
        else:
            rating = None
        plot = self.inputs["plot"].toPlainText().strip().replace("\n", " ")
        status = self.inputs["status"].currentData()
        return {
            "title": title, "author": author, "year": year,
            "genre": genre, "rating": rating, "plot": plot,
            "status": status,
        }

    def _set_busy(self, busy):
        self.btn_save.setEnabled(not busy)
        self.btn_cancel.setEnabled(not busy)
        if busy:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
        else:
            QApplication.restoreOverrideCursor()

    def save_book(self):
        data = self._read_form()
        if data is None:
            return
        source_cover = self.cover_path_input.text().strip()
        self._set_busy(True)
        try:
            if self.editing_book:
                book = self.editing_book
                old_cover = book.cover_path
                new_cover = old_cover
                if self.cover_changed and source_cover and os.path.isfile(source_cover):
                    new_cover = self.tracker.copy_cover_into_covers(
                        source_cover, data["title"]
                    )
                    if not new_cover:
                        critical_ok(self, tr("error"), tr("cover_copy_failed"))
                        return
                delete_old = True
                if old_cover and new_cover != old_cover:
                    delete_old = question_yes_no(
                        self, tr("cover_replace_title"),
                        tr("cover_replace_confirm"), default_yes=True
                    )
                ok = self.tracker.update_book(
                    book, data["title"], data["author"], data["year"],
                    data["genre"], data["rating"], data["plot"],
                    new_cover, data["status"], delete_old_cover=delete_old
                )
                if not ok:
                    critical_ok(self, tr("error"), tr("update_failed"))
                    return
                informational_ok(self, tr("success"), tr("book_updated"))
            else:
                final_cover = ""
                if source_cover and os.path.isfile(source_cover):
                    final_cover = self.tracker.copy_cover_into_covers(
                        source_cover, data["title"]
                    )
                    if not final_cover:
                        warning_ok(self, tr("cover_lbl"),
                                   tr("cover_saved_without"))
                new_book = self.tracker.add_book(
                    data["title"], data["author"], data["year"],
                    data["genre"], data["rating"], data["plot"],
                    final_cover, data["status"]
                )
                if new_book is None:
                    critical_ok(self, tr("error"), tr("save_failed"))
                    return
                informational_ok(self, tr("success"), tr("book_added"))
            self._reset_form()
            self.books_changed.emit()
            self.tabs.setCurrentIndex(0)
        finally:
            self._set_busy(False)

    def _reset_form(self):
        for key, inp in self.inputs.items():
            if key == "status":
                inp.setCurrentIndex(0)
            else:
                inp.clear()
        self.cover_path_input.clear()
        self.editing_book = None
        self.cover_changed = False
        self.btn_save.setText(tr("save_book"))
        self.tabs.setTabText(1, tr("tab_form"))
        focused = QApplication.focusWidget()
        if focused is not None:
            focused.clearFocus()

    def cancel_edit(self):
        self._reset_form()
        self.tabs.setCurrentIndex(0)

    def start_edit(self, book):
        self.editing_book = book
        self.inputs["title"].setText(book.title)
        self.inputs["author"].setText(book.author)
        self.inputs["year"].setText(str(book.year) if book.year > 0 else "")
        genres = [g for g in (book.genre or []) if g and g != "Не указан"]
        self.inputs["genre"].setText(", ".join(genres))
        self.inputs["rating"].setText(str(book.rating) if book.rating else "")
        self.inputs["plot"].setPlainText(book.plot)
        idx = self.inputs["status"].findData(book.status)
        if idx >= 0:
            self.inputs["status"].setCurrentIndex(idx)
        else:
            idx = self.inputs["status"].findData(DEFAULT_STATUS)
            self.inputs["status"].setCurrentIndex(max(idx, 0))
        self.cover_path_input.setText(book.cover_path or "")
        self.cover_changed = False
        self.btn_save.setText(tr("save_changes"))
        self.tabs.setTabText(1, tr("tab_edit"))
        self.tabs.setCurrentIndex(1)
        focused = QApplication.focusWidget()
        if focused is not None:
            focused.clearFocus()

    # ============================================================
    # Главная страница
    # ============================================================
    def _build_main_page(self):
        layout = QVBoxLayout(self.main_page)
        layout.setContentsMargins(8, 8, 8, 0)
        layout.setSpacing(6)
        bar = QHBoxLayout()
        bar.setSpacing(4)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(tr("search_ph"))
        self.search_input.setFixedWidth(170)
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._on_search_changed)
        bar.addWidget(self.search_input)
        bar.addWidget(_mini_label(tr("genre_short")))
        self.filter_genre = QComboBox()
        self.filter_genre.setFixedWidth(210)
        self.filter_genre.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon
        )
        self.filter_genre.setMinimumContentsLength(20)
        self.filter_genre.currentIndexChanged.connect(self._on_filter_changed)
        bar.addWidget(self.filter_genre)
        bar.addWidget(_mini_label(tr("year").rstrip(":")))
        self.filter_year = QComboBox()
        self.filter_year.setFixedWidth(72)
        self.filter_year.currentIndexChanged.connect(self._on_filter_changed)
        bar.addWidget(self.filter_year)
        bar.addWidget(_mini_label(tr("rating").rstrip(":")))
        self.filter_rating = QComboBox()
        self.filter_rating.addItems(["", "1", "2", "3", "4", "5"])
        self.filter_rating.setFixedWidth(60)
        self.filter_rating.currentIndexChanged.connect(self._on_filter_changed)
        bar.addWidget(self.filter_rating)
        bar.addWidget(_mini_label(tr("status_short")))
        self.filter_status = QComboBox()
        self.filter_status.addItem(tr("all"), "")
        for st in VALID_STATUSES:
            self.filter_status.addItem(tr(status_display_key(st)), st)
        self.filter_status.setFixedWidth(108)
        self.filter_status.currentIndexChanged.connect(self._on_filter_changed)
        bar.addWidget(self.filter_status)
        bar.addWidget(_mini_label(tr("sort").rstrip(":")))
        self.sort_box = QComboBox()
        self.sort_box.addItems([
            tr("sort_order_new"),
            tr("sort_order_old"),
            tr("sort_none"),
            tr("sort_title_up"), tr("sort_title_down"),
            tr("sort_author_up"), tr("sort_author_down"),
            tr("sort_year_up"), tr("sort_year_down"),
            tr("sort_rating_up"), tr("sort_rating_down"),
        ])
        self.sort_box.setCurrentIndex(0)
        self.sort_box.setFixedWidth(150)
        self.sort_box.currentIndexChanged.connect(self._on_filter_changed)
        bar.addWidget(self.sort_box)
        bar.addStretch()
        self.btn_export = QPushButton(tr("export"))
        self.btn_export.setFixedHeight(26)
        self.btn_export.clicked.connect(self._export_books)
        self.btn_import = QPushButton(tr("import"))
        self.btn_import.setFixedHeight(26)
        self.btn_import.clicked.connect(self._import_books)
        self.btn_reset = QPushButton(tr("reset"))
        self.btn_reset.setFixedHeight(26)
        self.btn_reset.clicked.connect(self.reset_filters)
        bar.addWidget(self.btn_export)
        bar.addWidget(self.btn_import)
        bar.addWidget(self.btn_reset)
        layout.addLayout(bar)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.scroll_widget = QWidget()
        self.scroll_widget.setMinimumWidth(
            CARD_MIN_WIDTH * COLUMNS + 20 * (COLUMNS + 1)
        )
        self.scroll_layout = QGridLayout(self.scroll_widget)
        self.scroll_layout.setAlignment(Qt.AlignTop)
        self.scroll_layout.setHorizontalSpacing(10)
        self.scroll_layout.setVerticalSpacing(10)
        self.scroll_layout.setContentsMargins(10, 10, 10, 10)
        for c in range(COLUMNS):
            self.scroll_layout.setColumnStretch(c, 1)
        self.scroll.setWidget(self.scroll_widget)
        layout.addWidget(self.scroll, stretch=1)
        pager_container = QWidget()
        pager_container.setFixedHeight(36)
        pager_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        pager = QHBoxLayout(pager_container)
        pager.setContentsMargins(0, 0, 0, 0)
        pager.setSpacing(8)
        pager.addStretch()
        self.btn_prev = QPushButton(tr("prev_page"))
        self.btn_prev.setFixedHeight(26)
        self.btn_prev.clicked.connect(self._go_prev_page)
        pager.addWidget(self.btn_prev)
        self.page_label = QLabel(tr("page_label", 1, 1))
        self.page_label.setStyleSheet(
            "font-size: 12px; color: #444; background: transparent;"
        )
        self.page_label.setAlignment(Qt.AlignCenter)
        self.page_label.setMinimumWidth(120)
        pager.addWidget(self.page_label)
        self.btn_next = QPushButton(tr("next_page"))
        self.btn_next.setFixedHeight(26)
        self.btn_next.clicked.connect(self._go_next_page)
        pager.addWidget(self.btn_next)
        pager.addStretch()
        layout.addWidget(pager_container, alignment=Qt.AlignBottom)

    def _export_books(self):
        filename, _ = QFileDialog.getSaveFileName(
            self, tr("export"), "books_export.json", "JSON (*.json)"
        )
        if not filename:
            return
        self._set_busy(True)
        try:
            if self.tracker.export_to(filename):
                informational_ok(
                    self, tr("success"),
                    tr("export_done", len(self.tracker.get_all_books()))
                )
            else:
                critical_ok(self, tr("error"), tr("export_failed"))
        finally:
            self._set_busy(False)

    def _import_books(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, tr("import"), "", "JSON (*.json)"
        )
        if not filename:
            return
        self._set_busy(True)
        try:
            result = self.tracker.import_from(filename)
            if result.added == 0 and result.errors > 0 and result.duplicates == 0:
                critical_ok(self, tr("error"), tr("import_failed"))
                return
            msg = tr("import_result", result.added, result.duplicates, result.errors)
            if result.missing_covers:
                msg += "\n" + tr("import_missing_covers", result.missing_covers)
            informational_ok(self, tr("import_result_title"), msg)
            self.tracker.cleanup_orphan_covers()
            self.books_changed.emit()
            self.books_changed.emit()
        finally:
            self._set_busy(False)

    def _on_search_changed(self):
        self._search_timer.start()

    def _on_search_timeout(self):
        self.current_page = 0
        self.refresh_main_page()

    def _on_filter_changed(self):
        self.current_page = 0
        self.refresh_main_page()

    def reset_filters(self):
        self._search_timer.stop()
        widgets = (
            self.filter_genre, self.filter_year, self.filter_rating,
            self.filter_status, self.sort_box
        )
        for w in widgets:
            w.blockSignals(True)
        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.filter_genre.setCurrentIndex(0)
        self.filter_year.setCurrentIndex(0)
        self.filter_rating.setCurrentIndex(0)
        self.filter_status.setCurrentIndex(0)
        self.sort_box.setCurrentIndex(0)
        for w in widgets:
            w.blockSignals(False)
        self.search_input.blockSignals(False)
        self.current_page = 0
        self.refresh_main_page()

    def _update_filter_values(self, books):
        current_genre = self.filter_genre.currentText()
        self.filter_genre.blockSignals(True)
        self.filter_genre.clear()
        self.filter_genre.addItem("")
        genres = sorted({g for b in books for g in b.genre})
        self.filter_genre.addItems(genres)
        idx = self.filter_genre.findText(current_genre)
        self.filter_genre.setCurrentIndex(idx if idx >= 0 else 0)
        self.filter_genre.blockSignals(False)
        current_year = self.filter_year.currentText()
        self.filter_year.blockSignals(True)
        self.filter_year.clear()
        self.filter_year.addItem("")
        years = sorted({str(b.year) for b in books if b.year > 0}, reverse=True)
        self.filter_year.addItems(years)
        idx = self.filter_year.findText(current_year)
        self.filter_year.setCurrentIndex(idx if idx >= 0 else 0)
        self.filter_year.blockSignals(False)
        completer = self.inputs["genre"].completer()
        if completer is not None:
            completer.model().setStringList(self._all_genres())

    def _apply_filters_and_sort(self, books):
        q = self.search_input.text().strip().lower()
        if q:
            books = [b for b in books
                     if q in b.title.lower()
                     or q in b.author.lower()
                     or any(q in g.lower() for g in b.genre)
                     or q in (b.plot or "").lower()]
        g = self.filter_genre.currentText().strip()
        if g:
            books = [b for b in books if g in b.genre]
        y = self.filter_year.currentText().strip()
        if y:
            books = [b for b in books if b.year == int(y)]
        r = self.filter_rating.currentText().strip()
        if r:
            books = [b for b in books if b.rating == int(r)]
        st = self.filter_status.currentData()
        if st:
            books = [b for b in books if b.status == st]
        s = self.sort_box.currentText()
        key_map = {
            tr("sort_order_new"): (lambda b: b.order, True),
            tr("sort_order_old"): (lambda b: b.order, False),
            tr("sort_title_up"): (lambda b: b.title.lower(), False),
            tr("sort_title_down"): (lambda b: b.title.lower(), True),
            tr("sort_author_up"): (lambda b: b.author.lower(), False),
            tr("sort_author_down"): (lambda b: b.author.lower(), True),
            tr("sort_year_up"): (lambda b: (b.year == 0, b.year), False),
            tr("sort_year_down"): (lambda b: (b.year == 0, -b.year), False),
            tr("sort_rating_up"): (
                lambda b: (b.rating is None, b.rating if b.rating is not None else 0),
                False
            ),
            tr("sort_rating_down"): (
                lambda b: (b.rating is None, -(b.rating if b.rating is not None else 0)),
                False
            ),
        }
        if s in key_map:
            key, rev = key_map[s]
            books = sorted(books, key=key, reverse=rev)
        return books

    def _clear_scroll_layout(self):
        while self.scroll_layout.count():
            item = self.scroll_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    # ---------------- пагинация ----------------
    def _total_pages(self):
        total = len(self._filtered_books)
        if total == 0:
            return 1
        return (total + self.page_size - 1) // self.page_size

    def _update_pager(self):
        total_pages = self._total_pages()
        if self.current_page >= total_pages:
            self.current_page = total_pages - 1
        if self.current_page < 0:
            self.current_page = 0
        self.page_label.setText(
            tr("page_label", self.current_page + 1, total_pages)
        )
        self.btn_prev.setEnabled(self.current_page > 0)
        self.btn_next.setEnabled(self.current_page < total_pages - 1)

    def _go_prev_page(self):
        if self.current_page > 0:
            self.current_page -= 1
            self._render_page()

    def _go_next_page(self):
        if self.current_page < self._total_pages() - 1:
            self.current_page += 1
            self._render_page()

    def _render_page(self):
        self._clear_scroll_layout()
        total_pages = self._total_pages()
        if self.current_page >= total_pages:
            self.current_page = total_pages - 1
        if self.current_page < 0:
            self.current_page = 0
        start = self.current_page * self.page_size
        end = start + self.page_size
        page_books = self._filtered_books[start:end]
        if not page_books:
            lbl = QLabel(tr("no_books"))
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet(
                "font-size: 14px; color: gray; margin-top: 20px; "
                "background: transparent;"
            )
            self.scroll_layout.addWidget(lbl, 0, 0, 1, COLUMNS)
        else:
            for index, book in enumerate(page_books):
                row = index // COLUMNS
                col = index % COLUMNS
                card = BookCard(
                    book, BASE_DIR,
                    on_details=lambda b: show_book_details_dialog(self, b, BASE_DIR),
                    on_edit=self.start_edit,
                    on_delete=self.delete_book,
                )
                self.scroll_layout.addWidget(card, row, col)
        self._update_pager()
        self.scroll.verticalScrollBar().setValue(0)

    def refresh_main_page(self):
        all_books = self.tracker.get_all_books()
        signature = tuple(
            (b.title, b.author, b.year, tuple(b.genre),
             b.rating, b.status, b.order)
            for b in all_books
        )
        if signature != self._last_books_signature:
            self._update_filter_values(all_books)
            self._last_books_signature = signature
        self._filtered_books = self._apply_filters_and_sort(all_books)
        self._render_page()

    def _refresh_stats(self):
        self.stats_page.refresh(self.tracker.get_all_books())

    def delete_book(self, book):
        if question_yes_no(
            self, tr("delete_title"), tr("delete_confirm", book.title),
            default_yes=False
        ):
            self._set_busy(True)
            if not self.tracker.remove_book(book):
                critical_ok(self, tr("error"), tr("delete_failed"))
                return
            if self.editing_book is book:
                self._reset_form()
            self.tracker.cleanup_orphan_covers()
            self.books_changed.emit()