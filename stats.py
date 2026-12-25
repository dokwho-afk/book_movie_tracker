from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QScrollArea, QFrame
)
from PySide6.QtCore import Qt

from i18n import tr
from models import Book, Movie


class StatsPage(QWidget):
    def __init__(self, model_cls=Book, parent=None):
        super().__init__(parent)
        self.model_cls = model_cls
        self._build_ui()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(30)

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

        top_persons_key = (
            "top_authors_title"
            if self.model_cls is Book
            else "top_directors_title"
        )
        self.top_persons_title = QLabel(tr(top_persons_key))
        self.top_persons_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; border: none;"
        )
        left_layout.addWidget(self.top_persons_title)

        self.top_persons_text = QLabel()
        self.top_persons_text.setStyleSheet(
            "font-size: 14px; line-height: 1.5; border: none;"
        )
        self.top_persons_text.setWordWrap(True)
        left_layout.addWidget(self.top_persons_text)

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

        center_widget = QWidget()
        center_layout = QVBoxLayout(center_widget)
        center_layout.setContentsMargins(0, 0, 0, 0)

        self.chart_title = QLabel(tr("chart_title"))
        self.chart_title.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        self.chart_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; margin-bottom: 10px; "
            "border: none;"
        )
        center_layout.addWidget(self.chart_title)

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

        right_widget = QWidget()
        right_widget.setFixedWidth(300)
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)

        self.genres_title = QLabel(tr("all_genres"))
        self.genres_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; margin-bottom: 10px; "
            "border: none;"
        )
        right_layout.addWidget(self.genres_title)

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

    def retranslate(self):
        self.summary_title.setText(tr("summary_title"))
        self.top_title.setText(tr("top_title"))
        top_persons_key = (
            "top_authors_title"
            if self.model_cls is Book
            else "top_directors_title"
        )
        self.top_persons_title.setText(tr(top_persons_key))
        self.status_title.setText(tr("status_title"))
        self.chart_title.setText(tr("chart_title"))
        self.genres_title.setText(tr("all_genres"))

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
    def _split_persons(person_str):
        import re
        if not person_str:
            return []
        parts = re.split(r"[,;&]", person_str)
        result = []
        for p in parts:
            name = " ".join(p.strip().split())
            if name:
                result.append(name)
        return result

    def refresh(self, all_items):
        self._clear()
        total = len(all_items)
        if total == 0:
            self.summary_text.setText(tr("no_data"))
            self.top_text.setText("")
            self.top_persons_text.setText("")
            self.status_text.setText("")
            return

        rated = [b for b in all_items if b.rating]
        avg_rating = (
            sum(b.rating for b in rated) / len(rated) if rated else 0
        )

        genre_counts = {}
        for it in all_items:
            for genre in it.genre:
                g = genre.strip()
                if g:
                    genre_counts[g] = genre_counts.get(g, 0) + 1
        top_genre = (
            max(genre_counts.items(), key=lambda x: x[1])
            if genre_counts else ("—", 0)
        )

        status_counts = {s: 0 for s in self.model_cls.VALID_STATUSES}
        for it in all_items:
            if it.status in status_counts:
                status_counts[it.status] += 1

        is_book = self.model_cls is Book
        total_key = "total_books" if is_book else "total_movies"
        avg_key = "avg_rating_book" if is_book else "avg_rating_movie"
        summary = (
            tr(total_key, total)
            + tr(avg_key, avg_rating)
            + tr("top_genre", top_genre[0], top_genre[1])
        )
        self.summary_text.setText(summary)

        threshold = 3 if is_book else 7
        top_items = sorted(
            [b for b in all_items if b.rating and b.rating >= threshold],
            key=lambda b: (-b.rating, b.title.lower())
        )[:5]
        if top_items:
            lines = ""
            for b in top_items:
                if is_book:
                    stars = "★" * b.rating + "☆" * (5 - b.rating)
                else:
                    stars = f"{b.rating}/10"
                lines += (
                    f"{stars} <b>{b.title}</b><br>"
                    f"<span style='color:gray; font-size:12px;'>"
                    f"{b.person}</span><br><br>"
                )
            self.top_text.setText(lines)
        else:
            self.top_text.setText(tr("no_top"))

        person_counts = {}
        person_display = {}
        for it in all_items:
            for raw in self._split_persons(it.person):
                key = " ".join(raw.lower().split())
                if not key:
                    continue
                person_counts[key] = person_counts.get(key, 0) + 1
                if key not in person_display:
                    person_display[key] = raw
        top_persons = sorted(
            person_counts.items(),
            key=lambda x: (-x[1], person_display[x[0]].lower())
        )[:5]
        if top_persons:
            suffix = (
                tr("book_s_short")
                if is_book
                else tr("movie_s_short")
            )
            icon = "📚" if is_book else "🎬"
            lines = ""
            for key, count in top_persons:
                name = person_display[key]
                lines += (
                    f"{icon} <b>{name}</b> — <span style='color:gray;'>"
                    f"{count} {suffix}</span><br>"
                )
            self.top_persons_text.setText(lines)
        else:
            self.top_persons_text.setText(tr("no_top"))

        if is_book:
            status_lines = (
                f"✅ {tr('read')}: <b>{status_counts['Прочитано']}</b><br>"
                f"📖 {tr('reading')}: <b>{status_counts['Читаю']}</b><br>"
                f"📚 {tr('want')}: <b>{status_counts['Хочу']}</b>"
            )
        else:
            status_lines = (
                f"✅ {tr('watched')}: <b>{status_counts['Просмотрено']}</b><br>"
                f"🎬 {tr('watching')}: <b>{status_counts['Смотрю']}</b><br>"
                f"📺 {tr('want')}: <b>{status_counts['Хочу']}</b>"
            )
        self.status_text.setText(status_lines)

        sorted_chart = sorted(
            genre_counts.items(), key=lambda x: (-x[1], x[0].lower())
        )
        colors = [
            "#5C6BC0", "#26A69A", "#FFA726", "#EF5350",
            "#AB47BC", "#42A5F5", "#8D6E63", "#9CCC65"
        ]
        max_count = max(1, sorted_chart[0][1]) if sorted_chart else 1

        for i, (genre, count) in enumerate(sorted_chart):
            row_widget = QWidget()
            row_widget.setStyleSheet("border: none;")
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(15)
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

        for genre, count in sorted(
            genre_counts.items(), key=lambda x: x[0].lower()
        ):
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


class BookStatsPage(StatsPage):
    def __init__(self, parent=None):
        super().__init__(model_cls=Book, parent=parent)


class MovieStatsPage(StatsPage):
    def __init__(self, parent=None):
        super().__init__(model_cls=Movie, parent=parent)