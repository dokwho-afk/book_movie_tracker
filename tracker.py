import hashlib
import json
import logging
import os
import shutil
import uuid

from storage import BASE_DIR, Storage, get_covers_dir
from models import (
    Book, Movie,
    MAX_TITLE_LEN, MAX_AUTHOR_LEN, MAX_DIRECTOR_LEN,
)

logger = logging.getLogger(__name__)
MAX_COVER_BYTES = 5 * 1024 * 1024
SUPPORTED_COVER_EXTS = (".jpg", ".jpeg", ".png")


def _file_digest(path, chunk_size=65536):
    h = hashlib.sha1()
    try:
        with open(path, "rb") as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                h.update(chunk)
    except OSError:
        return None
    return h.hexdigest()


class ImportResult:
    def __init__(self, added=0, duplicates=0, errors=0, missing_covers=0):
        self.added = added
        self.duplicates = duplicates
        self.errors = errors
        self.missing_covers = missing_covers

    def __iter__(self):
        return iter((self.added, self.duplicates, self.errors, self.missing_covers))

    def __len__(self):
        return 4

    def __getitem__(self, idx):
        return (self.added, self.duplicates, self.errors, self.missing_covers)[idx]

    def __repr__(self):
        return (f"ImportResult(added={self.added}, duplicates={self.duplicates}, "
                f"errors={self.errors}, missing_covers={self.missing_covers})")


