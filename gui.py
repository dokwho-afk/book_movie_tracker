import os
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QLabel, QLineEdit, QTextEdit, QComboBox, QPushButton,
    QScrollArea, QGridLayout, QFileDialog, QCompleter,
    QSizePolicy, QApplication
)
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction
from tracker import (
    BookTracker, MovieTracker, MAX_COVER_BYTES, SUPPORTED_COVER_EXTS
)
from widgets import (
    BookCard, MovieCard, show_item_details_dialog, RuTextEdit,
    COVER_W, CARD_MIN_WIDTH, install_context_menu
)
from stats import BookStatsPage, MovieStatsPage
from i18n import tr, set_lang, get_lang
from models import (
    Book, Movie,
    VALID_BOOK_STATUSES, DEFAULT_BOOK_STATUS,
    VALID_MOVIE_STATUSES, DEFAULT_MOVIE_STATUS,
    status_display_key,
    MAX_TITLE_LEN, MAX_AUTHOR_LEN, MAX_DIRECTOR_LEN,
    BOOK_MAX_RATING, MOVIE_MAX_RATING,
)
from theme import question_yes_no, informational_ok, critical_ok, warning_ok
from storage import get_base_dir, get_covers_dir

BASE_DIR = get_base_dir()
SUPPORTED_EXTS = SUPPORTED_COVER_EXTS
COLUMNS = 4
PAGE_SIZE = COLUMNS * 6
MAX_DURATION = 10000


def _resolve_cover_path(cover_path, covers_subdir="covers"):
    if not cover_path:
        return ""
    p = str(cover_path).replace("\\", "/").strip()
    if os.path.isabs(p) and os.path.exists(p):
        return p
    cand = os.path.join(BASE_DIR, p)
    if os.path.exists(cand):
        return cand
    name = os.path.basename(p)
    cand2 = os.path.join(get_covers_dir(covers_subdir), name)
    if os.path.exists(cand2):
        return cand2
    return cand


def _mini_label(text):
    lbl = QLabel(text)
    lbl.setStyleSheet("font-size: 11px; color: #555; background: transparent;")
    return lbl


