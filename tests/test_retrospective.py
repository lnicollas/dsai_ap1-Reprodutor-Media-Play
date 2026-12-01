from datetime import datetime, timezone
import os
import tempfile
import unittest
from unittest.mock import patch
import uuid

from streamlit.testing.v1 import AppTest

from core import retrospective as retro
from core.library import save_library
from core.listening_history import history_path, history_state, record_confirmation
from core.user_storage import atomic_json, select_user, reset_user


def play(identity, moment, **values):
    return dict({"attempt_id": uuid.uuid4().hex, "track_id": identity, "title": identity.upper(),
                 "artist": "Banda", "album": "Disco", "played_at": moment.isoformat()}, **values)


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


LIBRARY = [{"id": "a", "duration": 180, "genre": "Rock"}, {"id": "b", "duration": 7200, "genre": "Genero Desconhecido"}]
EVENTS = [
    play("a", utc(2026, 10, 31, 12)),
    play("a", utc(2026, 11, 1, 2)),  # 31/10 23h em São Paulo
    play("a", utc(2026, 11, 2, 15)), play("b", utc(2026, 11, 3, 15), artist="Outra", album="Album Desconhecido"),
    play("b", utc(2026, 11, 3, 16), artist="Outra", album="Album Desconhecido", duration=60), play("c", utc(2026, 11, 10, 12), artist="Artista Desconhecido"),
    play("a", utc(2025, 5, 1, 12)),
]


class RetrospectiveTests(unittest.TestCase):
    def test_periods_follow_sao_paulo_time(self):
        years, months = retro.available_periods(EVENTS)
        self.assertEqual(years, [2026, 2025])
        self.assertEqual(months, [(2026, 11), (2026, 10), (2025, 5)])
        self.assertEqual(len(retro.in_period(EVENTS, 2026, 10)), 2)

    def test_month_summary(self):
        data = retro.retrospective(EVENTS, LIBRARY, 2026, 11)
        self.assertEqual((data["plays"], data["tracks"], data["artists"], data["albums"]), (4, 3, 2, 1))
        # a: 180 s, b: limitado a 3600 s, b com duração gravada: 60 s, c fora da biblioteca: 0.
        self.assertEqual(data["minutes"], round((180 + 3600 + 60) / 60))
        self.assertEqual(data["top_tracks"][0], {"name": "B — Outra", "plays": 2})
        self.assertEqual(data["top_genres"], [{"name": "Rock", "plays": 1}])
        self.assertEqual(data["top_day"], {"date": "2026-11-03", "plays": 2})
        self.assertEqual(data["streak"], 2)
        self.assertEqual(data["first"], "A — Banda")
        self.assertEqual(data["discovery"], "B — Outra")
        self.assertEqual(len(data["by_period"]), 30)
        self.assertEqual(data["by_weekday"]["Ter"], 3)
        self.assertEqual((data["by_hour"]["12h"], data["by_hour"]["09h"]), (2, 1))
        self.assertEqual((data["previous_plays"], data["change"]), (2, 100))

    def test_year_summary_and_empty_periods(self):
        data = retro.retrospective(EVENTS, LIBRARY, 2026)
        self.assertEqual(list(data["by_period"])[:2], ["Jan", "Fev"])
        self.assertEqual((data["by_period"]["Out"], data["previous_plays"], data["change"]), (2, 1, 500))
        empty = retro.retrospective(EVENTS, LIBRARY, 2024, 12)
        self.assertEqual((empty["plays"], empty["top_day"], empty["first"], empty["change"]), (0, None, None, None))
        self.assertEqual(retro.previous_period(2026, 1), (2025, 12))
        for args in ((True, None), (2026, 13), (2026, 0), (1900, None)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                retro.in_period(EVENTS, *args)

    def test_streak_counts_consecutive_days(self):
        days = [datetime(2026, 1, d).date() for d in (1, 2, 3, 5, 6)]
        self.assertEqual(retro.longest_streak(days), 3)
        self.assertEqual(retro.longest_streak([]), 0)


UI_SCRIPT = '''
from core.user_storage import select_user
from ui.retrospective import render_retrospective
select_user("alice")
render_retrospective()
'''


class RetrospectiveUITests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = patch.dict(os.environ, MEDIA_PLAY_DATA=directory.name)
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(reset_user, select_user("alice"))

    def test_empty_then_filled_page(self):
        app = AppTest.from_string(UI_SCRIPT).run()
        self.assertIn("Ainda não há", app.info[0].value)
        state = history_state()
        state["events"] = EVENTS
        atomic_json(history_path(), state)
        save_library(LIBRARY)
        app.run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.metric[0].value, "6")
        app.selectbox(key="retrospective_period").set_value((2026, 11)).run()
        self.assertEqual(app.metric[0].value, "4")
        self.assertIn("Descoberta do período", app.markdown[0].value + "".join(m.value for m in app.markdown))

    def test_new_history_events_store_duration(self):
        save_library([{"id": "a", "duration": 30, "filepath": "/a.mp3"}])
        record_confirmation({"attempt_id": str(uuid.uuid4()), "track_id": "a", "listened_seconds": 6,
                             "generation": history_state()["generation"]})
        self.assertEqual(history_state()["events"][0]["duration"], 30)


if __name__ == "__main__":
    unittest.main()
