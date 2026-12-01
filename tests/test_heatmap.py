from datetime import datetime, timezone
import unittest
import uuid

from streamlit.testing.v1 import AppTest

from core import heatmap
from core.listening_history import history_path, history_state
from core.user_storage import atomic_json, select_user
from storage_case import StorageCase


def play(moment):
    return {"attempt_id": uuid.uuid4().hex, "track_id": "a", "title": "A", "artist": "B", "album": "C",
            "played_at": moment.isoformat()}


EVENTS = [play(datetime(2024, 1, 1, 15, tzinfo=timezone.utc))] * 3 + [
    play(datetime(2024, 12, 31, 2, tzinfo=timezone.utc)),   # 30/12 23h em São Paulo
    play(datetime(2023, 6, 1, 12, tzinfo=timezone.utc))]


class HeatmapTests(unittest.TestCase):
    def test_calendar_leap_year_weeks_and_levels(self):
        cells = heatmap.calendar(EVENTS, 2024)
        self.assertEqual(len(cells), 366)
        first = cells[0]
        self.assertEqual((first["date"], first["weekday"], first["week"], first["plays"], first["level"]), ("2024-01-01", 0, 0, 3, 4))
        dec30 = next(cell for cell in cells if cell["date"] == "2024-12-30")
        self.assertEqual((dec30["plays"], dec30["level"]), (1, 1))
        self.assertEqual(max(cell["week"] for cell in cells), 52)
        self.assertEqual(len(heatmap.calendar([], 2023)), 365)
        for bad in (True, 1900, "2024"):
            with self.assertRaises(ValueError):
                heatmap.calendar(EVENTS, bad)

    def test_week_hours_and_level(self):
        cells = heatmap.week_hours(EVENTS)
        self.assertEqual(len(cells), 168)
        monday_noon = next(cell for cell in cells if cell["weekday"] == 0 and cell["hour"] == 12)
        self.assertEqual(monday_noon["plays"], 3)
        self.assertEqual((heatmap.level(0, 5), heatmap.level(5, 0), heatmap.level(5, 5)), (0, 0, 4))


class HeatmapUITests(StorageCase):
    def test_retrospective_shows_heatmaps(self):
        select_user("alice")
        state = history_state()
        state["events"] = EVENTS
        atomic_json(history_path(), state)
        app = AppTest.from_string("from core.user_storage import select_user\nfrom ui.retrospective import render_retrospective\nselect_user('alice')\nrender_retrospective()").run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("Mapa de calor do ano" in item.value for item in app.markdown))
