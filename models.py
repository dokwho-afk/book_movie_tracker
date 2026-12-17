import re

VALID_STATUSES = ("Прочитано", "Читаю", "Хочу")
DEFAULT_STATUS = "Хочу"

STATUS_I18N_KEYS = {
    "Прочитано": "read",
    "Читаю": "reading",
    "Хочу": "want",
}

MAX_TITLE_LEN = 200
MAX_AUTHOR_LEN = 200


def normalize_author_key(author):
    """Ключ для сравнения дубликатов: регистр, пробелы, порядок соавторов."""
    if not author:
        return ""
    parts = re.split(r"[,;&]", author)
    names = [" ".join(p.lower().split()) for p in parts if p.strip()]
    return ", ".join(sorted(names))


def split_authors(author_str):
    """Разбивает строку авторов на список имён (без сортировки)."""
    if not author_str:
        return []
    parts = re.split(r"[,;&]", author_str)
    result = []
    for p in parts:
        name = " ".join(p.strip().split())
        if name:
            result.append(name)
    return result


class Book:
    def __init__(self, title, author, year, genre, rating, plot,
                 cover_path, status=DEFAULT_STATUS, order=0):
        self.title = title
        self.author = author
        self.year = year
        self.genre = list(genre) if genre else []
        self.rating = rating
        self.plot = plot
        self.cover_path = cover_path
        self.status = status if status in VALID_STATUSES else DEFAULT_STATUS
        self.order = order

    def to_dict(self):
        return {
            "title": self.title,
            "author": self.author,
            "year": self.year,
            "genre": list(self.genre),
            "rating": self.rating,
            "plot": self.plot,
            "cover_path": self.cover_path,
            "status": self.status,
            "order": self.order,
        }

    @classmethod
    def from_dict(cls, data, fallback_order=0):
        raw_genre = data.get("genre", [])
        if isinstance(raw_genre, str):
            genre = [g.strip() for g in raw_genre.split(",") if g.strip()]
        elif isinstance(raw_genre, list):
            genre = [str(g).strip() for g in raw_genre if str(g).strip()]
        else:
            genre = []
        seen = set()
        norm = []
        for g in genre:
            key = g.lower()
            if key not in seen:
                seen.add(key)
                norm.append(g)
        genre = norm

        try:
            year = int(data.get("year", 0))
        except (TypeError, ValueError):
            year = 0
        year = max(0, min(year, 2100))

        raw_rating = data.get("rating", None)
        if raw_rating in (None, "", 0, "0"):
            rating = None
        else:
            try:
                rating = int(raw_rating)
                if not (1 <= rating <= 5):
                    rating = None
            except (TypeError, ValueError):
                rating = None

        status = data.get("status", DEFAULT_STATUS)
        if status not in VALID_STATUSES:
            status = DEFAULT_STATUS

        try:
            order = int(data.get("order", fallback_order))
        except (TypeError, ValueError):
            order = fallback_order

        return cls(
            title=str(data.get("title", "Без названия")).strip() or "Без названия",
            author=str(data.get("author", "Неизвестен")).strip() or "Неизвестен",
            year=year,
            genre=genre,
            rating=rating,
            plot=data.get("plot", "") or "",
            cover_path=data.get("cover_path", "") or "",
            status=status,
            order=order,
        )

    def dedup_key(self):
        return (
            " ".join(self.title.lower().split()),
            normalize_author_key(self.author),
        )


def status_display_key(status):
    return STATUS_I18N_KEYS.get(status, "want")