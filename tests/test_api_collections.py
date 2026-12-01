from datetime import datetime, timedelta, timezone
import uuid

from api_case import ApiCase
from core.listening_history import history_path, history_state
from core.user_storage import atomic_json, select_user


class PlaylistTests(ApiCase):
    def test_manual_playlist_lifecycle(self):
        created = self.call("POST", "/playlists", 201, json={"name": "Mix"})
        identity = created["id"]
        for track_id in self.ids[:2]:
            self.call("POST", f"/playlists/{identity}/tracks", json={"track_id": track_id})
        self.call("POST", f"/playlists/{identity}/tracks", 404, json={"track_id": "missing"})
        self.call("PUT", f"/playlists/{identity}/tracks", json={"track_ids": self.ids[1::-1]})
        self.call("PUT", f"/playlists/{identity}/tracks", 400, json={"track_ids": self.ids})
        detail = self.call("GET", f"/playlists/{identity}")
        self.assertEqual([t["id"] for t in detail["tracks"]], self.ids[1::-1])
        self.assertEqual(self.call("PATCH", f"/playlists/{identity}", json={"name": "Novo"})["name"], "Novo")
        self.call("DELETE", f"/playlists/{identity}/tracks/{self.ids[0]}")
        self.call("DELETE", f"/playlists/{identity}/tracks/{self.ids[0]}", 404)
        self.assertEqual(len(self.call("GET", "/playlists")), 1)
        self.call("DELETE", f"/playlists/{identity}", 204)
        self.call("GET", f"/playlists/{identity}", 404)
        self.call("POST", "/playlists", 422, json={"name": ""})

    def test_smart_playlist_rules_and_export_import(self):
        from core.playlist import create_smart_playlist, load_playlists, save_playlists
        select_user("alice")
        smart = create_smart_playlist("FLAC", {"rules": [{"field": "format", "operator": "equals", "value": "flac"}]})
        detail = self.call("GET", f"/playlists/{smart['id']}")
        self.assertEqual((detail["type"], len(detail["tracks"])), ("smart", 1))
        self.call("POST", f"/playlists/{smart['id']}/tracks", 400, json={"track_id": self.ids[0]})
        exported = self.call("GET", f"/playlists/{smart['id']}/export?format=m3u")
        self.assertIn("two.flac", exported.text)
        self.assertNotIn("/", exported.text.splitlines()[-1])
        result = self.call("POST", "/playlists/import", 201, json={"content": exported.text + "nada.mp3\n", "filename": "x.m3u"})
        self.assertEqual((result["playlist"]["track_count"], len(result["missing"])), (1, 1))
        self.call("POST", "/playlists/import", 400, json={"content": "{", "filename": "x.json"})
        select_user("alice")
        broken = [dict(p, definition={"rules": []}) if p["id"] == smart["id"] else p for p in load_playlists()]
        save_playlists(broken)
        self.call("GET", f"/playlists/{smart['id']}", 409)


class QueueTests(ApiCase):
    def test_queue_rules(self):
        self.assertEqual(self.call("GET", "/queue")["entries"], [])
        for track_id in self.ids:
            queue = self.call("POST", "/queue", 201, json={"track_id": track_id})
        entries = [entry["entry_id"] for entry in queue["entries"]]
        queue = self.call("POST", "/queue", 201, json={"track_id": self.ids[2], "position": "next"})
        self.assertEqual(queue["entries"][1]["id"], self.ids[2])
        queue = self.call("POST", "/queue/move", json={"entry_id": entries[2], "to_index": 1})
        self.assertEqual(queue["entries"][1]["entry_id"], entries[2])
        self.call("POST", "/queue/move", 400, json={"entry_id": entries[0], "to_index": 2})
        self.call("POST", "/queue/move", 404, json={"entry_id": "nope", "to_index": 1})
        self.call("DELETE", f"/queue/{entries[1]}")
        self.call("DELETE", "/queue/nope", 404)
        self.assertEqual(self.call("PUT", "/queue/current", json={"entry_id": entries[2]})["current_index"], 1)
        self.assertEqual(len(self.call("DELETE", "/queue")["entries"]), 2)
        link = self.call("POST", "/tracks/links", 201, json={"url": "https://example.org/a", "title": "L"})
        self.call("POST", "/queue", 400, json={"track_id": link["id"]})
        self.assertEqual(self.call("GET", "/queue", headers=self.login("bob"))["entries"], [])

    def test_damaged_queue_file_starts_empty(self):
        from core.user_storage import user_directory
        select_user("alice")
        (user_directory() / "api_queue.json").write_text("{", encoding="utf-8")
        self.assertEqual(self.call("GET", "/queue")["current_index"], -1)


class HistoryTests(ApiCase):
    def setUp(self):
        super().setUp()
        select_user("alice")
        now = datetime.now(timezone.utc)
        state = history_state()
        state["events"] = [{"attempt_id": uuid.uuid4().hex, "track_id": self.ids[i % 2], "title": "T", "artist": "A",
                            "album": "B", "played_at": (now - timedelta(days=40 * i)).isoformat()} for i in range(3)]
        atomic_json(history_path(), state)

    def test_history_stats_recommendations_and_retrospective(self):
        self.assertEqual(self.call("GET", "/history?period=today")["total"], 1)
        self.assertEqual(self.call("GET", "/history/stats")["plays"], 3)
        recommendations = self.call("GET", "/recommendations")
        self.assertEqual(recommendations["forgotten"][0]["track"]["id"], self.ids[1])
        self.assertEqual(recommendations["never_played"][0]["id"], self.ids[2])
        retro = self.call("GET", "/retrospective")
        self.assertGreaterEqual(retro["summary"]["plays"], 1)
        self.call("GET", "/retrospective?year=1900", 400)
        self.call("GET", "/history?period=year", 422)
        empty = self.call("GET", "/retrospective", headers=self.login("bob"))
        self.assertIsNone(empty["summary"])

    def test_damaged_history_returns_conflict(self):
        select_user("alice")
        history_path().write_text("{", encoding="utf-8")
        self.call("GET", "/history", 409)
        self.assertIsInstance(self.call("GET", f"/tracks/{self.ids[0]}/similar"), list)
