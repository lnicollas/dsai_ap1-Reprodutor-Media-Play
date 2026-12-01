from unittest.mock import patch

from api import auth
from api_case import ApiCase, PASSWORD


class AuthTests(ApiCase):
    def test_token_required_and_logout(self):
        self.assertEqual(self.client.get("/tracks").status_code, 401)
        self.assertEqual(self.client.get("/tracks", headers={"Authorization": "Bearer nope"}).status_code, 401)
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        self.call("POST", "/auth/logout", 204)
        self.call("GET", "/tracks", 401)

    def test_expired_token(self):
        with patch.object(auth.time, "time", return_value=10 ** 12):
            self.call("GET", "/tracks", 401)

    def test_lockout_after_failures(self):
        for _ in range(auth.MAX_FAILURES):
            self.assertEqual(self.client.post("/auth/token", json={"username": "bob", "password": "x"}).status_code, 401)
        locked = self.client.post("/auth/token", json={"username": "bob", "password": PASSWORD})
        self.assertEqual(locked.status_code, 429)
        self.assertEqual(self.client.post("/auth/token", json={"username": "!!", "password": "x"}).status_code, 401)
        with self.assertRaises(Exception):
            auth.login("bob", PASSWORD, now=0)
        self.assertTrue(auth.login("bob", PASSWORD, now=10 ** 12))


class LibraryTests(ApiCase):
    def test_list_filters_and_hides_paths(self):
        data = self.call("GET", "/tracks")
        self.assertEqual(data["total"], 3)
        self.assertNotIn("filepath", data["items"][0])
        self.assertEqual(self.call("GET", "/tracks?format=flac")["items"][0]["format"], "flac")
        self.assertEqual(self.call("GET", "/tracks?limit=1&offset=1")["total"], 3)
        self.call("GET", "/tracks?limit=0", 422)

    def test_accounts_are_isolated(self):
        bob = self.login("bob")
        self.assertEqual(self.call("GET", "/tracks", headers=bob)["total"], 0)
        self.call("GET", f"/tracks/{self.ids[0]}", 404, headers=bob)

    def test_edit_favorite_links_and_lyrics(self):
        track = self.call("PATCH", f"/tracks/{self.ids[0]}", json={"title": "Nova", "year": "2020"})
        self.assertEqual((track["title"], track["year"]), ("Nova", "2020"))
        self.call("PATCH", f"/tracks/{self.ids[0]}", 400, json={"year": "20"})
        self.call("PATCH", f"/tracks/{self.ids[0]}", 400, json={})
        self.assertTrue(self.call("PUT", f"/tracks/{self.ids[1]}/favorite", json={"favorite": True})["favorite"])
        link = self.call("POST", "/tracks/links", 201, json={"url": "https://example.org/a", "title": "Link"})
        self.call("POST", "/tracks/links", 409, json={"url": "https://example.org/a", "title": "Link"})
        self.call("POST", "/tracks/links", 400, json={"url": "http://example.org/a", "title": "Link"})
        edited = self.call("PATCH", f"/tracks/{link['id']}", json={"title": "Link 2", "track_number": "1"})
        self.assertEqual(edited["title"], "Link 2")
        self.call("GET", f"/tracks/{self.ids[0]}/lyrics", 404)
        from core.lyrics import save_lyrics
        from core.user_storage import select_user
        select_user("alice")
        save_lyrics(self.ids[0], "[00:01]Oi")
        self.assertTrue(self.call("GET", f"/tracks/{self.ids[0]}/lyrics")["synced"])

    def test_similar(self):
        rows = self.call("GET", f"/tracks/{self.ids[0]}/similar")
        self.assertIsInstance(rows, list)
        link = self.call("POST", "/tracks/links", 201, json={"url": "https://example.org/b", "title": "B"})
        self.call("GET", f"/tracks/{link['id']}/similar", 400)
