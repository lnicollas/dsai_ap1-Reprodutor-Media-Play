import unittest

from streamlit.testing.v1 import AppTest

from core import ratings
from core.library import load_library, save_library
from core.library_filters import filter_library
from core.search_query import search
from core.smart_playlists import evaluate
from core.user_storage import select_user
from storage_case import StorageCase

LIBRARY = [{"id": "a", "title": "A", "rating": 5, "filepath": "/a.mp3"}, {"id": "b", "title": "B", "rating": 2, "filepath": "/b.mp3"},
           {"id": "c", "title": "C", "filepath": "/c.mp3"}, {"id": "d", "title": "D", "rating": "x", "filepath": "/d.mp3"}]


class RatingTests(unittest.TestCase):
    def test_validation_and_display(self):
        for bad in (-1, 6, 2.5, True, "3"):
            with self.assertRaises(ValueError):
                ratings.validate_rating(bad)
        self.assertEqual((ratings.track_rating(LIBRARY[3]), ratings.stars(3)), (0, "★★★☆☆"))

    def test_filter_sort_smart_and_search(self):
        self.assertEqual([t["id"] for t in filter_library(LIBRARY, min_rating=2)], ["a", "b"])
        self.assertEqual([t["id"] for t in filter_library(LIBRARY, sort="rating", descending=True)], ["a", "b", "d", "c"])
        rule = {"rules": [{"field": "rating", "operator": "gte", "value": 4}]}
        self.assertEqual([t["id"] for t in evaluate(rule, LIBRARY)], ["a"])
        low = {"rules": [{"field": "rating", "operator": "lte", "value": 0}]}
        self.assertEqual([t["id"] for t in evaluate(low, LIBRARY)], ["c", "d"])
        for value in (6, "x"):
            with self.assertRaises(ValueError):
                evaluate({"rules": [{"field": "rating", "operator": "gte", "value": value}]}, LIBRARY)
        with self.assertRaises(ValueError):
            evaluate({"rules": [{"field": "rating", "operator": "eq", "value": 1}]}, LIBRARY)
        self.assertEqual([t["id"] for t in search(LIBRARY, "rating:>=2")], ["a", "b"])
        self.assertEqual([t["id"] for t in search(LIBRARY, "nota:1..3")], ["b"])


class StoredRatingTests(StorageCase):
    def test_set_one_and_many(self):
        select_user("alice")
        save_library(LIBRARY)
        self.assertTrue(ratings.set_rating("c", 4))
        self.assertFalse(ratings.set_rating("zz", 4))
        self.assertEqual(ratings.set_ratings(["a", "b", "zz"], 1), 2)
        self.assertEqual(ratings.set_ratings([], 1), 0)
        self.assertEqual([t.get("rating") for t in load_library()], [1, 1, 4, "x"])

    def test_widget_saves_rating(self):
        select_user("alice")
        save_library(LIBRARY[:1])
        script = '''
from core.user_storage import select_user
from core.library import load_library
from ui.ratings import render_rating
select_user("alice")
render_rating(load_library()[0])
'''
        app = AppTest.from_string(script).run()
        self.assertEqual(app.session_state["rating_a"], 4)
        self.assertIn("5/5", app.caption[0].value)
        self.assertEqual(len(app.exception), 0)
