import json
import logging
import os
import sys

from models import Book, Movie

logger = logging.getLogger(__name__)


def get_base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


BASE_DIR = get_base_dir()


def get_covers_dir(subdir="covers"):
    return os.path.join(BASE_DIR, subdir)


class Storage:
    def __init__(self, filename="books.json", model_cls=Book):
        self.model_cls = model_cls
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
            logger.warning("Файл %s не содержит список (ожидался list)", self.filename)
            return []
        items = []
        skipped = 0
        for i, item in enumerate(data):
            if not isinstance(item, dict):
                skipped += 1
                continue
            clean_item = {str(k).strip(): v for k, v in item.items()}
            if not clean_item.get("title") or not clean_item.get(self.model_cls.PERSON_FIELD):
                skipped += 1
                continue
            try:
                items.append(self.model_cls.from_dict(clean_item, fallback_order=i))
            except Exception as e:
                logger.warning("Запись #%d пропущена: %s", i, e)
                skipped += 1
        if skipped:
            logger.info("Пропущено некорректных записей: %d", skipped)
        return items

    def save_books(self, items):
        tmp_filename = self.filename + ".tmp"
        try:
            data_to_save = [it.to_dict() for it in items]
            with open(tmp_filename, "w", encoding="utf-8") as f:
                json.dump(data_to_save, f, ensure_ascii=False, indent=4)
            os.replace(tmp_filename, self.filename)
            return True
        except OSError as e:
            logger.error("Ошибка сохранения %s: %s", self.filename, e)
            if os.path.exists(tmp_filename):
                try:
                    os.remove(tmp_filename)
                except OSError:
                    pass
            return False