from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QScrollArea, QFrame
)
from PySide6.QtCore import Qt

from i18n import tr


class StatsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(30)

        # ---------- Левая колонка ----------
        left_widget = QWidget()
        left_widget.setFixedWidth(300)
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(15)

        self.summary_title = QLabel(tr("summary_title"))
        self.summary_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; border: none;"
        )
        left_layout.addWidget(self.summary_title)

        self.summary_text = QLabel()
        self.summary_text.setStyleSheet(
            "font-size: 14px; line-height: 1.5; border: none;"
        )
        self.summary_text.setWordWrap(True)
        left_layout.addWidget(self.summary_text)

        left_layout.addSpacing(20)

        self.top_title = QLabel(tr("top_title"))
        self.top_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; border: none;"
        )
        left_layout.addWidget(self.top_title)

        self.top_text = QLabel()
        self.top_text.setStyleSheet(
            "font-size: 14px; line-height: 1.5; border: none;"
        )
        self.top_text.setWordWrap(True)
        left_layout.addWidget(self.top_text)

        left_layout.addSpacing(20)

        self.top_authors_title = QLabel(tr("top_authors_title"))
        self.top_authors_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; border: none;"
        )
        left_layout.addWidget(self.top_authors_title)

        self.top_authors_text = QLabel()
        self.top_authors_text.setStyleSheet(
            "font-size: 14px; line-height: 1.5; border: none;"
        )
        self.top_authors_text.setWordWrap(True)
        left_layout.addWidget(self.top_authors_text)

        left_layout.addSpacing(20)

        self.status_title = QLabel(tr("status_title"))
        self.status_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; border: none;"
        )
        left_layout.addWidget(self.status_title)

        self.status_text = QLabel()
        self.status_text.setStyleSheet(
            "font-size: 14px; line-height: 1.5; border: none;"
        )
        self.status_text.setWordWrap(True)
        left_layout.addWidget(self.status_text)

        left_layout.addStretch()
        layout.addWidget(left_widget)

        # ---------- Центральная колонка ----------
        center_widget = QWidget()
        center_layout = QVBoxLayout(center_widget)
        center_layout.setContentsMargins(0, 0, 0, 0)

        # FIX: выравниваем заголовок по центру
        chart_title = QLabel(tr("chart_title"))
        chart_title.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        chart_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; margin-bottom: 10px; "
            "border: none;"
        )
        center_layout.addWidget(chart_title)

        self.chart_scroll = QScrollArea()
        self.chart_scroll.setWidgetResizable(True)
        self.chart_scroll.setStyleSheet(
            "QScrollArea { border: none; background-color: transparent; }"
        )

        self.chart_widget = QWidget()
        self.chart_widget.setStyleSheet("background-color: transparent;")
        self.chart_layout = QVBoxLayout(self.chart_widget)
        self.chart_layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.chart_layout.setSpacing(12)
        self.chart_layout.setContentsMargins(0, 0, 0, 0)

        self.chart_scroll.setWidget(self.chart_widget)
        center_layout.addWidget(self.chart_scroll)

        layout.addWidget(center_widget, stretch=1)

        # ---------- Правая колонка ----------
        right_widget = QWidget()
        right_widget.setFixedWidth(300)
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        genres_title = QLabel(tr("all_genres"))
        genres_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; margin-bottom: 10px; "
            "border: none;"
        )
        right_layout.addWidget(genres_title)

        self.stats_scroll = QScrollArea()
        self.stats_scroll.setWidgetResizable(True)
        self.stats_scroll.setStyleSheet(
            "QScrollArea { border: none; background-color: transparent; }"
        )

        self.stats_scroll_widget = QWidget()
        self.stats_scroll_widget.setStyleSheet("background-color: transparent;")
        self.stats_layout = QVBoxLayout(self.stats_scroll_widget)
        self.stats_layout.setAlignment(Qt.AlignTop)
        self.stats_layout.setSpacing(8)
        self.stats_layout.setContentsMargins(0, 0, 0, 0)

        self.stats_scroll.setWidget(self.stats_scroll_widget)
        right_layout.addWidget(self.stats_scroll)

        layout.addWidget(right_widget)

    def _clear(self):
        while self.stats_layout.count():
            item = self.stats_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        while self.chart_layout.count():
            item = self.chart_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    @staticmethod
    def _split_authors(author_str):
        import re
        if not author_str:
            return []
        parts = re.split(r"[,;&]", author_str)
        result = []
        for p in parts:
            name = " ".join(p.strip().split())
            if name:
                result.append(name)
        return result

    def refresh(self, all_books):
        self._clear()
        total_books = len(all_books)
        if total_books == 0:
            self.summary_text.setText(tr("no_data"))
            self.top_text.setText("")
            self.top_authors_text.setText("")
            self.status_text.setText("")
            return

        rated_books = [b for b in all_books if b.rating]
        avg_rating = (
            sum(b.rating for b in rated_books) / len(rated_books)
            if rated_books else 0
        )

        # ---------- Жанры ----------
        genre_counts = {}
        for book in all_books:
            for genre in book.genre:
                g_clean = genre.strip()
                if g_clean:
                    genre_counts[g_clean] = genre_counts.get(g_clean, 0) + 1

        top_genre = (
            max(genre_counts.items(), key=lambda x: x[1])
            if genre_counts else ("—", 0)
        )

        # ---------- Статусы ----------
        status_counts = {"Прочитано": 0, "Читаю": 0, "Хочу": 0}
        for book in all_books:
            if book.status in status_counts:
                status_counts[book.status] += 1

        summary = (
            tr("total_books", total_books)
            + tr("avg_rating", avg_rating)
            + tr("top_genre", top_genre[0], top_genre[1])
        )
        self.summary_text.setText(summary)

        # ---------- Топ книг по оценкам ----------
        top_books = sorted(
            [b for b in all_books if b.rating and b.rating >= 4],
            key=lambda b: (-b.rating, b.title.lower())
        )[:5]

        if top_books:
            top_text = ""
            for b in top_books:
                stars = "★" * b.rating + "☆" * (5 - b.rating)
                top_text += (
                    f"{stars} <b>{b.title}</b><br>"
                    f"<span style='color:gray; font-size:12px;'>"
                    f"{b.author}</span><br><br>"
                )
            self.top_text.setText(top_text)
        else:
            self.top_text.setText(tr("no_top"))

        # ---------- Топ 5 любимых авторов ----------
        author_counts = {}
        author_display = {}
        for book in all_books:
            for raw in self._split_authors(book.author):
                key = " ".join(raw.lower().split())
                if not key:
                    continue
                author_counts[key] = author_counts.get(key, 0) + 1
                if key not in author_display:
                    author_display[key] = raw

        top_authors = sorted(
            author_counts.items(),
            key=lambda x: (-x[1], author_display[x[0]].lower())
        )[:5]

        if top_authors:
            authors_text = ""
            for key, count in top_authors:
                name = author_display[key]
                authors_text += (
                    f"📚 <b>{name}</b> — <span style='color:gray;'>"
                    f"{count} {tr('book_s_short')}</span><br>"
                )
            self.top_authors_text.setText(authors_text)
        else:
            self.top_authors_text.setText(tr("no_top"))

        # ---------- Статус чтения ----------
        status_text = (
            f"✅ {tr('read')}: <b>{status_counts['Прочитано']}</b><br>"
            f"📖 {tr('reading')}: <b>{status_counts['Читаю']}</b><br>"
            f"📚 {tr('want')}: <b>{status_counts['Хочу']}</b>"
        )
        self.status_text.setText(status_text)

        # ---------- Схема жанров ----------
        sorted_genres_chart = sorted(
            genre_counts.items(), key=lambda x: (-x[1], x[0].lower())
        )
        colors = [
            "#5C6BC0", "#26A69A", "#FFA726", "#EF5350",
            "#AB47BC", "#42A5F5", "#8D6E63", "#9CCC65"
        ]
        max_count = max(1, sorted_genres_chart[0][1]) if sorted_genres_chart else 1

        for i, (genre, count) in enumerate(sorted_genres_chart):
            row_widget = QWidget()
            row_widget.setStyleSheet("border: none;")
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(15)
            # FIX: убираем симметричные stretch — центрируем строку целиком
            row_layout.addStretch()

            name_lbl = QLabel(genre)
            name_lbl.setFixedWidth(250)
            name_lbl.setStyleSheet("font-size: 13px; border: none;")
            name_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            row_layout.addWidget(name_lbl)

            bar_width = int((count / max_count) * 200)
            bar_container = QWidget()
            bar_container.setFixedSize(max(bar_width, 10), 20)
            bar_layout = QHBoxLayout(bar_container)
            bar_layout.setContentsMargins(0, 0, 0, 0)
            bar = QFrame()
            bar.setFixedHeight(20)
            bar.setStyleSheet(
                f"background-color: {colors[i % len(colors)]}; "
                "border-radius: 4px; border: none;"
            )
            bar_layout.addWidget(bar)
            row_layout.addWidget(bar_container)

            count_lbl = QLabel(str(count))
            count_lbl.setFixedWidth(30)
            count_lbl.setStyleSheet(
                "font-size: 13px; font-weight: bold; color: gray; border: none;"
            )
            count_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            row_layout.addWidget(count_lbl)
            row_layout.addStretch()
            self.chart_layout.addWidget(row_widget)

        # ---------- Правый список жанров ----------
        sorted_genres_list = sorted(
            genre_counts.items(), key=lambda x: x[0].lower()
        )
        for genre, count in sorted_genres_list:
            item_widget = QWidget()
            item_widget.setStyleSheet("border: none;")
            item_layout = QHBoxLayout(item_widget)
            item_layout.setContentsMargins(0, 0, 0, 0)
            name_lbl = QLabel(genre)
            name_lbl.setStyleSheet("font-size: 14px; border: none;")
            count_lbl = QLabel(f"({count})")
            count_lbl.setStyleSheet(
                "font-size: 14px; color: gray; border: none;"
            )
            item_layout.addWidget(name_lbl)
            item_layout.addWidget(count_lbl)
            item_layout.addStretch()
            self.stats_layout.addWidget(item_widget)