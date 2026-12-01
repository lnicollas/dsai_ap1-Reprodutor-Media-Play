from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import uuid

from ui import browser_player
from storage_case import StorageCase
from core.user_storage import user_directory
from core.listening_history import history_state
from core.library import save_library
from core.user_storage import select_user


class BrowserQueueTests(StorageCase):
    def test_component_excludes_even_directly_injected_external_record(self):
        path = Path(self.root) / "local.wav"
        path.write_bytes(b"local audio fixture")
        local = dict(_queue_id="local_entry", id="local", filepath=str(path), title="Local")
        external = dict(id="link", source_type="external", filepath=str(path),
                        external_url="https://example.org/track")
        player = SimpleNamespace(
            queue=[external, local], get_current_track=lambda: local,
            queue_version=1, command_version=1, is_playing=True, is_paused=False,
            _paused_at_pos=0, volume=.8, repeat_mode="off",
        )
        with patch.object(browser_player, "_component", return_value=None) as component:
            browser_player.render_browser_player(player)
        sent = component.call_args.kwargs
        self.assertEqual([track["id"] for track in sent["queue"]], ["local"])
        self.assertTrue(sent["queue"][0]["src"].startswith("data:audio/wav;base64,"))

    def test_navidrome_track_uses_gateway_source_and_shows_warning(self):
        from core import navidrome_browser as browser
        from core.i18n import t

        remote = dict(
            _queue_id="remote_entry", id="navidrome:abc123:t1", source_type="navidrome",
            platform="Navidrome", remote_id="t1", connection_fingerprint="abc123",
            title="Remota", artist="Ana", duration=100,
        )
        player = SimpleNamespace(
            queue=[remote], get_current_track=lambda: remote,
            queue_version=2, command_version=2, is_playing=True, is_paused=False,
            _paused_at_pos=0, volume=.8, repeat_mode="off",
        )
        source = {"src": "http://127.0.0.1:8000/navidrome/stream/opaco", "fallback": False,
                  "warning": browser.MSG_API_UNAVAILABLE}
        with patch.object(browser_player.st, "session_state", {"identity": "alice"}), \
                patch.object(browser_player.remote_browser, "browser_source", return_value=source) as get_source, \
                patch.object(browser_player.st, "warning") as warning, \
                patch.object(browser_player, "_component", return_value=None) as component:
            browser_player.render_browser_player(player)
        sent = component.call_args.kwargs["queue"]
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["src"], source["src"])
        self.assertEqual(get_source.call_args.args[0]["id"], remote["id"])
        self.assertEqual(get_source.call_args.args[1], "alice")
        warning.assert_any_call(t(browser.MSG_API_UNAVAILABLE))

    def test_render_restores_authenticated_context_before_loading_history(self):
        player = SimpleNamespace(
            queue=[], get_current_track=lambda: None, queue_version=0,
            command_version=0, is_playing=False, is_paused=False,
            _paused_at_pos=0, volume=.8, repeat_mode="off",
        )
        with patch.object(browser_player.st, "session_state", {"identity": "alice"}):
            with patch.object(browser_player, "_component", return_value=None) as component:
                browser_player.render_browser_player(player)
        self.assertIsNotNone(user_directory())
        self.assertEqual(component.call_args.kwargs["history_generation"], history_state()["generation"])


class BrowserEventCallbackTests(StorageCase):
    def setUp(self):
        super().setUp()
        self.player = MagicMock()
        self.state = {"identity": "alice", "player": self.player}
        session = patch.object(browser_player.st, "session_state", self.state)
        session.start()
        self.addCleanup(session.stop)

    def send(self, **event):
        self.state[browser_player.TRANSPORT_KEY] = {"sequence": 1, "kind": "transport", **event}
        browser_player.handle_browser_event()

    def confirmation(self):
        select_user("alice")
        path = Path(self.root) / "local.wav"
        path.write_bytes(b"local audio fixture")
        save_library([dict(id="local", filepath=str(path), title="Local", duration=30)])
        return dict(attempt_id=str(uuid.uuid4()), track_id="local", listened_seconds=6,
                    generation=history_state()["generation"])

    def test_event_is_applied_once_per_sequence(self):
        self.send(status="paused")
        self.send(status="paused")
        self.player.apply_browser_feedback.assert_called_once()
        self.assertEqual(self.state["audio_event_sequence"], 1)

    def test_missing_player_or_invalid_event_is_ignored(self):
        self.state[browser_player.TRANSPORT_KEY] = "not an event"
        browser_player.handle_browser_event()
        del self.state["player"]
        self.send(status="playing")
        self.player.apply_browser_feedback.assert_not_called()

    def test_confirmation_is_recorded_and_acknowledged(self):
        confirmation = self.confirmation()
        self.send(kind="history", history=[confirmation, "invalid", {"attempt_id": 3}])
        self.assertEqual(self.state["history_acknowledgements"], [confirmation["attempt_id"]])
        self.assertEqual(len(history_state()["events"]), 1)

    def test_history_write_error_is_shown_by_the_player(self):
        confirmation = self.confirmation()
        with patch.object(browser_player, "record_confirmation", side_effect=ValueError("disk full")):
            self.send(kind="history", history=[confirmation])
        self.assertEqual(self.state["history_error"], "disk full")
        player = SimpleNamespace(
            queue=[], get_current_track=lambda: None, queue_version=0,
            command_version=0, is_playing=False, is_paused=False,
            _paused_at_pos=0, volume=.8, repeat_mode="off",
        )
        with patch.object(browser_player, "_component", return_value=None), \
                patch.object(browser_player.st, "error") as error:
            browser_player.render_browser_player(player)
        error.assert_called_once_with("disk full")
        self.assertNotIn("history_error", self.state)

    def test_history_is_live_only_on_history_page(self):
        player = SimpleNamespace(
            queue=[], get_current_track=lambda: None, queue_version=0,
            command_version=0, is_playing=False, is_paused=False,
            _paused_at_pos=0, volume=.8, repeat_mode="off",
        )
        for menu, live in (("🎵 Playlists", False), (browser_player.HISTORY_MENU, True)):
            self.state["navigation_menu"] = menu
            with patch.object(browser_player, "_component", return_value=None) as component:
                browser_player.render_browser_player(player)
            self.assertIs(component.call_args.kwargs["history_live"], live)
            self.assertIs(component.call_args.kwargs["on_change"], browser_player.handle_browser_event)


class BrowserLyricsTests(StorageCase):
    def test_component_receives_lyrics_per_track(self):
        from core.lyrics import save_lyrics
        path = Path(self.root) / "local.wav"
        path.write_bytes(b"local audio fixture")
        track = dict(_queue_id="entry", id="local", filepath=str(path), title="Local")
        save_lyrics("local", "[00:01]Linha")
        player = SimpleNamespace(
            queue=[track], get_current_track=lambda: track, queue_version=1, command_version=1,
            is_playing=False, is_paused=False, _paused_at_pos=0, volume=.8, repeat_mode="off",
        )
        with patch.object(browser_player, "_component", return_value=None) as component:
            browser_player.render_browser_player(player)
        sent = component.call_args.kwargs["queue"][0]["lyrics"]
        self.assertEqual(sent["lines"], [{"time": 1.0, "text": "Linha"}])
