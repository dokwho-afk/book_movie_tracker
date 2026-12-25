import unittest

from models import Book, Movie
from i18n import set_lang, tr
from gui_logic import filter_and_sort_items, total_pages, page_slice


def _books():
    return [
        Book("Alpha", "Author One", 2000, ["Fantasy"], 5, "plot a", "", "Прочитано", order=1),
        Book("Beta", "Author Two", 2010, ["Sci-Fi"], 3, "plot b", "", "Читаю", order=2),
        Book("Gamma", "Author One", 2020, ["Fantasy", "Drama"], None, "plot g", "", "Хочу", order=3),
    ]


class TestFilterAndSort(unittest.TestCase):
    def setUp(self):
        set_lang("ru")

    def test_filter_by_query_title(self):
        res = filter_and_sort_items(_books(), query="alp", is_book=True)
        self.assertEqual([b.title for b in res], ["Alpha"])

    def test_filter_by_query_person(self):
        res = filter_and_sort_items(_books(), query="author one", is_book=True)
        self.assertEqual({b.title for b in res}, {"Alpha", "Gamma"})

    def test_filter_by_genre(self):
        res = filter_and_sort_items(_books(), genre="Fantasy", is_book=True)
        self.assertEqual({b.title for b in res}, {"Alpha", "Gamma"})

    def test_filter_by_year(self):
        res = filter_and_sort_items(_books(), year="2010", is_book=True)
        self.assertEqual([b.title for b in res], ["Beta"])

    def test_filter_by_rating(self):
        res = filter_and_sort_items(_books(), rating="5", is_book=True)
        self.assertEqual([b.title for b in res], ["Alpha"])

    def test_filter_by_status(self):
        res = filter_and_sort_items(_books(), status="Читаю", is_book=True)
        self.assertEqual([b.title for b in res], ["Beta"])

    def test_sort_title_up(self):
        res = filter_and_sort_items(
            _books(), sort_key=tr("sort_title_up"), is_book=True
        )
        self.assertEqual([b.title for b in res], ["Alpha", "Beta", "Gamma"])

    def test_sort_title_down(self):
        res = filter_and_sort_items(
            _books(), sort_key=tr("sort_title_down"), is_book=True
        )
        self.assertEqual([b.title for b in res], ["Gamma", "Beta", "Alpha"])

    def test_sort_year_up(self):
        res = filter_and_sort_items(
            _books(), sort_key=tr("sort_year_up"), is_book=True
        )
        self.assertEqual([b.year for b in res], [2000, 2010, 2020])

    def test_sort_year_down(self):
        res = filter_and_sort_items(
            _books(), sort_key=tr("sort_year_down"), is_book=True
        )
        self.assertEqual([b.year for b in res], [2020, 2010, 2000])

    def test_sort_rating_up_none_first(self):
        res = filter_and_sort_items(
            _books(), sort_key=tr("sort_rating_up"), is_book=True
        )
        self.assertIsNone(res[0].rating)
        self.assertEqual([b.rating for b in res[1:]], [3, 5])

    def test_sort_rating_down_none_last(self):
        res = filter_and_sort_items(
            _books(), sort_key=tr("sort_rating_down"), is_book=True
        )
        self.assertEqual([b.rating for b in res[:2]], [5, 3])
        self.assertIsNone(res[-1].rating)

    def test_sort_order_new(self):
        res = filter_and_sort_items(
            _books(), sort_key=tr("sort_order_new"), is_book=True
        )
        self.assertEqual([b.order for b in res], [3, 2, 1])

    def test_sort_order_old(self):
        res = filter_and_sort_items(
            _books(), sort_key=tr("sort_order_old"), is_book=True
        )
        self.assertEqual([b.order for b in res], [1, 2, 3])

    def test_combined_filter(self):
        res = filter_and_sort_items(
            _books(), query="author one", genre="Fantasy",
            sort_key=tr("sort_title_up"), is_book=True
        )
        self.assertEqual([b.title for b in res], ["Alpha", "Gamma"])

    def test_movie_sort_director(self):
        movies = [
            Movie("M1", "Zed", 2020, ["Action"], 7, "", "", "Смотрю", order=1),
            Movie("M2", "Amy", 2021, ["Drama"], 9, "", "", "Просмотрено", order=2),
        ]
        res = filter_and_sort_items(
            movies, sort_key=tr("sort_director_up"), is_book=False
        )
        self.assertEqual([m.title for m in res], ["M2", "M1"])


class TestPagination(unittest.TestCase):
    def test_total_pages_zero(self):
        self.assertEqual(total_pages(0, 24), 1)

    def test_total_pages_exact(self):
        self.assertEqual(total_pages(24, 24), 1)

    def test_total_pages_remainder(self):
        self.assertEqual(total_pages(25, 24), 2)

    def test_page_slice_first(self):
        items = list(range(30))
        page_items, page, total = page_slice(items, 0, 24)
        self.assertEqual(page_items, list(range(24)))
        self.assertEqual(page, 0)
        self.assertEqual(total, 2)

    def test_page_slice_second(self):
        items = list(range(30))
        page_items, page, total = page_slice(items, 1, 24)
        self.assertEqual(page_items, list(range(24, 30)))
        self.assertEqual(page, 1)
        self.assertEqual(total, 2)

    def test_page_slice_clamp(self):
        items = list(range(10))
        page_items, page, total = page_slice(items, 99, 24)
        self.assertEqual(page, 0)
        self.assertEqual(total, 1)
        self.assertEqual(page_items, items)


if __name__ == "__main__":
    unittest.main()