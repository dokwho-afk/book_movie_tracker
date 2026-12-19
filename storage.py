import json
import logging
import os
import sys
from models import Book

logger = logging.getLogger(__name__)


def get_base_dir():
    """Возвращает базовую директорию приложения (работает и из exe, и из скрипта)."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    else:
        return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = get_base_dir()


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
            logger.warning("Файл %s не содержит список книг", self.filename)
            return []

        books = []
        skipped = 0
        for i, item in enumerate(data):
            if not isinstance(item, dict):
                skipped += 1
                continue
            # Очищаем ключи от случайных пробелов (частая проблема при ручном редактировании)
            clean_item = {k.strip(): v for k, v in item.items()}
            if not clean_item.get("title") or not clean_item.get("author"):
                skipped += 1
                continue
            try:
                books.append(Book.from_dict(clean_item, fallback_order=i))
            except Exception as e:
                logger.warning("Запись #%d пропущена: %s", i, e)
                skipped += 1
        
        if skipped:
            logger.info("Пропущено записей при загрузке: %d", skipped)
        return books

    def save_books(self, books):
        tmp_filename = self.filename + ".tmp"
        try:
            with open(tmp_filename, "w", encoding="utf-8") as f:
                json.dump([book.to_dict() for book in books], f,
                          ensure_ascii=False, indent=4)
            os.replace(tmp_filename, self.filename)
            return True
        except OSError as e:
            logger.warning("Не удалось сохранить %s: %s", self.filename, e)
            if os.path.exists(tmp_filename):
                try:
                    os.remove(tmp_filename)
                except OSError:
                    pass
            return False