class BaseTracker:
    MODEL_CLS = Book
    COVERS_SUBDIR = "covers"
    MAX_PERSON_LEN = MAX_AUTHOR_LEN

    def __init__(self, storage=None):
        self.storage = storage or Storage(
            filename="books.json" if self.MODEL_CLS is Book else "movies.json",
            model_cls=self.MODEL_CLS,
        )
        self.COVERS_DIR = get_covers_dir(self.COVERS_SUBDIR)
        self.books = self.storage.load_books()
        self._cover_digest_index = None

    def _abs_cover_path(self, rel_path):
        if not rel_path:
            return ""
        rel_path = str(rel_path).strip().replace("\\", "/")
        if os.path.isabs(rel_path):
            return os.path.abspath(rel_path)
        return os.path.abspath(os.path.join(BASE_DIR, rel_path))

    def _referenced_covers(self):
        return {self._abs_cover_path(b.cover_path) for b in self.books if b.cover_path}

    def _delete_cover_file(self, rel_path, force=False):
        if not rel_path:
            return
        abs_path = self._abs_cover_path(rel_path)
        if not abs_path or not os.path.isfile(abs_path):
            return
        if not force and abs_path in self._referenced_covers():
            return
        try:
            os.remove(abs_path)
            self._cover_digest_index = None
        except OSError as e:
            logger.warning("Не удалось удалить обложку %s: %s", abs_path, e)

    def _build_cover_digest_index(self):
        index = {}
        if not os.path.isdir(self.COVERS_DIR):
            self._cover_digest_index = index
            return index
        for fn in os.listdir(self.COVERS_DIR):
            if os.path.splitext(fn)[1].lower() not in SUPPORTED_COVER_EXTS:
                continue
            abs_path = os.path.join(self.COVERS_DIR, fn)
            if not os.path.isfile(abs_path):
                continue
            digest = _file_digest(abs_path)
            if digest and digest not in index:
                index[digest] = f"{self.COVERS_SUBDIR}/{fn}"
        self._cover_digest_index = index
        return index

    def _ensure_digest_index(self):
        if self._cover_digest_index is None:
            self._build_cover_digest_index()
        return self._cover_digest_index

    def _find_existing_cover_by_digest(self, source_path):
        digest = _file_digest(source_path)
        if not digest:
            return ""
        index = self._ensure_digest_index()
        return index.get(digest, "")

    def copy_cover_into_covers(self, source_cover, title):
        if not (source_cover and os.path.isfile(source_cover)):
            return ""
        ext = os.path.splitext(source_cover)[1].lower()
        if ext not in SUPPORTED_COVER_EXTS:
            return ""
        try:
            size = os.path.getsize(source_cover)
        except OSError:
            return ""
        if size > MAX_COVER_BYTES:
            return ""
        existing = self._find_existing_cover_by_digest(source_cover)
        if existing:
            return existing
        safe_title = "".join(
            c for c in title if c.isalnum() or c in (" ", "_")
        ).rstrip().replace(" ", "_")[:30] or "cover"
        new_filename = f"{safe_title}_{uuid.uuid4().hex[:12]}{ext}"
        final_abs_path = os.path.join(self.COVERS_DIR, new_filename)
        os.makedirs(self.COVERS_DIR, exist_ok=True)
        try:
            shutil.copy2(source_cover, final_abs_path)
        except OSError as e:
            logger.warning("Не удалось скопировать обложку: %s", e)
            return ""
        rel_path = f"{self.COVERS_SUBDIR}/{new_filename}"
        digest = _file_digest(final_abs_path)
        if digest:
            if self._cover_digest_index is None:
                self._cover_digest_index = {}
            self._cover_digest_index[digest] = rel_path
        return rel_path

    def cleanup_orphan_covers(self):
        if not os.path.isdir(self.COVERS_DIR):
            return 0
        referenced = self._referenced_covers()
        removed = 0
        for fn in os.listdir(self.COVERS_DIR):
            if os.path.splitext(fn)[1].lower() not in SUPPORTED_COVER_EXTS:
                continue
            abs_path = os.path.join(self.COVERS_DIR, fn)
            if not os.path.isfile(abs_path):
                continue
            if abs_path in referenced:
                continue
            try:
                os.remove(abs_path)
                removed += 1
            except OSError as e:
                logger.warning("Не удалось удалить осиротевшую обложку %s: %s", abs_path, e)
        if removed:
            self._cover_digest_index = None
        return removed

    def _next_order(self):
        if not self.books:
            return 1
        return max((b.order for b in self.books), default=0) + 1

    def _renumber_orders(self):
        ordered = sorted(self.books, key=lambda b: (b.order, b.title.lower()))
        for i, b in enumerate(ordered, start=1):
            b.order = i
        return ordered

    def _validate_lengths(self, title, person):
        if len(title) > MAX_TITLE_LEN or len(person) > self.MAX_PERSON_LEN:
            return False
        return True

    def add_book(self, title, person, year, genre, rating, plot, cover_path, status, **extra):
        title = (title or "").strip()
        person = (person or "").strip()
        if not title or not person:
            return None
        if not self._validate_lengths(title, person):
            return None
        if rating is not None and not (1 <= int(rating) <= self.MODEL_CLS.MAX_RATING):
            return None
        kwargs = dict(extra)
        new_item = self.MODEL_CLS(
            title, person, year, genre, rating, plot,
            cover_path, status, order=self._next_order(), **kwargs
        )
        self.books.append(new_item)
        if not self.storage.save_books(self.books):
            self.books.remove(new_item)
            self._delete_cover_file(cover_path, force=False)
            return None
        return new_item

    def update_book(self, item, title, person, year, genre, rating, plot,
                    cover_path, status, delete_old_cover=True, **extra):
        title = (title or "").strip()
        person = (person or "").strip()
        if not title or not person:
            return False
        if not self._validate_lengths(title, person):
            return False
        if rating is not None and not (1 <= int(rating) <= item.MAX_RATING):
            return False
        old_state = {
            "title": item.title,
            "person": item.person,
            "year": item.year,
            "genre": list(item.genre),
            "rating": item.rating,
            "plot": item.plot,
            "cover_path": item.cover_path,
            "status": item.status,
        }
        if isinstance(item, Movie):
            old_state["duration"] = item.duration
        item.title = title
        setattr(item, item.PERSON_FIELD, person)
        item.year = year
        item.genre = list(genre) if genre else []
        item.rating = rating
        item.plot = plot
        item.cover_path = cover_path
        item.status = status if status in item.VALID_STATUSES else item.DEFAULT_STATUS
        if isinstance(item, Movie) and "duration" in extra:
            item.duration = int(extra["duration"] or 0)
        if not self.storage.save_books(self.books):
            for k, v in old_state.items():
                if k == "person":
                    setattr(item, item.PERSON_FIELD, v)
                else:
                    setattr(item, k, v)
            return False
        old_cover = old_state["cover_path"]
        if delete_old_cover and old_cover and old_cover != cover_path:
            self._delete_cover_file(old_cover, force=False)
        return True

    def remove_book(self, item):
        if item not in self.books:
            return False
        old_cover = item.cover_path
        self.books.remove(item)
        self._renumber_orders()
        if not self.storage.save_books(self.books):
            self.books.append(item)
            self._renumber_orders()
            return False
        if old_cover:
            self._delete_cover_file(old_cover, force=False)
        return True

    def get_all_books(self):
        return list(self.books)

    def export_to(self, filename):
        try:
            with open(filename, "w", encoding="utf-8") as f:
                json.dump([b.to_dict() for b in self.books], f,
                          ensure_ascii=False, indent=4)
            return True
        except OSError as e:
            logger.warning("Экспорт не удался: %s", e)
            return False

    def _find_cover_fuzzy(self, rel_path, import_dir):
        if not rel_path:
            return ""
        basename = os.path.basename(rel_path)
        stem = os.path.splitext(basename)[0]
        parts = stem.rsplit("_", 1)
        title_part = parts[0] if len(parts) == 2 else stem
        candidates = []
        if os.path.isabs(rel_path):
            candidates.append(rel_path)
        else:
            candidates.append(os.path.join(import_dir, rel_path))
            candidates.append(os.path.join(BASE_DIR, rel_path))
        for c in candidates:
            if os.path.isfile(c):
                return c
        if os.path.isdir(self.COVERS_DIR):
            for fn in os.listdir(self.COVERS_DIR):
                if (fn.startswith(title_part)
                        and os.path.splitext(fn)[1].lower() in SUPPORTED_COVER_EXTS):
                    return os.path.join(self.COVERS_DIR, fn)
        if os.path.isdir(import_dir):
            for fn in os.listdir(import_dir):
                if (fn.startswith(title_part)
                        and os.path.splitext(fn)[1].lower() in SUPPORTED_COVER_EXTS):
                    return os.path.join(import_dir, fn)
        return ""

    def import_from(self, filename) -> ImportResult:
        try:
            with open(filename, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError, ValueError) as e:
            logger.warning("Импорт не удался: %s", e)
            return ImportResult(errors=1)
        if not isinstance(data, list):
            return ImportResult(errors=1)
        import_dir = os.path.dirname(os.path.abspath(filename))
        existing = {b.dedup_key() for b in self.books}
        self._build_cover_digest_index()
        added_items = []
        copied_covers = []
        duplicates = 0
        errors = 0
        missing_covers = 0
        for item in data:
            if not isinstance(item, dict):
                errors += 1
                continue
            clean_item = {k.strip(): v for k, v in item.items()}
            if not clean_item.get("title") or not clean_item.get(self.MODEL_CLS.PERSON_FIELD):
                errors += 1
                continue
            obj = self.MODEL_CLS.from_dict(clean_item, fallback_order=0)
            key = obj.dedup_key()
            if key in existing:
                duplicates += 1
                continue
            src = self._find_cover_fuzzy(obj.cover_path, import_dir)
            if src:
                new_rel = self.copy_cover_into_covers(src, obj.title)
                if new_rel:
                    obj.cover_path = new_rel
                    abs_new = self._abs_cover_path(new_rel)
                    if abs_new not in {self._abs_cover_path(c) for c in copied_covers}:
                        copied_covers.append(new_rel)
                else:
                    missing_covers += 1
            elif obj.cover_path:
                missing_covers += 1
            obj.order = 0
            added_items.append(obj)
            existing.add(key)
        if not added_items:
            return ImportResult(0, duplicates, errors, missing_covers)
        next_order = self._next_order()
        for i, b in enumerate(added_items):
            b.order = next_order + i
        self.books.extend(added_items)
        if not self.storage.save_books(self.books):
            for b in added_items:
                if b in self.books:
                    self.books.remove(b)
            for c in copied_covers:
                self._delete_cover_file(c, force=False)
            return ImportResult(0, duplicates, errors + 1, missing_covers)
        return ImportResult(len(added_items), duplicates, errors, missing_covers)


class BookTracker(BaseTracker):
    MODEL_CLS = Book
    COVERS_SUBDIR = "covers"
    MAX_PERSON_LEN = MAX_AUTHOR_LEN

    def __init__(self, storage=None):
        super().__init__(storage or Storage("books.json", Book))


class MovieTracker(BaseTracker):
    MODEL_CLS = Movie
    COVERS_SUBDIR = "movie_covers"
    MAX_PERSON_LEN = MAX_DIRECTOR_LEN

    def __init__(self, storage=None):
        super().__init__(storage or Storage("movies.json", Movie))

    def add_book(self, title, director, year, genre, rating, plot,
                 cover_path, status, duration=0):
        return super().add_book(
            title, director, year, genre, rating, plot,
            cover_path, status, duration=duration
        )

    def update_book(self, item, title, director, year, genre, rating, plot,
                    cover_path, status, delete_old_cover=True, duration=0):
        return super().update_book(
            item, title, director, year, genre, rating, plot,
            cover_path, status, delete_old_cover=delete_old_cover,
            duration=duration
        )


Tracker = BookTracker