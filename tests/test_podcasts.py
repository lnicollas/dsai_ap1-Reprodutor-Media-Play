import os
import socket
from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core import podcasts, podcast_feed
from core.user_storage import select_user
from podcast_fixture import RSS, FakeNetwork
from storage_case import StorageCase

FEED = "https://feeds.example.com/conversas.xml"
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><title>Atom Cast</title>
<author><name>Ana</name></author><logo>https://x.example.com/l.png</logo>
<entry><id>a1</id><title>Primeiro</title><published>2026-11-01T10:00:00Z</published>
<summary>Oi</summary><link rel="enclosure" href="https://x.example.com/a1.ogg" type="audio/ogg"/></entry>
<entry><id>a2</id><title>Sem anexo</title><link href="https://x.example.com/page"/></entry></feed>"""


class ParserTests(unittest.TestCase):
    def test_rss(self):
        feed = podcasts.parse_feed(RSS)
        self.assertEqual((feed["title"], feed["author"], feed["description"]), ("Conversas", "Equipe", "Um podcast"))
        self.assertEqual(feed["image"], "https://cdn.example.com/capa.jpg")
        self.assertEqual([e["title"] for e in feed["episodes"]], ["Ep 2", "Ep 1"])
        self.assertEqual([e["duration"] for e in feed["episodes"]], [3570, 3600])
        self.assertEqual(feed["episodes"][1]["published"], "2026-11-02T10:00:00+00:00")

    def test_atom_and_unknown_formats(self):
        feed = podcasts.parse_feed(ATOM)
        self.assertEqual((feed["title"], feed["author"], len(feed["episodes"])), ("Atom Cast", "Ana", 1))
        self.assertEqual(feed["episodes"][0]["audio_type"], "audio/ogg")
        for content in (b"<html></html>", b"<rss></rss>", b"nope", b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>',
                        b"x" * (podcasts.FEED_LIMIT + 1)):
            with self.subTest(content=content[:20]), self.assertRaises(podcasts.FeedError):
                podcasts.parse_feed(content)

    def test_durations_dates_and_text(self):
        for value, expected in (("3600", 3600), ("90.5", 90), ("01:30", 90), ("1:02:03", 3723), ("", 0), ("abc", 0)):
            self.assertEqual(podcasts.parse_duration(value), expected)
        self.assertEqual(podcast_feed._date("ontem"), "")
        self.assertEqual(podcast_feed._date("2026-11-01T10:00:00"), "2026-11-01T10:00:00+00:00")
        self.assertEqual(podcasts.plain_text("<p>a</p><p>b &amp; c</p>"), "a\nb & c")


class NetworkTests(unittest.TestCase):
    def test_url_validation(self):
        for url in ("http://x.com/f", "https://user:pw@x.com/f", "https://x.com:8443/f", "https://127.0.0.1/f", "", None):
            with self.subTest(url=url), self.assertRaises(podcasts.FeedError):
                podcasts.validate_url(url)

    def test_private_addresses_are_blocked(self):
        def resolve(address):
            return lambda *args, **kwargs: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))]
        with patch("socket.getaddrinfo", resolve("10.0.0.5")), self.assertRaisesRegex(podcasts.FeedError, "privada"):
            podcast_feed._public_host("intranet.example.com")
        with patch("socket.getaddrinfo", resolve("93.184.216.34")):
            podcast_feed._public_host("example.com")
        with patch("socket.getaddrinfo", side_effect=socket.gaierror), self.assertRaises(podcasts.FeedError):
            podcast_feed._public_host("nada.invalid")

    def test_redirects_are_revalidated_and_limited(self):
        network = FakeNetwork({
            "https://a.example.com/f": (302, {"Location": "/g"}, b""),
            "https://a.example.com/g": (301, {"Location": "http://b.example.com/f"}, b""),
        })
        network.start(self)
        with self.assertRaisesRegex(podcasts.FeedError, "https"):
            podcasts.fetch("https://a.example.com/f", 100)
        loop = FakeNetwork({"https://a.example.com/l": (302, {"Location": "https://a.example.com/l"}, b"")})
        with patch("core.podcast_feed._open", loop), self.assertRaisesRegex(podcasts.FeedError, "demais"):
            podcasts.fetch("https://a.example.com/l", 100)
        empty = FakeNetwork({"https://a.example.com/e": (302, {}, b"")})
        with patch("core.podcast_feed._open", empty), self.assertRaises(podcasts.FeedError):
            podcasts.fetch("https://a.example.com/e", 100)

    def test_size_limits(self):
        FakeNetwork({
            "https://a.example.com/big": (200, {"Content-Length": "500"}, b""),
            "https://a.example.com/lie": (200, {}, b"x" * 500),
            "https://a.example.com/ok": (200, {"Content-Type": "audio/mpeg; x=1"}, b"abc"),
        }).start(self)
        for path in ("big", "lie"):
            with self.assertRaisesRegex(podcasts.FeedError, "limite"):
                podcasts.fetch(f"https://a.example.com/{path}", 100)
        self.assertEqual(podcasts.fetch("https://a.example.com/ok", 100), (b"abc", "audio/mpeg"))


class PodcastAccount(StorageCase):
    def setUp(self):
        super().setUp()
        select_user("alice")
        self.network = FakeNetwork({
            FEED: (200, {}, RSS),
            "https://cdn.example.com/ep1.mp3": (200, {"Content-Type": "audio/mpeg"}, b"ID3 fake audio"),
            "https://cdn.example.com/ep2.m4a": (200, {"Content-Type": "application/octet-stream"}, b"m4a"),
        })
        self.network.start(self)
        self.feed = podcasts.subscribe(FEED)

    def episode(self, title):
        feed = podcasts.load_podcasts()[0]
        return feed, next(e for e in feed["episodes"] if e["title"] == title)


class SubscriptionTests(PodcastAccount):
    def test_subscribe_refresh_keeps_progress(self):
        with self.assertRaisesRegex(podcasts.FeedError, "já assina"):
            podcasts.subscribe(FEED)
        _, first = self.episode("Ep 1")
        podcasts.save_progress(first["id"], 120)
        podcasts.refresh(self.feed["id"])
        self.assertEqual(self.episode("Ep 1")[1]["position"], 120)
        with self.assertRaises(podcasts.FeedError):
            podcasts.refresh("missing")

    def test_download_play_track_and_delete(self):
        _, first = self.episode("Ep 1")
        with self.assertRaises(podcasts.FeedError):
            podcasts.episode_track(*self.episode("Ep 1"))
        podcasts.download(first["id"])
        podcasts.download(self.episode("Ep 2")[1]["id"])
        feed, first = self.episode("Ep 1")
        track = podcasts.episode_track(feed, first)
        self.assertTrue(Path(track["filepath"]).is_file())
        self.assertEqual((track["mime_type"], track["podcast"]), ("audio/mpeg", True))
        self.assertTrue(podcasts.episode_track(*self.episode("Ep 2"))["filepath"].endswith(".m4a"))
        podcasts.delete_download(first["id"])
        self.assertFalse(Path(track["filepath"]).exists())
        self.assertEqual(self.episode("Ep 1")[1]["file"], "")

    def test_unknown_audio_type_is_rejected(self):
        feed = podcasts.load_podcasts()
        feed[0]["episodes"][0]["audio_url"] = "https://cdn.example.com/x.wma"
        feed[0]["episodes"][0]["audio_type"] = ""
        podcasts._save(feed)
        self.network.routes["https://cdn.example.com/x.wma"] = (200, {"Content-Type": "video/x"}, b"x")
        with self.assertRaisesRegex(podcasts.FeedError, "não suportado"):
            podcasts.download(feed[0]["episodes"][0]["id"])
        folder = podcasts._root() / self.feed["id"]
        self.assertEqual(list(folder.iterdir()), [])

    def test_progress_and_listened(self):
        _, first = self.episode("Ep 1")
        self.assertEqual(podcasts.status(first), "new")
        podcasts.save_progress(first["id"], 600)
        self.assertEqual(podcasts.status(self.episode("Ep 1")[1]), "in_progress")
        podcasts.save_progress(first["id"], 3580)
        self.assertEqual(podcasts.status(self.episode("Ep 1")[1]), "listened")
        podcasts.set_listened(first["id"], False)
        self.assertEqual(podcasts.status(self.episode("Ep 1")[1]), "new")
        self.assertIsNone(podcasts.save_progress("missing", 1))
        self.assertIsNone(podcasts.save_progress(first["id"], "x"))
        self.assertFalse(podcasts.finished(10, 0))

    def test_unsubscribe_removes_files_and_accounts_are_isolated(self):
        podcasts.download(self.episode("Ep 1")[1]["id"])
        select_user("bob")
        self.assertEqual(podcasts.load_podcasts(), [])
        select_user("alice")
        podcasts.unsubscribe(self.feed["id"])
        self.assertEqual(podcasts.load_podcasts(), [])
        self.assertFalse((podcasts._root() / self.feed["id"]).exists())

    def test_damaged_state_reads_as_empty(self):
        podcasts._state_path().write_text("{", encoding="utf-8")
        self.assertEqual(podcasts.load_podcasts(), [])


UI_SCRIPT = '''
import streamlit as st
from core.user_storage import select_user
from core.player import AudioPlayer
from ui.podcasts import render_podcasts
select_user("alice")
if "player" not in st.session_state:
    st.session_state.player = AudioPlayer(browser=True)
render_podcasts(st.session_state.player)
'''


class PodcastUITests(PodcastAccount):
    def test_page_download_play_resume_and_mark(self):
        app = AppTest.from_string(UI_SCRIPT).run()
        _, first = self.episode("Ep 1")
        app.button(key=f"pod_download_{first['id']}").click().run()
        select_user("alice")
        podcasts.save_progress(first["id"], 90)
        app.run()
        app.radio(key="podcast_filter").set_value("Todos").run()
        play = app.button(key=f"pod_play_{first['id']}")
        self.assertEqual(play.label, "▶ Retomar")
        play.click().run()
        player = app.session_state.player
        self.assertEqual((player.get_current_track()["id"], player._paused_at_pos), (first["id"], 90))
        app.button(key=f"pod_mark_{first['id']}").click().run()
        select_user("alice")
        self.assertTrue(self.episode("Ep 1")[1]["listened"])
        app.text_input(key="podcast_url").input("http://inseguro.example.com/f")
        app.button[0].click().run()
        self.assertIn("https://", app.error[0].value)
        self.assertEqual(len(app.exception), 0)


class PlayerProgressTests(PodcastAccount):
    def test_browser_events_store_resume_point(self):
        from types import SimpleNamespace
        from ui import browser_player
        podcasts.download(self.episode("Ep 1")[1]["id"])
        track = podcasts.episode_track(*self.episode("Ep 1"))
        player = SimpleNamespace(get_current_track=lambda: track)
        state = {}
        with patch.object(browser_player.st, "session_state", state):
            browser_player._save_podcast_progress(player, {"position": 100, "status": "playing"})
            browser_player._save_podcast_progress(player, {"position": 102, "status": "playing"})
            self.assertEqual(self.episode("Ep 1")[1]["position"], 100)
            browser_player._save_podcast_progress(player, {"position": 102, "status": "paused"})
            self.assertEqual(self.episode("Ep 1")[1]["position"], 102)
            browser_player._save_podcast_progress(player, {"position": "x"})
            browser_player._save_podcast_progress(SimpleNamespace(get_current_track=lambda: {"id": "a"}), {"position": 1})
        self.assertEqual(browser_player._mime(track, track["filepath"]), "audio/mpeg")
