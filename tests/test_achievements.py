from datetime import datetime, timedelta, timezone
import unittest
import uuid

from streamlit.testing.v1 import AppTest

from core import achievements as ach
from core.listening_history import history_path, history_state
from core.user_storage import atomic_json, select_user
from storage_case import StorageCase

START = datetime(2026, 11, 2, 15, tzinfo=timezone.utc)  # segunda-feira, 12h em São Paulo
LIBRARY = [{"id": f"t{i}", "album": "Disco", "artist": "Banda", "genre": g, "duration": 400}
           for i, g in enumerate(("Rock", "Jazz", "Pop", "Samba", "Funk"))]


def play(identity, moment, artist="Banda"):
    return {"attempt_id": uuid.uuid4().hex, "track_id": identity, "artist": artist, "played_at": moment.isoformat()}


def by_key(items):
    return {item["key"]: item for item in items}


class AchievementTests(unittest.TestCase):
    def test_counts_streaks_and_dates(self):
        events = [play(f"t{day % 5}", START + timedelta(days=day)) for day in range(8)]
        items = by_key(ach.achievements(events, LIBRARY, [{"type": "smart"}] * 5))
        self.assertTrue(items["first"]["unlocked"])
        self.assertEqual(items["first"]["unlocked_at"], START.isoformat())
        self.assertEqual((items["plays_10"]["progress"], items["plays_10"]["unlocked"]), (8, False))
        self.assertEqual(items["streak_7"]["unlocked_at"], (START + timedelta(days=6)).isoformat())
        self.assertEqual(items["streak_30"]["progress"], 8)
        self.assertTrue(items["genres_5"]["unlocked"])
        self.assertTrue(items["full_album"]["unlocked"])
        self.assertTrue(items["curator"]["unlocked"])
        self.assertEqual(items["artists_10"]["progress"], 1)

    def test_time_of_day_marathon_and_repeat(self):
        night = [play("t0", datetime(2026, 11, 3, 5, i, tzinfo=timezone.utc)) for i in range(10)]   # 2h em SP
        early = [play("t1", datetime(2026, 11, 4, 9, i, tzinfo=timezone.utc)) for i in range(10)]   # 6h em SP
        items = by_key(ach.achievements(night + early, LIBRARY))
        self.assertTrue(items["night_owl"]["unlocked"])
        self.assertTrue(items["early_bird"]["unlocked"])
        self.assertTrue(items["on_repeat"]["unlocked"])
        self.assertTrue(items["marathon"]["unlocked"])
        empty = by_key(ach.achievements([], LIBRARY))
        self.assertFalse(any(item["unlocked"] for item in empty.values()))
        self.assertEqual(empty["full_album"]["progress"], 0)

    def test_unknown_artist_and_stored_duration(self):
        events = [play("x", START, "Artista Desconhecido"), dict(play("x", START), duration="abc")]
        items = by_key(ach.achievements(events, []))
        self.assertEqual(items["artists_10"]["progress"], 1)
        self.assertEqual(items["marathon"]["progress"], 0)


class GoalTests(StorageCase):
    def test_goals_validation_and_storage(self):
        select_user("alice")
        self.assertEqual(ach.load_goals(), ach.DEFAULT_GOALS)
        ach.save_goals({"plays": 10, "minutes": 60, "new_artists": 0})
        self.assertEqual(ach.load_goals()["plays"], 10)
        for goals in ({"plays": -1}, {"minutes": 1.5}, {"new_artists": True}, "x"):
            with self.assertRaises(ValueError):
                ach.validate_goals(goals)

    def test_weeks_start_monday_in_sao_paulo(self):
        now = START + timedelta(days=9)
        events = [play("t0", START), play("t1", START + timedelta(days=1), "Outra"),
                  play("t0", START + timedelta(days=7)), play("t2", START - timedelta(days=60))]
        weeks = ach.week_progress(events, LIBRARY, now=now, weeks=3)
        self.assertEqual([w["week"] for w in weeks], ["2026-11-09", "2026-11-02", "2026-10-26"])
        self.assertEqual((weeks[1]["plays"], weeks[1]["minutes"], weeks[1]["new_artists"]), (2, 13, 1))
        self.assertEqual((weeks[0]["plays"], weeks[0]["new_artists"]), (1, 0))
        self.assertEqual(ach.week_start(datetime(2026, 11, 9, 2, tzinfo=timezone.utc)).date().isoformat(), "2026-11-02")


UI_SCRIPT = '''
from core.user_storage import select_user
from ui.retrospective import render_retrospective
select_user("alice")
render_retrospective()
'''


class AchievementUITests(StorageCase):
    def test_tab_and_goal_form(self):
        select_user("alice")
        state = history_state()
        state["events"] = [play("t0", datetime.now(timezone.utc))]
        atomic_json(history_path(), state)
        app = AppTest.from_string(UI_SCRIPT).run()
        self.assertTrue(any("Conquistas (1 de" in m.value for m in app.markdown))
        app.number_input(key="goal_plays").set_value(1)
        app.button[0].click().run()
        select_user("alice")
        self.assertEqual(ach.load_goals()["plays"], 1)
        self.assertEqual(len(app.exception), 0)
