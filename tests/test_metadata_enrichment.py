import unittest

from core import metadata_enrichment as enrichment
from core.user_storage import reset_user, select_user
from storage_case import StorageCase

RECORDING = "8f2b0e6c-4a6a-4d2e-8f55-4a7c6f0f1b22"
OTHER = "3f3b32d2-3d3f-4d0a-9d19-1d62c2cc0a11"
RELEASE_A = "1c1b32d2-3d3f-4d0a-9d19-1d62c2cc0a11"
RELEASE_B = "2c2b32d2-3d3f-4d0a-9d19-1d62c2cc0a11"


def result():
    return {
        "source": "MusicBrainz",
        "recordings": [{
            "id": RECORDING,
            "title": "Música certa",
            "artist": "Banda certa",
            "score": 100,
            "isrcs": ["BRABC240001"],
            "url": f"https://musicbrainz.org/recording/{RECORDING}",
            "releases": [
                {"id": RELEASE_A, "title": "Álbum A", "artist": "Banda A", "year": "2020", "country": "BR"},
                {"id": RELEASE_B, "title": "Álbum B", "artist": "Banda B", "year": "2024", "country": "US"},
            ],
        }],
    }


class FakeClient:
    def __init__(self, payload=None):
        self.payload = payload or result()
        self.search_calls = 0
        self.lookup_calls = []

    def search_recordings(self, title, artist, limit=10, cancel=None):
        self.search_calls += 1
        return self.payload

    def lookup_recording(self, recording_id, cancel=None):
        self.lookup_calls.append(recording_id)
        return self.payload


class EnrichmentTests(StorageCase):
    def setUp(self):
        super().setUp()
        token = select_user("alice")
        self.addCleanup(reset_user, token)
        self.track = {"id": "a", "title": "Musica", "artist": "Banda", "album": "Velho", "year": "1999"}
        enrichment.clear_cache()

    def test_search_uses_cache_until_it_is_cleared(self):
        client = FakeClient()
        first = enrichment.search(self.track, client=client)
        second = enrichment.search(self.track, client=client)
        self.assertEqual((first["from_cache"], second["from_cache"]), (False, True))
        self.assertEqual(client.search_calls, 1)
        self.assertEqual(enrichment.clear_cache(), 1)
        self.assertFalse(enrichment.search(self.track, client=client)["from_cache"])
        self.assertEqual(client.search_calls, 2)

    def test_identifier_search_uses_lookup(self):
        client = FakeClient()
        track = dict(self.track, identifiers={"musicbrainz_recording_id": RECORDING})
        enrichment.search(track, client=client)
        self.assertEqual(client.lookup_calls, [RECORDING])
        self.assertEqual(client.search_calls, 0)
        with self.assertRaises(ValueError):
            enrichment.search({"id": "x"}, client=client)

    def test_cache_is_private_to_each_account(self):
        client = FakeClient()
        enrichment.search(self.track, client=client)
        bob = select_user("bob")
        try:
            self.assertFalse(enrichment.search(self.track, client=client)["from_cache"])
        finally:
            reset_user(bob)
        self.assertTrue(enrichment.search(self.track, client=client)["from_cache"])

    def test_selection_requires_explicit_release_and_diff_is_field_based(self):
        payload = result()
        with self.assertRaises(ValueError):
            enrichment.select_candidate(payload, RECORDING)
        selection = enrichment.select_candidate(payload, RECORDING, RELEASE_B)
        self.assertEqual(selection["values"]["album"], "Álbum B")
        self.assertEqual(selection["values"]["year"], "2024")
        self.assertEqual(selection["identifiers"]["isrc"], "BRABC240001")
        self.assertTrue(selection["cover_url"].endswith(RELEASE_B))
        with self.assertRaises(ValueError):
            enrichment.select_candidate(payload, OTHER, RELEASE_A)
        with self.assertRaises(ValueError):
            enrichment.select_candidate(payload, RECORDING, "missing")

        track = dict(self.track, title="Música certa", genre="Rock", track_number="1")
        changes = enrichment.field_diff(track, selection)
        fields = {change["field"] for change in changes}
        self.assertEqual(fields, {"artist", "album", "album_artist", "year"})
        self.assertNotIn("genre", fields)
        self.assertNotIn("track_number", fields)
        self.assertEqual(
            enrichment.confirmed_values(changes, ["album", "genre"]),
            {"album": "Álbum B"},
        )

    def test_cover_change_and_identifier_summary(self):
        selection = enrichment.select_candidate(result(), RECORDING, RELEASE_A)
        changes = enrichment.field_diff(self.track, selection, cover_available=True)
        self.assertEqual(changes[-1]["field"], "cover")
        summary = enrichment.identifier_summary(selection)
        self.assertIn("musicbrainz_recording_id", summary)
        self.assertIn("isrc", summary)


if __name__ == "__main__":
    unittest.main()
