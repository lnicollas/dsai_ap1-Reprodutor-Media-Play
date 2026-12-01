from dataclasses import FrozenInstanceError
import unittest

from core.providers.base import (
    AccessStatus,
    AuthMode,
    Capability,
    ProviderDescriptor,
    RemoteAlbum,
    RemoteArtist,
    RemotePage,
    RemotePlaylist,
    RemoteTrack,
    SupportLevel,
)


def descriptor(**overrides):
    values = dict(
        id="spotify",
        name="Spotify",
        support=SupportLevel.USER_LIBRARY,
        access=AccessStatus.APP_REGISTRATION,
        auth_modes=(AuthMode.OAUTH_PKCE,),
        capabilities=(Capability.CATALOG_SEARCH, Capability.USER_LIBRARY_READ),
        api_hosts=("api.spotify.com",),
        auth_hosts=("accounts.spotify.com",),
        rate_per_minute=60,
        page_size=50,
        docs_url="https://developer.spotify.com/documentation/web-api",
    )
    values.update(overrides)
    return ProviderDescriptor(**values)


class RemoteTypeTests(unittest.TestCase):
    def test_track_normalizes_fields_without_network(self):
        track = RemoteTrack(
            remote_id=123,
            title=" <b>Caf&eacute;</b>\x00 ",
            artists=["Ana", {"name": "Ana"}, "Bia"],
            album=" <i>Azul</i> ",
            duration_ms="03:02",
            url="https://CDN.Example.org:443/a",
            image_url="https://cdn.example.org/i",
            isrc="brABC1234567",
        )
        self.assertEqual(track.remote_id, "123")
        self.assertEqual(track.title, "Café")
        self.assertEqual(track.artists, ("Ana", "Bia"))
        self.assertEqual(track.album, "Azul")
        self.assertEqual(track.duration_ms, 182000)
        self.assertEqual(track.url, "https://cdn.example.org/a")
        self.assertEqual(track.isrc, "BRABC1234567")

    def test_optional_fields_default_to_none_and_records_are_frozen(self):
        track = RemoteTrack(remote_id="1", title="Song")
        self.assertIsNone(track.album)
        self.assertIsNone(track.duration_ms)
        self.assertIsNone(track.url)
        self.assertEqual(track.artists, ())
        with self.assertRaises(FrozenInstanceError):
            track.title = "Changed"

    def test_lists_become_tuples(self):
        album = RemoteAlbum(remote_id="1", title="Album", artists=["Ana", "Bia"])
        playlist = RemotePlaylist(remote_id="1", name="List")
        artist = RemoteArtist(remote_id="1", name="Ana")
        self.assertIsInstance(album.artists, tuple)
        self.assertEqual(album.artists, ("Ana", "Bia"))
        self.assertEqual(playlist.name, "List")
        self.assertEqual(artist.name, "Ana")

    def test_required_and_optional_values_are_validated(self):
        for build in (
            lambda: RemoteTrack(remote_id="", title="Song"),
            lambda: RemoteTrack(remote_id="a b", title="Song"),
            lambda: RemoteTrack(remote_id="1", title="   "),
            lambda: RemoteTrack(remote_id="1", title="Song", url="http://cdn.example.org/a"),
            lambda: RemoteTrack(remote_id="1", title="Song", image_url="https://127.0.0.1/a"),
            lambda: RemoteAlbum(remote_id="1", title="Album", track_count=-1),
            lambda: RemotePlaylist(remote_id="1", name="List", track_count=True),
        ):
            with self.subTest(build=build), self.assertRaises(ValueError):
                build()

    def test_invalid_dates_are_dropped_instead_of_invented(self):
        album = RemoteAlbum(remote_id="1", title="Album", release_date="2023-02-29")
        self.assertIsNone(album.release_date)
        valid = RemoteAlbum(remote_id="1", title="Album", release_date="2024-02")
        self.assertEqual(valid.release_date, "2024-02")

    def test_page_is_empty_by_default_and_validates_cursor_and_total(self):
        page = RemotePage()
        self.assertEqual(page.items, ())
        self.assertIsNone(page.next_cursor)
        self.assertIsNone(page.total)
        tracks = RemotePage(items=[RemoteTrack(remote_id="1", title="Song")], next_cursor="abc", total=1)
        self.assertEqual(len(tracks.items), 1)
        for build in (
            lambda: RemotePage(next_cursor="a b"),
            lambda: RemotePage(total=-1),
            lambda: RemotePage(items=[None]),
            lambda: RemotePage(items="not-a-list"),
        ):
            with self.subTest(build=build), self.assertRaises(ValueError):
                build()


class DescriptorTests(unittest.TestCase):
    def test_valid_descriptor_is_immutable_and_keeps_enabled_state_explicit(self):
        item = descriptor(capabilities=())
        self.assertFalse(item.enabled)
        self.assertIs(item.support, SupportLevel.USER_LIBRARY)
        with self.assertRaises(FrozenInstanceError):
            item.id = "other"
        self.assertTrue(descriptor(capabilities=(Capability.DEEP_LINK,)).enabled)

    def test_link_only_rejects_anything_but_deep_link(self):
        with self.assertRaises(ValueError):
            descriptor(
                support=SupportLevel.LINK_ONLY,
                capabilities=(Capability.CATALOG_SEARCH,),
                auth_modes=(AuthMode.NONE,),
                api_hosts=(),
                auth_hosts=(),
            )

    def test_access_and_support_invariants(self):
        for overrides in (
            {"access": AccessStatus.NO_PUBLIC_API},
            {"access": AccessStatus.PARTNER_APPROVAL},
            {"support": SupportLevel.CATALOG, "capabilities": (Capability.USER_LIBRARY_READ,)},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                descriptor(**overrides)

    def test_hosts_rates_pages_and_docs_are_strict(self):
        for overrides in (
            {"id": "Spotify"},
            {"id": ""},
            {"name": "   "},
            {"capabilities": (Capability.TRACK_READ, Capability.TRACK_READ)},
            {"auth_modes": (AuthMode.OAUTH_PKCE, AuthMode.OAUTH_PKCE)},
            {"auth_modes": (AuthMode.NONE, AuthMode.OAUTH_PKCE)},
            {"auth_modes": ()},
            {"api_hosts": ("https://api.spotify.com",)},
            {"api_hosts": ("api.spotify.com:443",)},
            {"api_hosts": ("API.spotify.com",)},
            {"api_hosts": ("api.spotify.com/path",)},
            {"api_hosts": ("api.spotify.com", "api.spotify.com")},
            {"rate_per_minute": 0},
            {"rate_per_minute": 601},
            {"rate_per_minute": True},
            {"page_size": 0},
            {"page_size": 101},
            {"docs_url": "http://developer.spotify.com"},
            {"docs_url": "https://127.0.0.1/docs"},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                descriptor(**overrides)

    def test_no_playback_capability_exists(self):
        values = {capability.value for capability in Capability}
        self.assertFalse(any("playback" in value or "stream" in value for value in values))
        self.assertEqual(
            values,
            {
                "catalog_search", "track_read", "album_read", "artist_read",
                "playlist_read", "user_library_read", "preview", "widget", "deep_link",
            },
        )


if __name__ == "__main__":
    unittest.main()
