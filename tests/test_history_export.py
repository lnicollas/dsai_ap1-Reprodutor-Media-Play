import csv
from datetime import date, datetime, timedelta, timezone
from io import StringIO
import json
import unittest

from streamlit.testing.v1 import AppTest

from core import history_export as export
from core.listening_history import history_path, history_state
from core.user_storage import atomic_json, select_user
from storage_case import StorageCase

EVENTS = [
    {"attempt_id": "1", "track_id": "a", "title": 'Fala, "amigo"', "artist": "Banda, A", "album": "Disco",
     "duration": 125.7, "played_at": "2026-11-02T02:30:00+00:00"},
    {"attempt_id": "2", "track_id": "b", "title": "Sem álbum", "artist": "Outra", "album": "",
     "played_at": "2026-11-03T15:00:00+00:00"},
]
LIBRARY = [{"id": "b", "duration": 61, "album_artist": "Vários"}]


def rows(text):
    return list(csv.reader(StringIO(text.lstrip("﻿"))))


class FormatTests(unittest.TestCase):
    def test_csv_uses_local_and_utc_times_and_escapes(self):
        text = export.export(EVENTS, "csv", LIBRARY)
        self.assertTrue(text.startswith("﻿"))
        table = rows(text)
        self.assertEqual(table[1][:4], ["2026-11-01 23:30:00", "2026-11-02T02:30:00Z", 'Fala, "amigo"', "Banda, A"])
        self.assertEqual((table[1][5], table[2][5]), ("125", "61"))
        self.assertIn('"Fala, ""amigo"""', text)

    def test_lastfm_and_listenbrainz(self):
        table = rows(export.export(EVENTS, "lastfm", LIBRARY))
        self.assertEqual(table[0], ["Artist", "Track", "Album", "Timestamp", "Album Artist", "Duration"])
        self.assertEqual(table[2], ["Outra", "Sem álbum", "", "2026-11-03 15:00:00", "Vários", "61"])
        listens = json.loads(export.export(EVENTS, "listenbrainz", LIBRARY))
        self.assertEqual(listens[0]["listened_at"], int(datetime(2026, 11, 2, 2, 30, tzinfo=timezone.utc).timestamp()))
        self.assertEqual(listens[0]["track_metadata"]["release_name"], "Disco")
        self.assertNotIn("release_name", listens[1]["track_metadata"])
        self.assertEqual(listens[1]["track_metadata"]["additional_info"]["duration_ms"], 61000)
        with self.assertRaises(ValueError):
            export.export(EVENTS, "xml")

    def test_periods_and_ranges(self):
        self.assertEqual([e["attempt_id"] for e in export.select_events(EVENTS, "range", date(2026, 11, 2), None)], ["2"])
        self.assertEqual(len(export.select_events(EVENTS, "range", date(2026, 11, 1), date(2026, 11, 1))), 1)
        with self.assertRaises(ValueError):
            export.select_events(EVENTS, "range", date(2026, 11, 5), date(2026, 11, 1))
        self.assertEqual(len(export.select_events(EVENTS, "all")), 2)
        self.assertEqual(export.default_range(date(2026, 11, 28)), (date(2026, 11, 1), date(2026, 11, 28)))


UI_SCRIPT = '''
from core.user_storage import select_user
from core.player import AudioPlayer
from ui.listening_history import render_listening_history
select_user("alice")
render_listening_history(AudioPlayer(browser=True))
'''


class ExportUITests(StorageCase):
    def test_buttons_and_range(self):
        select_user("alice")
        state = history_state()
        state["events"] = [dict(EVENTS[0], played_at=(datetime.now(timezone.utc) - timedelta(hours=1)).isoformat())]
        atomic_json(history_path(), state)
        app = AppTest.from_string(UI_SCRIPT).run()
        self.assertEqual(len(app.get("download_button")), 3)
        app.selectbox(key="export_period").set_value("range").run()
        self.assertTrue(any("reprodução(ões) no período" in c.value for c in app.caption))
        self.assertEqual(len(app.exception), 0)
