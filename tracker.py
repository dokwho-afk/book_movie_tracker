import hashlib
import json
import logging
import os
import shutil
import uuid

from models import Book, VALID_STATUSES, DEFAULT_STATUS, MAX_TITLE_LEN, MAX_AUTHOR_LEN
from storage import Storage, BASE_DIR

logger = logging.getLogger(__name__)

MAX_COVER_BYTES = 5 * 1024 * 1024
SUPPORTED_COVER_EXTS = (".jpg", ".jpeg", ".png")
COVERS_DIR = os.path.join(BASE_DIR, "covers")


def _file_digest(path, chunk_size=65536):
    """Быстрый SHA-1 по содержимому файла."""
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
    """Результат импорта: добавлено, дубликатов, ошибок, обложек не найдено."""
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


class Tracker:
    def __init__(self, storage=None):
        self.storage = storage or Storage()
        self.books = self.storage.load_books()
        # Индекс уже существующих обложек: digest -> rel_path
        self._cover_digest_index = None

    # ---------------- обложки ----------------
    @staticmethod
    def _abs_cover_path(rel_path):
        if not rel_path:
            return ""
        if os.path.isabs(rel_path):
            return rel_path
        return os.path.join(BASE_DIR, rel_path)

    def _referenced_covers(self):
        """Множество абсолютных путей обложек, на которые ссылаются книги."""
        return {self._abs_cover_path(b.cover_path) for b in self.books if b.cover_path}

    def _delete_cover_file(self, rel_path, force=False):
        """Удаляет файл обложки. Если force=False — только если на него
        не ссылается ни одна книга."""
        if not rel_path:
            return
        abs_path = self._abs_cover_path(rel_path)
        if not abs_path or not os.path.isfile(abs_path):
            return
        if not force and abs_path in self._referenced_covers():
            return
        try:
            os.remove(abs_path)
            # Сбрасываем индекс digest
            self._cover_digest_index = None
        except OSError as e:
            logger.warning("Не удалось удалить обложку %s: %s", abs_path, e)

    def _build_cover_digest_index(self):
        """Индексирует все файлы в covers/ по SHA-1 содержимого."""
        index = {}
        if not os.path.isdir(COVERS_DIR):
            self._cover_digest_index = index
            return index
        for fn in os.listdir(COVERS_DIR):
            if os.path.splitext(fn)[1].lower() not in SUPPORTED_COVER_EXTS:
                continue
            abs_path = os.path.join(COVERS_DIR, fn)
            if not os.path.isfile(abs_path):
                continue
            digest = _file_digest(abs_path)
            if digest and digest not in index:
                index[digest] = f"covers/{fn}"
        self._cover_digest_index = index
        return index

    def _ensure_digest_index(self):
        if self._cover_digest_index is None:
            self._build_cover_digest_index()
        return self._cover_digest_index

    def _find_existing_cover_by_digest(self, source_path):
        """Если в covers/ уже есть файл с тем же содержимым — вернуть его rel_path."""
        digest = _file_digest(source_path)
        if not digest:
            return ""
        index = self._ensure_digest_index()
        return index.get(digest, "")

    def copy_cover_into_covers(self, source_cover, title):
        """Копирует обложку в covers/.

        Если в covers/ уже есть файл с тем же содержимым — переиспользует его
        и не создаёт дубликат.
        """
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

        # 1) Переиспользуем существующую обложку с тем же содержимым
        existing = self._find_existing_cover_by_digest(source_cover)
        if existing:
            return existing

        # 2) Копируем с уникальным именем
        safe_title = "".join(
            c for c in title if c.isalnum() or c in (" ", "_")
        ).rstrip().replace(" ", "_")[:30] or "cover"
        new_filename = f"{safe_title}_{uuid.uuid4().hex[:12]}{ext}"
        final_abs_path = os.path.join(COVERS_DIR, new_filename)
        os.makedirs(COVERS_DIR, exist_ok=True)
        try:
            shutil.copy2(source_cover, final_abs_path)
        except OSError as e:
            logger.warning("Не удалось скопировать обложку: %s", e)
            return ""
        rel_path = f"covers/{new_filename}"

        # Обновляем индекс digest
        digest = _file_digest(final_abs_path)
        if digest:
            if self._cover_digest_index is None:
                self._cover_digest_index = {}
            self._cover_digest_index[digest] = rel_path
        return rel_path

    # Алиас для обратной совместимости
    _copy_cover_into_covers = copy_cover_into_covers

    def cleanup_orphan_covers(self):
        """Удаляет из covers/ файлы, на которые не ссылается ни одна книга."""
        if not os.path.isdir(COVERS_DIR):
            return 0
        referenced = self._referenced_covers()
        removed = 0
        for fn in os.listdir(COVERS_DIR):
            if os.path.splitext(fn)[1].lower() not in SUPPORTED_COVER_EXTS:
                continue
            abs_path = os.path.join(COVERS_DIR, fn)
            if not os.path.isfile(abs_path):
                continue
            if abs_path in referenced:
                continue
            try:
                os.remove(abs_path)
                removed += 1
            except OSError as e:
                logger.warning("Не удалось удалить осиротевшую обложку %s: %s",
                               abs_path, e)
        if removed:
            self._cover_digest_index = None
        return removed

    # ---------------- вспомогательное ----------------
    def _next_order(self):
        if not self.books:
            return 1
        return max((b.order for b in self.books), default=0) + 1

    def _renumber_orders(self):
        ordered = sorted(self.books, key=lambda b: (b.order, b.title.lower()))
        for i, b in enumerate(ordered, start=1):
            b.order = i
        return ordered

    @staticmethod
    def _validate_lengths(title, author):
        if len(title) > MAX_TITLE_LEN or len(author) > MAX_AUTHOR_LEN:
            return False
        return True

    # ---------------- CRUD ----------------
    def add_book(self, title, author, year, genre, rating, plot,
                 cover_path, status):
        title = (title or "").strip()
        author = (author or "").strip()
        if not title or not author:
            return None
        if not self._validate_lengths(title, author):
            return None

        new_book = Book(title, author, year, genre, rating, plot,
                        cover_path, status, order=self._next_order())
        self.books.append(new_book)
        if not self.storage.save_books(self.books):
            self.books.remove(new_book)
            # Удаляем обложку, только если на неё никто не ссылается
            self._delete_cover_file(cover_path, force=False)
            return None
        return new_book

    def update_book(self, book, title, author, year, genre, rating, plot,
                    cover_path, status, delete_old_cover=True):
        title = (title or "").strip()
        author = (author or "").strip()
        if not title or not author:
            return False
        if not self._validate_lengths(title, author):
            return False

        old_state = (
            book.title, book.author, book.year, list(book.genre),
            book.rating, book.plot, book.cover_path, book.status
        )
        book.title = title
        book.author = author
        book.year = year
        book.genre = list(genre) if genre else []
        book.rating = rating
        book.plot = plot
        book.cover_path = cover_path
        book.status = status if status in VALID_STATUSES else DEFAULT_STATUS
        if not self.storage.save_books(self.books):
            (book.title, book.author, book.year, book.genre,
             book.rating, book.plot, book.cover_path, book.status) = old_state
            return False
        old_cover = old_state[6]
        if delete_old_cover and old_cover and old_cover != cover_path:
            self._delete_cover_file(old_cover, force=False)
        return True

    def remove_book(self, book):
        if book not in self.books:
            return False
        old_cover = book.cover_path
        self.books.remove(book)
        self._renumber_orders()
        if not self.storage.save_books(self.books):
            self.books.append(book)
            self._renumber_orders()
            return False
        # Удаляем обложку, только если на неё не ссылается другая книга
        if old_cover:
            self._delete_cover_file(old_cover, force=False)
        return True

    def get_all_books(self):
        return list(self.books)

    # ---------------- экспорт / импорт ----------------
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

        if os.path.isdir(COVERS_DIR):
            for fn in os.listdir(COVERS_DIR):
                if (fn.startswith(title_part)
                        and os.path.splitext(fn)[1].lower() in SUPPORTED_COVER_EXTS):
                    return os.path.join(COVERS_DIR, fn)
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

        # Свежий индекс digest'ов перед импортом
        self._build_cover_digest_index()

        added_books = []
        copied_covers = []
        duplicates = 0
        errors = 0
        missing_covers = 0

        for item in data:
            if not isinstance(item, dict):
                errors += 1
                continue
            if not item.get("title") or not item.get("author"):
                errors += 1
                continue

            book = Book.from_dict(item, fallback_order=0)
            key = book.dedup_key()
            if key in existing:
                duplicates += 1
                continue

            src = self._find_cover_fuzzy(book.cover_path, import_dir)
            if src:
                new_rel = self.copy_cover_into_covers(src, book.title)
                if new_rel:
                    book.cover_path = new_rel
                    # Если файл реально скопирован (а не переиспользован),
                    # запоминаем для отката
                    abs_new = self._abs_cover_path(new_rel)
                    if abs_new not in {
                        self._abs_cover_path(c) for c in copied_covers
                    }:
                        copied_covers.append(new_rel)
                else:
                    missing_covers += 1
            elif book.cover_path:
                missing_covers += 1

            book.order = 0
            added_books.append(book)
            existing.add(key)

        if not added_books:
            return ImportResult(0, duplicates, errors, missing_covers)

        next_order = self._next_order()
        for i, b in enumerate(added_books):
            b.order = next_order + i

        self.books.extend(added_books)
        if not self.storage.save_books(self.books):
            for b in added_books:
                if b in self.books:
                    self.books.remove(b)
            for c in copied_covers:
                self._delete_cover_file(c, force=False)
            return ImportResult(0, duplicates, errors + 1, missing_covers)

        return ImportResult(len(added_books), duplicates, errors, missing_covers)