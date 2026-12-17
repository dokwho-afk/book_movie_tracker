import os
import json
import tempfile
import unittest
from models import Book
from storage import Storage
from tracker import Tracker


class TestBookModel(unittest.TestCase):
    def test_from_dict_defaults(self):
        b = Book.from_dict({})
        self.assertEqual(b.title, "Без названия")
        self.assertEqual(b.author, "Неизвестен")
        self.assertEqual(b.year, 0)
        self.assertIsNone(b.rating)
        self.assertEqual(b.status, "Хочу")

    def test_from_dict_clamps(self):
        b = Book.from_dict({
            "title": "T", "author": "A", "year": 9999,
            "rating": 99, "genre": "a, A, b",
            "status": "Непонятно"
        })
        self.assertEqual(b.year, 2100)
        self.assertIsNone(b.rating)
        self.assertEqual(b.genre, ["a", "b"])
        self.assertEqual(b.status, "Хочу")

    def test_rating_zero_is_none(self):
        b = Book.from_dict({"title": "T", "author": "A", "rating": 0})
        self.assertIsNone(b.rating)

    def test_roundtrip(self):
        b = Book("T", "A", 2020, ["X"], 4, "P", "covers/x.jpg", "Читаю")
        d = b.to_dict()
        b2 = Book.from_dict(d)
        self.assertEqual(b2.title, "T")
        self.assertEqual(b2.rating, 4)
        self.assertEqual(b2.status, "Читаю")
        self.assertEqual(b2.genre, ["X"])


class TestStorage(unittest.TestCase):
    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as d:
            fn = os.path.join(d, "books.json")
            s = Storage(fn)
            books = [Book("T", "A", 2020, ["X"], 4, "P", "", "Хочу")]
            self.assertTrue(s.save_books(books))
            loaded = s.load_books()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].title, "T")

    def test_load_corrupt(self):
        with tempfile.TemporaryDirectory() as d:
            fn = os.path.join(d, "books.json")
            with open(fn, "w", encoding="utf-8") as f:
                f.write("{not json")
            s = Storage(fn)
            self.assertEqual(s.load_books(), [])

    def test_skip_invalid_records(self):
        with tempfile.TemporaryDirectory() as d:
            fn = os.path.join(d, "books.json")
            with open(fn, "w", encoding="utf-8") as f:
                json.dump([{"title": "T"}, {"title": "T2", "author": "A2"}], f)
            s = Storage(fn)
            loaded = s.load_books()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].title, "T2")


class TestTracker(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fn = os.path.join(self.tmp.name, "books.json")
        self.tracker = Tracker(storage=Storage(self.fn))

    def tearDown(self):
        self.tmp.cleanup()

    def test_add(self):
        b = self.tracker.add_book("T", "A", 2020, ["X"], 4, "P", "", "Хочу")
        self.assertIsNotNone(b)
        self.assertEqual(len(self.tracker.get_all_books()), 1)

    def test_update(self):
        b = self.tracker.add_book("T", "A", 2020, ["X"], 4, "P", "", "Хочу")
        ok = self.tracker.update_book(
            b, "T2", "A2", 2021, ["Y"], 5, "P2", "", "Прочитано"
        )
        self.assertTrue(ok)
        self.assertEqual(b.title, "T2")
        self.assertEqual(b.rating, 5)

    def test_remove(self):
        b = self.tracker.add_book("T", "A", 2020, ["X"], 4, "P", "", "Хочу")
        self.assertTrue(self.tracker.remove_book(b))
        self.assertEqual(len(self.tracker.get_all_books()), 0)

    def test_export_import(self):
        self.tracker.add_book("T", "A", 2020, ["X"], 4, "P", "", "Хочу")
        exp = os.path.join(self.tmp.name, "exp.json")
        self.assertTrue(self.tracker.export_to(exp))
        self.tracker.books = []
        result = self.tracker.import_from(exp)
        # result — это ImportResult, сравниваем атрибут .added
        self.assertEqual(result.added, 1)

    def test_import_duplicates_skipped(self):
        self.tracker.add_book("T", "A", 2020, ["X"], 4, "P", "", "Хочу")
        exp = os.path.join(self.tmp.name, "exp.json")
        self.tracker.export_to(exp)
        result = self.tracker.import_from(exp)
        # При импорте дубликата .added == 0, .duplicates == 1
        self.assertEqual(result.added, 0)
        self.assertEqual(result.duplicates, 1)


if __name__ == "__main__":
    unittest.main()