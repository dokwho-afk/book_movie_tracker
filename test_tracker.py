import os
import json
import tempfile
import unittest

from models import Book, Movie, BOOK_MAX_RATING, MOVIE_MAX_RATING
from storage import Storage
from tracker import BookTracker, MovieTracker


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


class TestMovieModel(unittest.TestCase):
    def test_rating_range_1_to_10(self):
        m = Movie.from_dict({
            "title": "M", "director": "D", "rating": 7, "duration": 120
        })
        self.assertEqual(m.rating, 7)
        self.assertEqual(m.duration, 120)
        self.assertEqual(MOVIE_MAX_RATING, 10)

    def test_rating_out_of_range(self):
        m = Movie.from_dict({
            "title": "M", "director": "D", "rating": 11
        })
        self.assertIsNone(m.rating)

    def test_roundtrip(self):
        m = Movie("M", "D", 2024, ["Action"], 9, "Plot",
                  "movie_covers/x.jpg", "Просмотрено", duration=140)
        d = m.to_dict()
        m2 = Movie.from_dict(d)
        self.assertEqual(m2.title, "M")
        self.assertEqual(m2.director, "D")
        self.assertEqual(m2.rating, 9)
        self.assertEqual(m2.duration, 140)
        self.assertEqual(m2.status, "Просмотрено")


class TestStorage(unittest.TestCase):
    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as d:
            fn = os.path.join(d, "books.json")
            s = Storage(fn, Book)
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
            s = Storage(fn, Book)
            self.assertEqual(s.load_books(), [])

    def test_skip_invalid_records(self):
        with tempfile.TemporaryDirectory() as d:
            fn = os.path.join(d, "books.json")
            with open(fn, "w", encoding="utf-8") as f:
                json.dump([{"title": "T"}, {"title": "T2", "author": "A2"}], f)
            s = Storage(fn, Book)
            loaded = s.load_books()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].title, "T2")


class TestBookTracker(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fn = os.path.join(self.tmp.name, "books.json")
        self.tracker = BookTracker(storage=Storage(self.fn, Book))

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
        self.assertEqual(result.added, 1)

    def test_import_duplicates_skipped(self):
        self.tracker.add_book("T", "A", 2020, ["X"], 4, "P", "", "Хочу")
        exp = os.path.join(self.tmp.name, "exp.json")
        self.tracker.export_to(exp)
        result = self.tracker.import_from(exp)
        self.assertEqual(result.added, 0)
        self.assertEqual(result.duplicates, 1)


class TestMovieTracker(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fn = os.path.join(self.tmp.name, "movies.json")
        self.tracker = MovieTracker(storage=Storage(self.fn, Movie))

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_movie(self):
        m = self.tracker.add_book(
            "M", "D", 2024, ["Action"], 8, "Plot", "", "Просмотрено",
            duration=120
        )
        self.assertIsNotNone(m)
        self.assertEqual(len(self.tracker.get_all_books()), 1)
        self.assertEqual(m.duration, 120)

    def test_rating_limit_10(self):
        m = self.tracker.add_book(
            "M", "D", 2024, ["Action"], 11, "Plot", "", "Просмотрено"
        )
        self.assertIsNone(m)

    def test_update_movie(self):
        m = self.tracker.add_book(
            "M", "D", 2024, ["Action"], 8, "Plot", "", "Просмотрено",
            duration=120
        )
        ok = self.tracker.update_book(
            m, "M2", "D2", 2025, ["Drama"], 9, "Plot2", "", "Смотрю",
            duration=100
        )
        self.assertTrue(ok)
        self.assertEqual(m.rating, 9)
        self.assertEqual(m.duration, 100)
        self.assertEqual(m.status, "Смотрю")


if __name__ == "__main__":
    unittest.main()