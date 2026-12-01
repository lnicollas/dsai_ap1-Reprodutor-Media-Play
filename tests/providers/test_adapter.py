import unittest

from core.providers.base import (
    AccessStatus,
    AuthMode,
    Capability,
    ProviderAdapter,
    ProviderDescriptor,
    SupportLevel,
)
from core.providers.errors import UnsupportedCapability

READ_CAPABILITIES = (
    Capability.CATALOG_SEARCH,
    Capability.TRACK_READ,
    Capability.ALBUM_READ,
    Capability.ARTIST_READ,
    Capability.PLAYLIST_READ,
    Capability.USER_LIBRARY_READ,
)


def descriptor(capabilities=READ_CAPABILITIES):
    return ProviderDescriptor(
        id="fake",
        name="Fake",
        support=SupportLevel.USER_LIBRARY,
        access=AccessStatus.PUBLIC,
        auth_modes=(AuthMode.NONE,),
        capabilities=capabilities,
        api_hosts=("api.example.org",),
        auth_hosts=(),
        rate_per_minute=30,
        page_size=20,
        docs_url="https://developer.example.org/docs",
    )


class FakeAdapter(ProviderAdapter):
    def __init__(self, item):
        super().__init__(item)
        self.calls = []

    def _mark(self, name, *args, **kwargs):
        self.calls.append((name, args, kwargs))
        return name

    def search(self, query, *, limit=25, cursor=None):
        self._require(Capability.CATALOG_SEARCH)
        return self._mark("search", query, limit=limit, cursor=cursor)

    def track(self, remote_id):
        self._require(Capability.TRACK_READ)
        return self._mark("track", remote_id)

    def album(self, remote_id, *, limit=25, cursor=None):
        self._require(Capability.ALBUM_READ)
        return self._mark("album", remote_id, limit=limit, cursor=cursor)

    def artist(self, remote_id):
        self._require(Capability.ARTIST_READ)
        return self._mark("artist", remote_id)

    def playlists(self, *, limit=25, cursor=None):
        self._require(Capability.PLAYLIST_READ)
        return self._mark("playlists", limit=limit, cursor=cursor)

    def playlist(self, remote_id, *, limit=25, cursor=None):
        self._require(Capability.PLAYLIST_READ)
        return self._mark("playlist", remote_id, limit=limit, cursor=cursor)

    def library(self, *, limit=25, cursor=None):
        self._require(Capability.USER_LIBRARY_READ)
        return self._mark("library", limit=limit, cursor=cursor)


class AdapterTests(unittest.TestCase):
    def test_declared_capabilities_dispatch_to_overrides(self):
        item = descriptor()
        adapter = FakeAdapter(item)
        self.assertIs(adapter.descriptor, item)
        self.assertEqual(adapter.search("ana", limit=5, cursor="c"), "search")
        self.assertEqual(adapter.track("1"), "track")
        self.assertEqual(adapter.album("2", limit=7), "album")
        self.assertEqual(adapter.artist("3"), "artist")
        self.assertEqual(adapter.playlists(), "playlists")
        self.assertEqual(adapter.playlist("4", cursor="d"), "playlist")
        self.assertEqual(adapter.library(limit=9), "library")
        self.assertEqual([call[0] for call in adapter.calls],
                         ["search", "track", "album", "artist", "playlists", "playlist", "library"])

    def test_undeclared_capability_fails_before_any_call(self):
        adapter = FakeAdapter(descriptor((Capability.CATALOG_SEARCH,)))
        self.assertEqual(adapter.search("ana"), "search")
        calls = (
            lambda: adapter.track("1"),
            lambda: adapter.album("2"),
            lambda: adapter.artist("3"),
            lambda: adapter.playlists(),
            lambda: adapter.playlist("4"),
            lambda: adapter.library(),
        )
        for call in calls:
            with self.subTest(call=call), self.assertRaises(UnsupportedCapability) as raised:
                call()
            self.assertEqual(raised.exception.code, "unsupported")
            self.assertNotIn("ana", str(raised.exception))
        self.assertEqual([call[0] for call in adapter.calls], ["search"])

    def test_declared_but_unimplemented_method_fails_loudly(self):
        item = descriptor((Capability.TRACK_READ,))
        adapter = ProviderAdapter(item)
        with self.assertRaises(NotImplementedError):
            adapter.track("1")
        with self.assertRaises(UnsupportedCapability):
            adapter.search("ana")

    def test_descriptor_is_required(self):
        for value in (None, {}, "fake", object()):
            with self.subTest(value=value), self.assertRaises(TypeError):
                FakeAdapter(value)

    def test_every_read_capability_has_a_method(self):
        methods = {
            Capability.CATALOG_SEARCH: "search",
            Capability.TRACK_READ: "track",
            Capability.ALBUM_READ: "album",
            Capability.ARTIST_READ: "artist",
            Capability.PLAYLIST_READ: "playlist",
            Capability.USER_LIBRARY_READ: "library",
        }
        self.assertEqual(set(methods), set(READ_CAPABILITIES))
        for method in methods.values():
            with self.subTest(method=method):
                self.assertTrue(callable(getattr(ProviderAdapter, method)))
        presentation = {Capability.PREVIEW, Capability.WIDGET, Capability.DEEP_LINK}
        self.assertEqual(presentation | set(READ_CAPABILITIES), set(Capability))


if __name__ == "__main__":
    unittest.main()