class _MediaPage(QWidget):
    def __init__(self, app, kind="book"):
        super().__init__()
        self.app = app
        self.kind = kind
        self.is_book = (kind == "book")
        self.model_cls = Book if self.is_book else Movie
        self.tracker = app.book_tracker if self.is_book else app.movie_tracker
        self.covers_subdir = "covers" if self.is_book else "movie_covers"
        self._filtered = []
        self.current_page = 0
        self.page_size = PAGE_SIZE
        self._last_signature = None
        self._search_timer = QTimer()
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(250)
        self._search_timer.timeout.connect(self._on_search_timeout)
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 0)
        layout.setSpacing(6)

        bar = QHBoxLayout()
        bar.setSpacing(4)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            tr("search_ph_book") if self.is_book else tr("search_ph_movie")
        )
        self.search_input.setFixedWidth(170)
        self.search_input.setClearButtonEnabled(True)
        install_context_menu(self.search_input)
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
        max_r = BOOK_MAX_RATING if self.is_book else MOVIE_MAX_RATING
        self.filter_rating.addItems([""] + [str(i) for i in range(1, max_r + 1)])
        self.filter_rating.setFixedWidth(60)
        self.filter_rating.currentIndexChanged.connect(self._on_filter_changed)
        bar.addWidget(self.filter_rating)

        bar.addWidget(_mini_label(tr("status_short")))
        self.filter_status = QComboBox()
        self._fill_status_filter()
        self.filter_status.setFixedWidth(120)
        self.filter_status.currentIndexChanged.connect(self._on_filter_changed)
        bar.addWidget(self.filter_status)

        bar.addWidget(_mini_label(tr("sort").rstrip(":")))
        self.sort_box = QComboBox()
        self._fill_sort_box()
        self.sort_box.setCurrentIndex(0)
        self.sort_box.setFixedWidth(170)
        self.sort_box.currentIndexChanged.connect(self._on_filter_changed)
        bar.addWidget(self.sort_box)

        bar.addStretch()

        self.btn_export = QPushButton(tr("export"))
        self.btn_export.setFixedHeight(26)
        self.btn_export.clicked.connect(self._export_items)
        self.btn_import = QPushButton(tr("import"))
        self.btn_import.setFixedHeight(26)
        self.btn_import.clicked.connect(self._import_items)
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

    def _fill_status_filter(self):
        self.filter_status.blockSignals(True)
        self.filter_status.clear()
        self.filter_status.addItem(tr("all"), "")
        statuses = VALID_BOOK_STATUSES if self.is_book else VALID_MOVIE_STATUSES
        for st in statuses:
            self.filter_status.addItem(
                tr(status_display_key(st, self.model_cls)), st
            )
        self.filter_status.setCurrentIndex(0)
        self.filter_status.blockSignals(False)

    def _fill_sort_box(self):
        person_up = "sort_author_up" if self.is_book else "sort_director_up"
        person_down = "sort_author_down" if self.is_book else "sort_director_down"
        items = [
            tr("sort_order_new"), tr("sort_order_old"), tr("sort_none"),
            tr("sort_title_up"), tr("sort_title_down"),
            tr(person_up), tr(person_down),
            tr("sort_year_up"), tr("sort_year_down"),
            tr("sort_rating_up"), tr("sort_rating_down"),
        ]
        self.sort_box.blockSignals(True)
        self.sort_box.clear()
        self.sort_box.addItems(items)
        self.sort_box.blockSignals(False)

    def retranslate(self):
        self.search_input.setPlaceholderText(
            tr("search_ph_book") if self.is_book else tr("search_ph_movie")
        )
        cur_status = self.filter_status.currentData()
        self._fill_status_filter()
        idx = self.filter_status.findData(cur_status)
        self.filter_status.setCurrentIndex(max(idx, 0))

        cur_sort_idx = self.sort_box.currentIndex()
        self._fill_sort_box()
        self.sort_box.setCurrentIndex(
            min(cur_sort_idx, self.sort_box.count() - 1)
        )
        self.btn_export.setText(tr("export"))
        self.btn_import.setText(tr("import"))
        self.btn_reset.setText(tr("reset"))
        self.btn_prev.setText(tr("prev_page"))
        self.btn_next.setText(tr("next_page"))
        self._update_pager()
        self._render_page()

    def _on_search_changed(self):
        self._search_timer.start()

    def _on_search_timeout(self):
        self.current_page = 0
        self.refresh_page()

    def _on_filter_changed(self):
        self.current_page = 0
        self.refresh_page()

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
        self.refresh_page()

    def _update_filter_values(self, items):
        current_genre = self.filter_genre.currentText()
        self.filter_genre.blockSignals(True)
        self.filter_genre.clear()
        self.filter_genre.addItem("")
        genres = sorted({g for b in items for g in b.genre})
        self.filter_genre.addItems(genres)
        idx = self.filter_genre.findText(current_genre)
        self.filter_genre.setCurrentIndex(idx if idx >= 0 else 0)
        self.filter_genre.blockSignals(False)

        current_year = self.filter_year.currentText()
        self.filter_year.blockSignals(True)
        self.filter_year.clear()
        self.filter_year.addItem("")
        years = sorted({str(b.year) for b in items if b.year > 0}, reverse=True)
        self.filter_year.addItems(years)
        idx = self.filter_year.findText(current_year)
        self.filter_year.setCurrentIndex(idx if idx >= 0 else 0)
        self.filter_year.blockSignals(False)

    def _apply_filters_and_sort(self, items):
        q = self.search_input.text().strip().lower()
        if q:
            items = [
                b for b in items
                if q in b.title.lower()
                or q in b.person.lower()
                or any(q in g.lower() for g in b.genre)
                or q in (b.plot or "").lower()
            ]
        g = self.filter_genre.currentText().strip()
        if g:
            items = [b for b in items if g in b.genre]
        y = self.filter_year.currentText().strip()
        if y:
            items = [b for b in items if b.year == int(y)]
        r = self.filter_rating.currentText().strip()
        if r:
            items = [b for b in items if b.rating == int(r)]
        st = self.filter_status.currentData()
        if st:
            items = [b for b in items if b.status == st]

        s = self.sort_box.currentText()
        person_up = "sort_author_up" if self.is_book else "sort_director_up"
        person_down = "sort_author_down" if self.is_book else "sort_director_down"
        key_map = {
            tr("sort_order_new"): (lambda b: b.order, True),
            tr("sort_order_old"): (lambda b: b.order, False),
            tr("sort_title_up"): (lambda b: b.title.lower(), False),
            tr("sort_title_down"): (lambda b: b.title.lower(), True),
            tr(person_up): (lambda b: b.person.lower(), False),
            tr(person_down): (lambda b: b.person.lower(), True),
            tr("sort_year_up"): (lambda b: (b.year == 0, b.year), False),
            tr("sort_year_down"): (lambda b: (b.year == 0, -b.year), False),
            tr("sort_rating_up"): (
                lambda b: (b.rating is None,
                           b.rating if b.rating is not None else 0),
                False
            ),
            tr("sort_rating_down"): (
                lambda b: (b.rating is None,
                           -(b.rating if b.rating is not None else 0)),
                False
            ),
        }
        if s in key_map:
            key, rev = key_map[s]
            items = sorted(items, key=key, reverse=rev)
        return items

    def _clear_scroll_layout(self):
        while self.scroll_layout.count():
            item = self.scroll_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _total_pages(self):
        total = len(self._filtered)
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
        page_items = self._filtered[start:end]

        if not page_items:
            lbl = QLabel(tr("no_books") if self.is_book else tr("no_movies"))
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setStyleSheet(
                "font-size: 14px; color: gray; margin-top: 20px; "
                "background: transparent;"
            )
            self.scroll_layout.addWidget(lbl, 0, 0, 1, COLUMNS)
        else:
            card_cls = BookCard if self.is_book else MovieCard
            for index, item in enumerate(page_items):
                row = index // COLUMNS
                col = index % COLUMNS
                card = card_cls(
                    item, BASE_DIR,
                    on_details=lambda it: show_item_details_dialog(
                        self, it, BASE_DIR
                    ),
                    on_edit=self.app.start_edit,
                    on_delete=self.app.delete_item,
                )
                self.scroll_layout.addWidget(card, row, col)
        self._update_pager()
        self.scroll.verticalScrollBar().setValue(0)

    def refresh_page(self):
        items = self.tracker.get_all_books()
        signature = tuple(
            (b.title, b.person, b.year, tuple(b.genre),
             b.rating, b.status, b.order, b.cover_path, b.plot)
            for b in items
        )
        if signature != self._last_signature:
            self._update_filter_values(items)
            self._last_signature = signature
        self._filtered = self._apply_filters_and_sort(items)
        self._render_page()

    def _export_items(self):
        default_name = (
            "books_export.json" if self.is_book else "movies_export.json"
        )
        filename, _ = QFileDialog.getSaveFileName(
            self, tr("export"), default_name, "JSON (*.json)"
        )
        if not filename:
            return
        self.app._set_busy(True)
        try:
            if self.tracker.export_to(filename):
                informational_ok(
                    self, tr("success"),
                    tr("export_done", len(self.tracker.get_all_books()))
                )
            else:
                critical_ok(self, tr("error"), tr("export_failed"))
        finally:
            self.app._set_busy(False)

    def _import_items(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, tr("import"), "", "JSON (*.json)"
        )
        if not filename:
            return
        self.app._set_busy(True)
        try:
            result = self.tracker.import_from(filename)
            if result.added == 0 and result.errors > 0 and result.duplicates == 0:
                critical_ok(self, tr("error"), tr("import_failed"))
                return
            msg = tr(
                "import_result", result.added,
                result.duplicates, result.errors
            )
            if result.missing_covers:
                msg += "\n" + tr(
                    "import_missing_covers", result.missing_covers
                )
            informational_ok(self, tr("import_result_title"), msg)
            self.tracker.cleanup_orphan_covers()
            self.app.emit_changed(self.kind)
        finally:
            self.app._set_busy(False)


