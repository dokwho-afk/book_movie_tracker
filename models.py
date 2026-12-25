import re

from i18n import tr

VALID_BOOK_STATUSES = ("Прочитано", "Читаю", "Хочу")
VALID_MOVIE_STATUSES = ("Просмотрено", "Смотрю", "Хочу")
DEFAULT_BOOK_STATUS = "Хочу"
DEFAULT_MOVIE_STATUS = "Хочу"

BOOK_STATUS_I18N = {
    "Прочитано": "read",
    "Читаю": "reading",
    "Хочу": "want",
}
MOVIE_STATUS_I18N = {
    "Просмотрено": "watched",
    "Смотрю": "watching",
    "Хочу": "want",
}

MAX_TITLE_LEN = 200
MAX_AUTHOR_LEN = 200
MAX_DIRECTOR_LEN = 200

BOOK_MAX_RATING = 5
MOVIE_MAX_RATING = 10


def normalize_author_key(author):
    if not author:
        return ""
    parts = re.split(r"[,;&]", author)
    names = [" ".join(p.lower().split()) for p in parts if p.strip()]
    return ", ".join(sorted(names))


def split_authors(author_str):
    if not author_str:
        return []
    parts = re.split(r"[,;&]", author_str)
    result = []
    for p in parts:
        name = " ".join(p.strip().split())
        if name:
            result.append(name)
    return result


class MediaItem:
    KIND = "media"
    VALID_STATUSES = ()
    DEFAULT_STATUS = ""
    STATUS_I18N = {}
    PERSON_FIELD = "author"
    PERSON_LABEL_KEY = "author_lbl"
    COVERS_SUBDIR = "covers"
    MAX_RATING = 5

    def __init__(self, title, person, year, genre, rating, plot,
                 cover_path, status=None, order=0):
        self.title = title
        self.year = year
        self.genre = list(genre) if genre else []
        self.rating = rating
        self.plot = plot
        self.cover_path = cover_path
        self.status = status if status in self.VALID_STATUSES else self.DEFAULT_STATUS
        self.order = order
        setattr(self, self.PERSON_FIELD, person)

    @property
    def person(self):
        return getattr(self, self.PERSON_FIELD)

    def to_dict(self):
        return {
            "title": self.title,
            self.PERSON_FIELD: self.person,
            "year": self.year,
            "genre": list(self.genre),
            "rating": self.rating,
            "plot": self.plot,
            "cover_path": self.cover_path,
            "status": self.status,
            "order": self.order,
        }

    @classmethod
    def _parse_genre(cls, raw_genre):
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
        return norm

    @classmethod
    def _parse_rating(cls, raw_rating):
        if raw_rating in (None, "", 0, "0"):
            return None
        try:
            rating = int(raw_rating)
            if not (1 <= rating <= cls.MAX_RATING):
                return None
        except (TypeError, ValueError):
            return None
        return rating

    @classmethod
    def _parse_year(cls, raw):
        try:
            year = int(raw)
        except (TypeError, ValueError):
            year = 0
        return max(0, min(year, 2100))

    @classmethod
    def from_dict(cls, data, fallback_order=0):
        raise NotImplementedError

    def dedup_key(self):
        return (
            " ".join(self.title.lower().split()),
            normalize_author_key(self.person),
        )


class Book(MediaItem):
    KIND = "book"
    VALID_STATUSES = VALID_BOOK_STATUSES
    DEFAULT_STATUS = DEFAULT_BOOK_STATUS
    STATUS_I18N = BOOK_STATUS_I18N
    PERSON_FIELD = "author"
    PERSON_LABEL_KEY = "author_lbl"
    COVERS_SUBDIR = "covers"
    MAX_RATING = BOOK_MAX_RATING

    def __init__(self, title, author, year, genre, rating, plot,
                 cover_path, status=DEFAULT_BOOK_STATUS, order=0):
        super().__init__(title, author, year, genre, rating, plot,
                         cover_path, status, order)

    @classmethod
    def from_dict(cls, data, fallback_order=0):
        status = data.get("status", cls.DEFAULT_STATUS)
        if status not in cls.VALID_STATUSES:
            status = cls.DEFAULT_STATUS
        try:
            order = int(data.get("order", fallback_order))
        except (TypeError, ValueError):
            order = fallback_order
        title = str(data.get("title", "")).strip() or tr("untitled")
        author = str(data.get("author", "")).strip() or tr("unknown_person")
        return cls(
            title=title,
            author=author,
            year=cls._parse_year(data.get("year", 0)),
            genre=cls._parse_genre(data.get("genre", [])),
            rating=cls._parse_rating(data.get("rating", None)),
            plot=data.get("plot", "") or "",
            cover_path=data.get("cover_path", "") or "",
            status=status,
            order=order,
        )


class Movie(MediaItem):
    KIND = "movie"
    VALID_STATUSES = VALID_MOVIE_STATUSES
    DEFAULT_STATUS = DEFAULT_MOVIE_STATUS
    STATUS_I18N = MOVIE_STATUS_I18N
    PERSON_FIELD = "director"
    PERSON_LABEL_KEY = "director_lbl"
    COVERS_SUBDIR = "movie_covers"
    MAX_RATING = MOVIE_MAX_RATING

    def __init__(self, title, director, year, genre, rating, plot,
                 cover_path, status=DEFAULT_MOVIE_STATUS, order=0,
                 duration=0):
        super().__init__(title, director, year, genre, rating, plot,
                         cover_path, status, order)
        self.duration = int(duration) if duration else 0

    def to_dict(self):
        d = super().to_dict()
        d["duration"] = self.duration
        return d

    @classmethod
    def from_dict(cls, data, fallback_order=0):
        status = data.get("status", cls.DEFAULT_STATUS)
        if status not in cls.VALID_STATUSES:
            status = cls.DEFAULT_STATUS
        try:
            order = int(data.get("order", fallback_order))
        except (TypeError, ValueError):
            order = fallback_order
        try:
            duration = int(data.get("duration", 0))
            if duration < 0:
                duration = 0
        except (TypeError, ValueError):
            duration = 0
        title = str(data.get("title", "")).strip() or tr("untitled")
        director = str(data.get("director", "")).strip() or tr("unknown_person")
        return cls(
            title=title,
            director=director,
            year=cls._parse_year(data.get("year", 0)),
            genre=cls._parse_genre(data.get("genre", [])),
            rating=cls._parse_rating(data.get("rating", None)),
            plot=data.get("plot", "") or "",
            cover_path=data.get("cover_path", "") or "",
            status=status,
            order=order,
            duration=duration,
        )


def status_display_key(status, cls=Book):
    return cls.STATUS_I18N.get(status, "want")