import json
import logging
import os
import sys

from models import Book

logger = logging.getLogger(__name__)


def get_base_dir():
    """
    Базовая директория приложения.
    В exe (PyInstaller) — папка, где лежит BookTracker.exe.
    В исходниках — папка со скриптами.
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = get_base_dir()


def get_covers_dir():
    """Папка обложек рядом с exe/скриптами."""
    path = os.path.join(BASE_DIR, "covers")
    os.makedirs(path, exist_ok=True)
    return path


class Storage:
    def __init__(self, filename="books.json"):
        if not os.path.isabs(filename):
            self.filename = os.path.join(BASE_DIR, filename)
        else:
            self.filename = filename

    def load_books(self):
        if not os.path.exists(self.filename):
            return []

        try:
            with open(self.filename, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError, ValueError, OSError) as e:
            logger.warning("Не удалось прочитать %s: %s", self.filename, e)
            return []

        if not isinstance(data, list):
            logger.warning("Файл %s не содержит список книг (ожидался list)", self.filename)
            return []

        books = []
        skipped = 0
        for i, item in enumerate(data):
            if not isinstance(item, dict):
                skipped += 1
                continue

            if not item.get("title") or not item.get("author"):
                skipped += 1
                continue

            try:
                books.append(Book.from_dict(item, fallback_order=i))
            except Exception as e:
                logger.warning("Запись #%d пропущена из-за ошибки парсинга: %s", i, e)
                skipped += 1

        if skipped:
            logger.info("При загрузке пропущено некорректных записей: %d", skipped)

        return books

    def save_books(self, books):
        tmp_filename = self.filename + ".tmp"
        try:
            data_to_save = [book.to_dict() for book in books]
            with open(tmp_filename, "w", encoding="utf-8") as f:
                json.dump(data_to_save, f, ensure_ascii=False, indent=4)
            os.replace(tmp_filename, self.filename)
            return True
        except OSError as e:
            logger.error("Критическая ошибка сохранения %s: %s", self.filename, e)
            if os.path.exists(tmp_filename):
                try:
                    os.remove(tmp_filename)
                except OSError:
                    pass
            return False