class BookTrackerApp(QMainWindow):
    books_changed = Signal()
    movies_changed = Signal()

    TAB_BOOKS = 0
    TAB_BOOK_FORM = 1
    TAB_BOOK_STATS = 2
    TAB_MOVIES = 3
    TAB_MOVIE_FORM = 4
    TAB_MOVIE_STATS = 5

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("app_title"))
        self.resize(1400, 900)
        self.setMinimumSize(1000, 650)

        self.book_tracker = BookTracker()
        self.movie_tracker = MovieTracker()
        os.makedirs(get_covers_dir("covers"), exist_ok=True)
        os.makedirs(get_covers_dir("movie_covers"), exist_ok=True)
        self.book_tracker.cleanup_orphan_covers()
        self.movie_tracker.cleanup_orphan_covers()

        self.editing_book = None
        self.editing_movie = None
        self.cover_changed_book = False
        self.cover_changed_movie = False

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)

        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        self.books_page = _MediaPage(self, "book")
        self.movies_page = _MediaPage(self, "movie")

        self.form_book_page = QWidget()
        self.form_movie_page = QWidget()
        self.stats_books_page = BookStatsPage()
        self.stats_movies_page = MovieStatsPage()

        self.tabs.addTab(self.books_page, tr("tab_books"))
        self.tabs.addTab(self.form_book_page, tr("tab_add_book"))
        self.tabs.addTab(self.stats_books_page, tr("tab_stats_books"))
        self.tabs.addTab(self.movies_page, tr("tab_movies"))
        self.tabs.addTab(self.form_movie_page, tr("tab_add_movie"))
        self.tabs.addTab(self.stats_movies_page, tr("tab_stats_movies"))

        self._build_menu()
        self._build_book_form()
        self._build_movie_form()

        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.books_changed.connect(self._on_books_changed)
        self.movies_changed.connect(self._on_movies_changed)

        self.books_page.refresh_page()
        self.movies_page.refresh_page()

    def _build_menu(self):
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
        set_lang(lang_code)
        self.ru_action.setChecked(lang_code == "ru")
        self.en_action.setChecked(lang_code == "en")

        self.setWindowTitle(tr("app_title"))
        self.tabs.setTabText(self.TAB_BOOKS, tr("tab_books"))
        self.tabs.setTabText(
            self.TAB_BOOK_FORM,
            tr("tab_edit_book") if self.editing_book else tr("tab_add_book")
        )
        self.tabs.setTabText(self.TAB_BOOK_STATS, tr("tab_stats_books"))
        self.tabs.setTabText(self.TAB_MOVIES, tr("tab_movies"))
        self.tabs.setTabText(
            self.TAB_MOVIE_FORM,
            tr("tab_edit_movie") if self.editing_movie else tr("tab_add_movie")
        )
        self.tabs.setTabText(self.TAB_MOVIE_STATS, tr("tab_stats_movies"))

        self.books_page.retranslate()
        self.movies_page.retranslate()
        self._retranslate_book_form()
        self._retranslate_movie_form()

        self.stats_books_page.retranslate()
        self.stats_movies_page.retranslate()
        self._refresh_stats_books()
        self._refresh_stats_movies()

        if self.tabs.currentWidget() is self.stats_books_page:
            self._refresh_stats_books()
        elif self.tabs.currentWidget() is self.stats_movies_page:
            self._refresh_stats_movies()

    def _build_book_form(self):
        self.book_inputs = {}
        layout = QVBoxLayout(self.form_book_page)
        form = QGridLayout()
        form.setColumnStretch(1, 1)

        fields = [
            ("title_lbl", "title", True, QLineEdit),
            ("author_lbl", "author", True, QLineEdit),
            ("year_lbl", "year", False, QLineEdit),
            ("genre_lbl", "genre", True, QLineEdit),
            ("rating_lbl", "rating", False, QLineEdit),
            ("status_lbl", "status", False, QComboBox),
            ("plot_lbl", "plot", False, RuTextEdit),
        ]
        self.book_form = form
        for i, (label_key, key, req, cls) in enumerate(fields):
            lbl = QLabel(tr(label_key))
            if req:
                lbl.setText(
                    f"{tr(label_key)} <span style='color:red;'>*</span>"
                )
                lbl.setTextFormat(Qt.RichText)
            form.addWidget(lbl, i, 0, Qt.AlignTop)
            if cls is QComboBox:
                inp = QComboBox()
                for st in VALID_BOOK_STATUSES:
                    inp.addItem(tr(status_display_key(st, Book)), st)
            elif cls is RuTextEdit:
                inp = RuTextEdit()
                inp.setFixedHeight(100)
            else:
                inp = QLineEdit()
                install_context_menu(inp)
                if key == "genre":
                    completer = QCompleter(
                        self._all_genres(self.book_tracker)
                    )
                    completer.setCaseSensitivity(Qt.CaseInsensitive)
                    completer.setFilterMode(Qt.MatchContains)
                    inp.setCompleter(completer)
            self.book_inputs[key] = inp
            form.addWidget(inp, i, 1)

        cover_layout = QHBoxLayout()
        self.book_cover_input = QLineEdit()
        self.book_cover_input.setReadOnly(True)
        install_context_menu(self.book_cover_input)
        self.book_cover_btn = QPushButton(tr("choose_file"))
        self.book_cover_btn.clicked.connect(
            lambda: self._select_cover(
                self.book_cover_input, self.book_cover_btn, "book"
            )
        )
        cover_layout.addWidget(self.book_cover_input)
        cover_layout.addWidget(self.book_cover_btn)
        form.addWidget(QLabel(tr("cover_lbl")), 7, 0)
        form.addLayout(cover_layout, 7, 1)

        layout.addLayout(form)

        btn_layout = QHBoxLayout()
        self.book_save_btn = QPushButton(tr("save_book"))
        self.book_save_btn.clicked.connect(self.save_book)
        self.book_cancel_btn = QPushButton(tr("cancel"))
        self.book_cancel_btn.clicked.connect(self.cancel_edit_book)
        btn_layout.addStretch()
        btn_layout.addWidget(self.book_save_btn)
        btn_layout.addWidget(self.book_cancel_btn)
        btn_layout.addStretch()
        layout.addSpacing(20)
        layout.addLayout(btn_layout)
        layout.addStretch()

    def _retranslate_book_form(self):
        keys = [
            "title_lbl", "author_lbl", "year_lbl", "genre_lbl",
            "rating_lbl", "status_lbl", "plot_lbl"
        ]
        for row, key in enumerate(keys):
            item = self.book_form.itemAtPosition(row, 0)
            if item and item.widget():
                required = key in ("title_lbl", "author_lbl", "genre_lbl")
                text = tr(key)
                if required:
                    text += " <span style='color:red;'>*</span>"
                item.widget().setText(text)
                item.widget().setTextFormat(Qt.RichText)
        cover_item = self.book_form.itemAtPosition(7, 0)
        if cover_item and cover_item.widget():
            cover_item.widget().setText(tr("cover_lbl"))
        self.book_cover_btn.setText(tr("choose_file"))
        cur = self.book_inputs["status"].currentData()
        self.book_inputs["status"].blockSignals(True)
        self.book_inputs["status"].clear()
        for st in VALID_BOOK_STATUSES:
            self.book_inputs["status"].addItem(
                tr(status_display_key(st, Book)), st
            )
        idx = self.book_inputs["status"].findData(cur)
        self.book_inputs["status"].setCurrentIndex(max(idx, 0))
        self.book_inputs["status"].blockSignals(False)
        self.book_save_btn.setText(
            tr("save_changes") if self.editing_book else tr("save_book")
        )
        self.book_cancel_btn.setText(tr("cancel"))

    def _build_movie_form(self):
        self.movie_inputs = {}
        layout = QVBoxLayout(self.form_movie_page)
        form = QGridLayout()
        form.setColumnStretch(1, 1)

        fields = [
            ("title_lbl", "title", True, QLineEdit),
            ("director_lbl", "director", True, QLineEdit),
            ("year_lbl", "year", False, QLineEdit),
            ("genre_lbl", "genre", True, QLineEdit),
            ("rating_lbl_movie", "rating", False, QLineEdit),
            ("status_lbl", "status", False, QComboBox),
            ("duration_lbl", "duration", False, QLineEdit),
            ("plot_lbl", "plot", False, RuTextEdit),
        ]
        self.movie_form = form
        for i, (label_key, key, req, cls) in enumerate(fields):
            lbl = QLabel(tr(label_key))
            if req:
                lbl.setText(
                    f"{tr(label_key)} <span style='color:red;'>*</span>"
                )
                lbl.setTextFormat(Qt.RichText)
            form.addWidget(lbl, i, 0, Qt.AlignTop)
            if cls is QComboBox:
                inp = QComboBox()
                for st in VALID_MOVIE_STATUSES:
                    inp.addItem(tr(status_display_key(st, Movie)), st)
            elif cls is RuTextEdit:
                inp = RuTextEdit()
                inp.setFixedHeight(100)
            else:
                inp = QLineEdit()
                install_context_menu(inp)
                if key == "genre":
                    completer = QCompleter(
                        self._all_genres(self.movie_tracker)
                    )
                    completer.setCaseSensitivity(Qt.CaseInsensitive)
                    completer.setFilterMode(Qt.MatchContains)
                    inp.setCompleter(completer)
            self.movie_inputs[key] = inp
            form.addWidget(inp, i, 1)

        cover_layout = QHBoxLayout()
        self.movie_cover_input = QLineEdit()
        self.movie_cover_input.setReadOnly(True)
        install_context_menu(self.movie_cover_input)
        self.movie_cover_btn = QPushButton(tr("choose_file"))
        self.movie_cover_btn.clicked.connect(
            lambda: self._select_cover(
                self.movie_cover_input, self.movie_cover_btn, "movie"
            )
        )
        cover_layout.addWidget(self.movie_cover_input)
        cover_layout.addWidget(self.movie_cover_btn)
        form.addWidget(QLabel(tr("cover_lbl")), 8, 0)
        form.addLayout(cover_layout, 8, 1)

        layout.addLayout(form)

        btn_layout = QHBoxLayout()
        self.movie_save_btn = QPushButton(tr("save_movie"))
        self.movie_save_btn.clicked.connect(self.save_movie)
        self.movie_cancel_btn = QPushButton(tr("cancel"))
        self.movie_cancel_btn.clicked.connect(self.cancel_edit_movie)
        btn_layout.addStretch()
        btn_layout.addWidget(self.movie_save_btn)
        btn_layout.addWidget(self.movie_cancel_btn)
        btn_layout.addStretch()
        layout.addSpacing(20)
        layout.addLayout(btn_layout)
        layout.addStretch()

    def _retranslate_movie_form(self):
        keys = [
            "title_lbl", "director_lbl", "year_lbl", "genre_lbl",
            "rating_lbl_movie", "status_lbl", "duration_lbl", "plot_lbl"
        ]
        for row, key in enumerate(keys):
            item = self.movie_form.itemAtPosition(row, 0)
            if item and item.widget():
                required = key in ("title_lbl", "director_lbl", "genre_lbl")
                text = tr(key)
                if required:
                    text += " <span style='color:red;'>*</span>"
                item.widget().setText(text)
                item.widget().setTextFormat(Qt.RichText)
        cover_item = self.movie_form.itemAtPosition(8, 0)
        if cover_item and cover_item.widget():
            cover_item.widget().setText(tr("cover_lbl"))
        self.movie_cover_btn.setText(tr("choose_file"))
        cur = self.movie_inputs["status"].currentData()
        self.movie_inputs["status"].blockSignals(True)
        self.movie_inputs["status"].clear()
        for st in VALID_MOVIE_STATUSES:
            self.movie_inputs["status"].addItem(
                tr(status_display_key(st, Movie)), st
            )
        idx = self.movie_inputs["status"].findData(cur)
        self.movie_inputs["status"].setCurrentIndex(max(idx, 0))
        self.movie_inputs["status"].blockSignals(False)
        self.movie_save_btn.setText(
            tr("save_changes") if self.editing_movie else tr("save_movie")
        )
        self.movie_cancel_btn.setText(tr("cancel"))

    @staticmethod
    def _all_genres(tracker):
        genres = set()
        for b in tracker.get_all_books():
            for g in b.genre:
                genres.add(g)
        return sorted(genres)

    def _select_cover(self, line_edit, button, kind):
        exts = " ".join(f"*{e}" for e in SUPPORTED_EXTS)
        file_path, _ = QFileDialog.getOpenFileName(
            self, tr("choose_file"), "", f"Images ({exts})"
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
        line_edit.setText(file_path)
        if kind == "book":
            self.cover_changed_book = True
        else:
            self.cover_changed_movie = True

    def _read_form(self, inputs, is_book):
        title = inputs["title"].text().strip()
        person_key = "author" if is_book else "director"
        person = inputs[person_key].text().strip()
        person_label = (
            tr("author_lbl").rstrip(":")
            if is_book else tr("director_lbl").rstrip(":")
        )
        if not title or not person:
            critical_ok(self, tr("error"), tr("required", person_label))
            return None
        max_person = MAX_AUTHOR_LEN if is_book else MAX_DIRECTOR_LEN
        if len(title) > MAX_TITLE_LEN or len(person) > max_person:
            critical_ok(
                self, tr("error"),
                tr("too_long", person_label.lower(), MAX_TITLE_LEN)
            )
            return None

        raw_genre = inputs["genre"].text()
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

        year_str = inputs["year"].text().strip()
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

        rating_str = inputs["rating"].text().strip()
        max_rating = BOOK_MAX_RATING if is_book else MOVIE_MAX_RATING
        if rating_str:
            try:
                rating = int(rating_str)
                if not (1 <= rating <= max_rating):
                    raise ValueError
            except ValueError:
                msg_key = "rating_invalid_book" if is_book else "rating_invalid_movie"
                critical_ok(self, tr("error"), tr(msg_key))
                return None
        else:
            rating = None

        plot = inputs["plot"].toPlainText().strip().replace("\n", " ")
        status = inputs["status"].currentData()
        data = {
            "title": title, "person": person, "year": year,
            "genre": genre, "rating": rating, "plot": plot,
            "status": status,
        }
        if not is_book:
            dur_str = inputs["duration"].text().strip()
            if dur_str:
                try:
                    duration = int(dur_str)
                    if not (0 <= duration <= MAX_DURATION):
                        raise ValueError
                except ValueError:
                    critical_ok(
                        self, tr("error"),
                        tr("duration_invalid", MAX_DURATION)
                    )
                    return None
            else:
                duration = 0
            data["duration"] = duration
        return data

    def save_book(self):
        data = self._read_form(self.book_inputs, is_book=True)
        if data is None:
            return
        source_cover = self.book_cover_input.text().strip()
        self._set_busy(True)
        try:
            if self.editing_book:
                book = self.editing_book
                old_cover = book.cover_path
                new_cover = old_cover
                if (
                    self.cover_changed_book
                    and source_cover
                    and os.path.isfile(source_cover)
                ):
                    new_cover = self.book_tracker.copy_cover_into_covers(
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
                ok = self.book_tracker.update_book(
                    book, data["title"], data["person"], data["year"],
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
                    final_cover = self.book_tracker.copy_cover_into_covers(
                        source_cover, data["title"]
                    )
                    if not final_cover:
                        warning_ok(
                            self, tr("cover_lbl"), tr("cover_saved_without")
                        )
                new_book = self.book_tracker.add_book(
                    data["title"], data["person"], data["year"],
                    data["genre"], data["rating"], data["plot"],
                    final_cover, data["status"]
                )
                if new_book is None:
                    critical_ok(self, tr("error"), tr("save_failed"))
                    return
                informational_ok(self, tr("success"), tr("book_added"))
            self._reset_book_form()
            self.books_changed.emit()
            self.tabs.setCurrentIndex(self.TAB_BOOKS)
        finally:
            self._set_busy(False)

    def save_movie(self):
        data = self._read_form(self.movie_inputs, is_book=False)
        if data is None:
            return
        source_cover = self.movie_cover_input.text().strip()
        self._set_busy(True)
        try:
            if self.editing_movie:
                movie = self.editing_movie
                old_cover = movie.cover_path
                new_cover = old_cover
                if (
                    self.cover_changed_movie
                    and source_cover
                    and os.path.isfile(source_cover)
                ):
                    new_cover = self.movie_tracker.copy_cover_into_covers(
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
                ok = self.movie_tracker.update_book(
                    movie, data["title"], data["person"], data["year"],
                    data["genre"], data["rating"], data["plot"],
                    new_cover, data["status"],
                    delete_old_cover=delete_old,
                    duration=data["duration"]
                )
                if not ok:
                    critical_ok(self, tr("error"), tr("update_failed"))
                    return
                informational_ok(self, tr("success"), tr("movie_updated"))
            else:
                final_cover = ""
                if source_cover and os.path.isfile(source_cover):
                    final_cover = self.movie_tracker.copy_cover_into_covers(
                        source_cover, data["title"]
                    )
                    if not final_cover:
                        warning_ok(
                            self, tr("cover_lbl"), tr("cover_saved_without")
                        )
                new_movie = self.movie_tracker.add_book(
                    data["title"], data["person"], data["year"],
                    data["genre"], data["rating"], data["plot"],
                    final_cover, data["status"],
                    duration=data["duration"]
                )
                if new_movie is None:
                    critical_ok(self, tr("error"), tr("save_failed"))
                    return
                informational_ok(self, tr("success"), tr("movie_added"))
            self._reset_movie_form()
            self.movies_changed.emit()
            self.tabs.setCurrentIndex(self.TAB_MOVIES)
        finally:
            self._set_busy(False)

    def _reset_book_form(self):
        for key, inp in self.book_inputs.items():
            if key == "status":
                inp.setCurrentIndex(0)
            else:
                inp.clear()
        self.book_cover_input.clear()
        self.editing_book = None
        self.cover_changed_book = False
        self.book_save_btn.setText(tr("save_book"))
        self.tabs.setTabText(self.TAB_BOOK_FORM, tr("tab_add_book"))

    def _reset_movie_form(self):
        for key, inp in self.movie_inputs.items():
            if key == "status":
                inp.setCurrentIndex(0)
            else:
                inp.clear()
        self.movie_cover_input.clear()
        self.editing_movie = None
        self.cover_changed_movie = False
        self.movie_save_btn.setText(tr("save_movie"))
        self.tabs.setTabText(self.TAB_MOVIE_FORM, tr("tab_add_movie"))

    def cancel_edit_book(self):
        self._reset_book_form()
        self.tabs.setCurrentIndex(self.TAB_BOOKS)

    def cancel_edit_movie(self):
        self._reset_movie_form()
        self.tabs.setCurrentIndex(self.TAB_MOVIES)

    def start_edit(self, item):
        if isinstance(item, Book):
            self.editing_book = item
            self.book_inputs["title"].setText(item.title)
            self.book_inputs["author"].setText(item.author)
            self.book_inputs["year"].setText(
                str(item.year) if item.year > 0 else ""
            )
            genres = [g for g in (item.genre or []) if g and g != "Не указан"]
            self.book_inputs["genre"].setText(", ".join(genres))
            self.book_inputs["rating"].setText(
                str(item.rating) if item.rating else ""
            )
            self.book_inputs["plot"].setPlainText(item.plot)
            idx = self.book_inputs["status"].findData(item.status)
            if idx >= 0:
                self.book_inputs["status"].setCurrentIndex(idx)
            else:
                idx = self.book_inputs["status"].findData(DEFAULT_BOOK_STATUS)
                self.book_inputs["status"].setCurrentIndex(max(idx, 0))
            self.book_cover_input.setText(
                _resolve_cover_path(item.cover_path, "covers")
            )
            self.cover_changed_book = False
            self.book_save_btn.setText(tr("save_changes"))
            self.tabs.setTabText(self.TAB_BOOK_FORM, tr("tab_edit_book"))
            self.tabs.setCurrentIndex(self.TAB_BOOK_FORM)
        else:
            self.editing_movie = item
            self.movie_inputs["title"].setText(item.title)
            self.movie_inputs["director"].setText(item.director)
            self.movie_inputs["year"].setText(
                str(item.year) if item.year > 0 else ""
            )
            genres = [g for g in (item.genre or []) if g and g != "Не указан"]
            self.movie_inputs["genre"].setText(", ".join(genres))
            self.movie_inputs["rating"].setText(
                str(item.rating) if item.rating else ""
            )
            self.movie_inputs["plot"].setPlainText(item.plot)
            self.movie_inputs["duration"].setText(
                str(item.duration) if item.duration else ""
            )
            idx = self.movie_inputs["status"].findData(item.status)
            if idx >= 0:
                self.movie_inputs["status"].setCurrentIndex(idx)
            else:
                idx = self.movie_inputs["status"].findData(
                    DEFAULT_MOVIE_STATUS
                )
                self.movie_inputs["status"].setCurrentIndex(max(idx, 0))
            self.movie_cover_input.setText(
                _resolve_cover_path(item.cover_path, "movie_covers")
            )
            self.cover_changed_movie = False
            self.movie_save_btn.setText(tr("save_changes"))
            self.tabs.setTabText(self.TAB_MOVIE_FORM, tr("tab_edit_movie"))
            self.tabs.setCurrentIndex(self.TAB_MOVIE_FORM)

        focused = QApplication.focusWidget()
        if focused is not None:
            focused.clearFocus()

    def delete_item(self, item):
        if isinstance(item, Book):
            tracker = self.book_tracker
            editing = self.editing_book is item
        else:
            tracker = self.movie_tracker
            editing = self.editing_movie is item

        if question_yes_no(
            self, tr("delete_title"), tr("delete_confirm", item.title),
            default_yes=False
        ):
            self._set_busy(True)
            try:
                if not tracker.remove_book(item):
                    critical_ok(self, tr("error"), tr("delete_failed"))
                    return
                if editing:
                    if isinstance(item, Book):
                        self._reset_book_form()
                    else:
                        self._reset_movie_form()
                tracker.cleanup_orphan_covers()
                if isinstance(item, Book):
                    self.books_changed.emit()
                else:
                    self.movies_changed.emit()
            finally:
                self._set_busy(False)

    def emit_changed(self, kind):
        if kind == "book":
            self.books_changed.emit()
        else:
            self.movies_changed.emit()

    def _on_books_changed(self):
        self.books_page.current_page = 0
        self.books_page.refresh_page()
        if self.tabs.currentWidget() is self.stats_books_page:
            self._refresh_stats_books()

    def _on_movies_changed(self):
        self.movies_page.current_page = 0
        self.movies_page.refresh_page()
        if self.tabs.currentWidget() is self.stats_movies_page:
            self._refresh_stats_movies()

    def _on_tab_changed(self, index):
        focused = QApplication.focusWidget()
        if focused is not None:
            focused.clearFocus()
        w = self.tabs.widget(index)
        if w is self.stats_books_page:
            self._refresh_stats_books()
        elif w is self.stats_movies_page:
            self._refresh_stats_movies()

    def _refresh_stats_books(self):
        self.stats_books_page.refresh(self.book_tracker.get_all_books())

    def _refresh_stats_movies(self):
        self.stats_movies_page.refresh(self.movie_tracker.get_all_books())

    def _set_busy(self, busy):
        for btn in (
            self.book_save_btn, self.book_cancel_btn,
            self.movie_save_btn, self.movie_cancel_btn
        ):
            btn.setEnabled(not busy)
        if busy:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
        else:
            QApplication.restoreOverrideCursor()