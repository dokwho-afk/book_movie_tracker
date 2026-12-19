import json
import logging
import os
import sys

from models import Book

logger = logging.getLogger(__name__)


def get_base_dir():
    """
    Возвращает базовую директорию приложения.
    Работает корректно как при запуске скрипта, так и из PyInstaller exe.
    """
    if getattr(sys, 'frozen', False):
        # Если приложение запущено как скомпилированный exe
        return os.path.dirname(sys.executable)
    else:
        # Если приложение запущено как обычный Python скрипт
        return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = get_base_dir()


def get_covers_dir():
    """
    Возвращает абсолютный путь к папке covers рядом с exe/скриптом.
    Используется gui.py и tracker.py для единообразного определения папки обложек.
    """
    return os.path.join(BASE_DIR, "covers")


class Storage:
    def __init__(self, filename="books.json"):
        # Если передан относительный путь, делаем его абсолютным относительно BASE_DIR
        if not os.path.isabs(filename):
            self.filename = os.path.join(BASE_DIR, filename)
        else:
            self.filename = filename

    def load_books(self):
        """Загружает список книг из JSON файла."""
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

            # Очищаем ключи от случайных пробелов (частая проблема при ручном редактировании)
            clean_item = {str(k).strip(): v for k, v in item.items()}

            # Пропускаем записи без обязательных полей
            if not clean_item.get("title") or not clean_item.get("author"):
                skipped += 1
                continue

            try:
                books.append(Book.from_dict(clean_item, fallback_order=i))
            except Exception as e:
                logger.warning("Запись #%d пропущена из-за ошибки парсинга: %s", i, e)
                skipped += 1

        if skipped:
            logger.info("При загрузке пропущено некорректных записей: %d", skipped)

        return books

    def save_books(self, books):
        """
        Сохраняет список книг в JSON файл атомарно (через временный файл).
        Возвращает True при успехе, False при ошибке.
        """
        tmp_filename = self.filename + ".tmp"
        try:
            # Сериализация данных
            data_to_save = [book.to_dict() for book in books]

            # Запись во временный файл
            with open(tmp_filename, "w", encoding="utf-8") as f:
                json.dump(data_to_save, f, ensure_ascii=False, indent=4)

            # Атомарная замена основного файла временным
            # os.replace работает даже если целевой файл существует (на Windows тоже)
            os.replace(tmp_filename, self.filename)
            return True

        except OSError as e:
            logger.error("Критическая ошибка сохранения %s: %s", self.filename, e)
            # Попытка очистить временный файл, если он остался
            if os.path.exists(tmp_filename):
                try:
                    os.remove(tmp_filename)
                except OSError:
                    pass
            return False
