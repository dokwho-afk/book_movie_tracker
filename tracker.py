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
SUPPORTED_COVER_EXTS = (".jpg", ".jpeg", ".png", ".webp")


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
        except OSError as e:
            logger.warning("Не удалось удалить обложку %s: %s", abs_path, e)

    def cleanup_orphan_covers(self):
        covers_dir = get_covers_dir(self.COVERS_SUBDIR)
        if not os.path.isdir(covers_dir):
            return
        referenced = self._referenced_covers()
        for name in os.listdir(covers_dir):
            path = os.path.abspath(os.path.join(covers_dir, name))
            if not os.path.isfile(path):
                continue
            if path in referenced:
                continue
            try:
                os.remove(path)
            except OSError as e:
                logger.warning("Не удалось удалить сироту %s: %s", path, e)

    def _build_digest_index(self):
        index = {}
        covers_dir = get_covers_dir(self.COVERS_SUBDIR)
        if os.path.isdir(covers_dir):
            for name in os.listdir(covers_dir):
                path = os.path.join(covers_dir, name)
                if os.path.isfile(path):
                    digest = _file_digest(path)
                    if digest:
                        index.setdefault(digest, name)
        self._cover_digest_index = index

    def copy_cover_into_covers(self, source_path, title=""):
        if not source_path or not os.path.isfile(source_path):
            return ""
        ext = os.path.splitext(source_path)[1].lower()
        if ext not in SUPPORTED_COVER_EXTS:
            return ""
        try:
            if os.path.getsize(source_path) > MAX_COVER_BYTES:
                return ""
        except OSError:
            return ""
        digest = _file_digest(source_path)
        if digest is None:
            return ""
        if self._cover_digest_index is None:
            self._build_digest_index()
        existing = self._cover_digest_index.get(digest)
        if existing:
            rel = f"{self.COVERS_SUBDIR}/{existing}"
            return rel
        base = "".join(ch for ch in (title or "cover") if ch.isalnum() or ch in " _-").strip() or "cover"
        base = base[:60]
        filename = f"{base}_{uuid.uuid4().hex[:8]}{ext}"
        dest_dir = get_covers_dir(self.COVERS_SUBDIR)
        os.makedirs(dest_dir, exist_ok=True)
        dest_path = os.path.join(dest_dir, filename)
        try:
            shutil.copyfile(source_path, dest_path)
        except OSError as e:
            logger.error("Не удалось скопировать обложку: %s", e)
            return ""
        self._cover_digest_index[digest] = filename
        return f"{self.COVERS_SUBDIR}/{filename}"

    def get_all_books(self):
        return list(self.books)

    def _save(self):
        return self.storage.save_books(self.books)

    def add_book(self, title, person, year, genre, rating, plot,
                 cover_path, status=None, duration=None):
        if not title or not person:
            return None
        if len(title) > MAX_TITLE_LEN or len(person) > self.MAX_PERSON_LEN:
            return None
        max_r = self.MODEL_CLS.MAX_RATING
        if rating is not None and not (1 <= rating <= max_r):
            return None
        order = max((b.order for b in self.books), default=0) + 1
        if self.MODEL_CLS is Movie:
            item = self.MODEL_CLS(
                title, person, year, genre, rating, plot,
                cover_path, status, order, duration=duration or 0
            )
        else:
            item = self.MODEL_CLS(
                title, person, year, genre, rating, plot,
                cover_path, status, order
            )
        self.books.append(item)
        if not self._save():
            self.books.pop()
            return None
        return item

    def update_book(self, item, title, person, year, genre, rating, plot,
                    cover_path, status, delete_old_cover=True, duration=None):
        if not title or not person:
            return False
        if len(title) > MAX_TITLE_LEN or len(person) > self.MAX_PERSON_LEN:
            return False
        max_r = self.MODEL_CLS.MAX_RATING
        if rating is not None and not (1 <= rating <= max_r):
            return False
        old_cover = item.cover_path
        item.title = title
        setattr(item, self.MODEL_CLS.PERSON_FIELD, person)
        item.year = year
        item.genre = list(genre) if genre else []
        item.rating = rating
        item.plot = plot
        item.cover_path = cover_path
        item.status = status
        if self.MODEL_CLS is Movie and duration is not None:
            item.duration = duration
        if not self._save():
            return False
        if delete_old_cover and old_cover and old_cover != cover_path:
            self._delete_cover_file(old_cover)
        return True

    def remove_book(self, item):
        if item not in self.books:
            return False
        self.books.remove(item)
        if not self._save():
            self.books.append(item)
            return False
        self._delete_cover_file(item.cover_path)
        return True

    def export_to(self, filename):
        try:
            data = [b.to_dict() for b in self.books]
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            return True
        except OSError as e:
            logger.error("Ошибка экспорта: %s", e)
            return False

    def import_from(self, filename):
        result = ImportResult()
        if not os.path.isfile(filename):
            result.errors = 1
            return result
        try:
            with open(filename, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            logger.error("Ошибка чтения импорта: %s", e)
            result.errors = 1
            return result
        if not isinstance(data, list):
            result.errors = 1
            return result
        existing = {b.dedup_key() for b in self.books}
        max_order = max((b.order for b in self.books), default=0)
        for raw in data:
            if not isinstance(raw, dict):
                result.errors += 1
                continue
            try:
                item = self.MODEL_CLS.from_dict(raw, fallback_order=max_order + 1)
            except Exception as e:
                logger.warning("Импорт: запись пропущена: %s", e)
                result.errors += 1
                continue
            key = item.dedup_key()
            if key in existing:
                result.duplicates += 1
                continue
            max_order += 1
            item.order = max_order
            if item.cover_path:
                cp = item.cover_path.replace("\\", "/")
                abs_p = self._abs_cover_path(cp)
                if not os.path.isfile(abs_p):
                    name = os.path.basename(cp)
                    alt = os.path.join(get_covers_dir(self.COVERS_SUBDIR), name)
                    if os.path.isfile(alt):
                        item.cover_path = f"{self.COVERS_SUBDIR}/{name}"
                    else:
                        result.missing_covers += 1
            self.books.append(item)
            existing.add(key)
            result.added += 1
        if result.added:
            if not self._save():
                result.errors += 1
        return result


class BookTracker(BaseTracker):
    MODEL_CLS = Book
    COVERS_SUBDIR = "covers"
    MAX_PERSON_LEN = MAX_AUTHOR_LEN


class MovieTracker(BaseTracker):
    MODEL_CLS = Movie
    COVERS_SUBDIR = "movie_covers"
    MAX_PERSON_LEN = MAX_DIRECTOR_LEN