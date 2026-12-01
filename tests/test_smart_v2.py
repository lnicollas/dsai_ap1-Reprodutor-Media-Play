from datetime import datetime, timedelta, timezone
import unittest
import uuid

from streamlit.testing.v1 import AppTest

from core import smart_playlists as smart
from core.library import save_library
from core.listening_history import history_path, history_state
from core.playlist import create_smart_playlist, load_playlists, resolve_playlist_tracks
from core.user_storage import atomic_json, select_user
from storage_case import StorageCase

NOW = datetime(2026, 11, 28, 12, tzinfo=timezone.utc)
LIBRARY = [
    {"id": "a", "title": "A", "genre": "Rock", "favorite": True, "duration": 100, "filepath": "/a.mp3"},
    {"id": "b", "title": "B", "genre": "Jazz", "duration": 300, "filepath": "/b.mp3"},
    {"id": "c", "title": "C", "genre": "Rock", "duration": 500, "filepath": "/c.mp3"},
]


def play(identity, days):
    return {"attempt_id": uuid.uuid4().hex, "track_id": identity, "played_at": (NOW - timedelta(days=days)).isoformat()}


EVENTS = [play("a", 1), play("a", 2), play("a", 50), play("b", 40)]


def rule(field, operator, value):
    return {"field": field, "operator": operator, "value": value}


def ids(definition, events=EVENTS):
    return [track["id"] for track in smart.evaluate(definition, LIBRARY, events, now=NOW)]


class HistoryRuleTests(unittest.TestCase):
    def test_plays_recent_old_and_never(self):
        self.assertEqual(ids({"rules": [rule("plays", "gte", 2)]}), ["a"])
        self.assertEqual(ids({"rules": [rule("plays", "lte", 1)]}), ["b", "c"])
        self.assertEqual(ids({"rules": [rule("last_played_days", "within", 7)]}), ["a"])
        self.assertEqual(ids({"rules": [rule("last_played_days", "older", 30)]}), ["b", "c"])
        self.assertEqual(ids({"rules": [rule("never_played", "equals", True)]}), ["c"])
        self.assertEqual(ids({"rules": [rule("plays", "gte", 1)]}, events=None), [])

    def test_history_rule_validation(self):
        for item in (rule("plays", "gt", 1), rule("plays", "gte", 1.5), rule("plays", "gte", True),
                     rule("last_played_days", "within", 0), rule("last_played_days", "soon", 3),
                     rule("never_played", "equals", "sim")):
            with self.subTest(item=item), self.assertRaises(ValueError):
                smart.validate_rule(item)

    def test_stats_skip_bad_events(self):
        stats = smart.history_stats([{"track_id": "a"}, {"track_id": "a", "played_at": "x"}] + EVENTS)
        self.assertEqual(stats["a"][0], 3)


class GroupTests(unittest.TestCase):
    def test_nested_groups(self):
        definition = {"version": 2, "group": {"match": "any", "items": [
            rule("favorite", "equals", True),
            {"match": "all", "items": [rule("genre", "equals", "rock"), rule("duration", "gte", 400)]},
        ]}}
        self.assertEqual(ids(definition), ["a", "c"])
        deep = {"version": 2, "sort": "title", "descending": True, "group": {"match": "all", "items": [
            {"match": "any", "items": [{"match": "all", "items": [rule("genre", "equals", "jazz")]}, rule("plays", "gte", 3)]},
        ]}}
        self.assertEqual(ids(deep), ["b", "a"])

    def test_limits_and_compatibility(self):
        too_deep = {"match": "all", "items": [{"match": "all", "items": [{"match": "all", "items": [
            {"match": "all", "items": [rule("favorite", "equals", True)]}]}]}]}
        too_many = {"match": "any", "items": [{"match": "any", "items": [rule("favorite", "equals", True)] * 20}] * 3}
        for group in (too_deep, too_many, {"match": "x", "items": [rule("favorite", "equals", True)]}, {"items": []}, "g"):
            with self.subTest(group=str(group)[:40]), self.assertRaises(ValueError):
                smart.validate_definition({"version": 2, "group": group})
        v1 = {"rules": [rule("genre", "equals", "rock")], "match": "all"}
        self.assertEqual(smart.validate_definition(v1)["rules"], v1["rules"])
        self.assertFalse(smart.uses_history(v1))
        self.assertTrue(smart.uses_history({"version": 2, "group": {"items": [{"items": [rule("plays", "gte", 1)]}]}}))
        self.assertFalse(smart.uses_history({"rules": []}))


class StoredPlaylistTests(StorageCase):
    def test_resolve_loads_account_history(self):
        select_user("alice")
        save_library(LIBRARY)
        state = history_state()
        state["events"] = [dict(play("b", 0), played_at=datetime.now(timezone.utc).isoformat())]
        atomic_json(history_path(), state)
        playlist = create_smart_playlist("Ouvidas", {"rules": [rule("plays", "gte", 1)]})
        self.assertEqual([t["id"] for t in resolve_playlist_tracks(playlist, LIBRARY)], ["b"])
        history_path().write_text("{", encoding="utf-8")
        self.assertEqual(resolve_playlist_tracks(playlist, LIBRARY), [])


UI_SCRIPT = '''
import streamlit as st
from core.user_storage import select_user
from ui.smart_playlists import definition_editor
select_user("alice")
st.session_state["result"] = definition_editor("t", st.session_state.get("initial"))
'''


class EditorTests(StorageCase):
    def test_subgroup_produces_version_2_and_round_trips(self):
        app = AppTest.from_string(UI_SCRIPT).run()
        self.assertNotIn("version", app.session_state["result"])
        app.number_input(key="t_groups").set_value(1).run()
        app.selectbox(key="t_group_0_rule_0_field").set_value("Reproduções").run()
        app.number_input(key="t_group_0_rule_0_plays_value").set_value(3).run()
        result = app.session_state["result"]
        self.assertEqual(result["version"], 2)
        self.assertEqual(result["group"]["items"][1]["items"][0], rule("plays", "gte", 3))
        smart.validate_definition(result)
        again = AppTest.from_string(UI_SCRIPT)
        again.session_state["initial"] = result
        again.run()
        self.assertEqual(again.session_state["result"]["group"], result["group"])
        self.assertEqual(len(again.exception), 0)
