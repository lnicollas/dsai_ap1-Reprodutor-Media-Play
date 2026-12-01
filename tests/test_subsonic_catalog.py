import unittest

from core import subsonic_catalog as catalog


class FakeClient:
    def __init__(self, envelopes):
        self.envelopes = dict(envelopes)
        self.calls = []

    def json(self, method, params=None):
        params = dict(params or {})
        self.calls.append((method, params))
        if method == "getAlbumList2":
            albums = self.envelopes[method]["albumList2"].get("album", [])
            offset = params.get("offset", 0)
            size = params.get("size", 50)
            return {"albumList2": {"album": albums[offset:offset + size]}}
        return self.envelopes[method]


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.artists = {"artists": {"artist": [
            {"id": "a2", "name": "Zeca"}, {"id": "a1", "name": "Ana", "albumCount": 3},
        ]}}
        self.albums = {"albumList2": {"album": [
            {"id": "b1", "name": "Primeiro"}, {"id": "b2", "name": "Segundo", "year": "2020"},
        ]}}
        self.songs = {"album": {"song": [
            {"id": "t1", "title": "Uma", "artist": "Ana", "duration": 120},
            {"id": "t2", "title": "Duas", "track": 2},
        ]}}
        self.playlists = {"playlists": {"playlist": [
            {"id": "p1", "name": "Favoritas", "songCount": 2},
        ]}}
        self.playlist = {"playlist": {"id": "p1", "song": [
            {"id": "t2", "title": "Duas"}, {"id": "t1", "title": "Uma"},
        ]}}
        self.client = FakeClient({
            "getArtists": self.artists, "getAlbumList2": self.albums,
            "getAlbum": self.songs, "getSearch3": {"searchResults3": {"song": self.songs["album"]["song"]}},
            "getPlaylists": self.playlists, "getPlaylist": self.playlist,
        })

    def test_artists_sorted_and_paginated(self):
        first = catalog.artists(self.client, offset=0, size=1)
        self.assertEqual(first.items[0]["remote_id"], "a1")
        self.assertEqual(first.items[0]["album_count"], 3)
        self.assertEqual(first.next_offset, 1)
        second = catalog.artists(self.client, offset=1, size=1)
        self.assertEqual(second.items[0]["name"], "Zeca")
        self.assertIsNone(second.next_offset)
        self.assertNotIn("coverArt", repr(first))

    def test_albums_use_server_side_pagination(self):
        page = catalog.albums(self.client, offset=1, size=1)
        self.assertEqual(self.client.calls[-1], ("getAlbumList2", {"type": "alphabetical", "offset": 1, "size": 1}))
        self.assertEqual(page.items[0]["remote_id"], "b2")
        self.assertEqual(page.items[0]["year"], 2020)
        self.assertEqual(page.next_offset, 2)

    def test_tracks_and_playlist_order(self):
        page = catalog.album_tracks(self.client, "b1", size=1)
        self.assertEqual(self.client.calls[-1], ("getAlbum", {"id": "b1"}))
        self.assertEqual(page.items[0]["title"], "Uma")
        self.assertEqual(page.total, 2)
        listed = catalog.playlist_tracks(self.client, "p1")
        self.assertEqual([item["remote_id"] for item in listed.items], ["t2", "t1"])

    def test_search_uses_song_counts(self):
        page = catalog.search(self.client, "ana", offset=0, size=2)
        self.assertEqual(self.client.calls[-1][0], "getSearch3")
        self.assertEqual(self.client.calls[-1][1]["songCount"], 2)
        self.assertEqual(self.client.calls[-1][1]["query"], "ana")
        self.assertEqual(len(page.items), 2)
        self.assertEqual(page.next_offset, 2)

    def test_playlists_normalized(self):
        page = catalog.playlists(self.client)
        self.assertEqual(page.items[0]["name"], "Favoritas")
        self.assertEqual(page.items[0]["song_count"], 2)

    def test_missing_fields_are_tolerated(self):
        client = FakeClient({
            "getArtists": {"artists": {"artist": [{"id": "x"}]}},
            "getAlbumList2": {"albumList2": {}},
            "getAlbum": {"album": {"song": [{"id": "y"}]}},
            "getSearch3": {"searchResults3": {}},
            "getPlaylists": {"playlists": {}},
            "getPlaylist": {"playlist": {}},
        })
        self.assertEqual(catalog.artists(client).items[0]["name"], "Artista")
        self.assertEqual(catalog.album_tracks(client, "x").items[0]["album"], "Álbum")
        self.assertEqual(catalog.playlists(client).total, 0)
        self.assertEqual(catalog.albums(client).total, 0)

    def test_rejects_bad_pages_ids_and_queries(self):
        for kwargs in ({"offset": -1}, {"size": 0}, {"size": 101}, {"offset": 100 * 100}):
            with self.subTest(kwargs=kwargs), self.assertRaises(catalog.CatalogError):
                catalog.artists(self.client, **kwargs)
        with self.assertRaises(catalog.CatalogError) as bad_id:
            catalog.album_tracks(self.client, "")
        self.assertEqual(str(bad_id.exception), catalog.MSG_BAD_ID)
        with self.assertRaises(catalog.CatalogError):
            catalog.search(self.client, "  ")


if __name__ == "__main__":
    unittest.main()
