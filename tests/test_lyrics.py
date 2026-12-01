from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

from mutagen.id3 import ID3, USLT, SYLT
from mutagen.flac import FLAC

from core import lyrics
from core.user_storage import select_user, reset_user, user_directory
from audio_fixture import AudioFixtures


class ParseTests(unittest.TestCase):
    def test_parses_stamps_fractions_and_ordering(self):
        parsed = lyrics.parse_lrc("[ar:Banda]\n[00:12.50]Dois\n[00:01]Um\n[01:02.123]Três")
        self.assertTrue(parsed["synced"])
        self.assertEqual(parsed["lines"], [
            {"time": 1.0, "text": "Um"}, {"time": 12.5, "text": "Dois"}, {"time": 62.123, "text": "Três"},
        ])

    def test_repeated_stamps_offset_and_empty_lines(self):
        parsed = lyrics.parse_lrc("[offset:+500]\n\n[00:10][00:20]Refrão\n[00:15]\n")
        self.assertEqual([line["time"] for line in parsed["lines"]], [9.5, 14.5, 19.5])
        self.assertEqual(parsed["lines"][1]["text"], "")

    def test_invalid_offset_is_ignored_and_negative_times_clamped(self):
        parsed = lyrics.parse_lrc("[offset:abc]\n[00:00.10]A")
        self.assertEqual(parsed["lines"][0]["time"], 0.1)
        self.assertEqual(lyrics.parse_lrc("[offset:1000]\n[00:00.50]A")["lines"][0]["time"], 0)

    def test_plain_text_is_unsynced(self):
        parsed = lyrics.parse_lrc(b"\xef\xbb\xbfPrimeira\nSegunda")
        self.assertFalse(parsed["synced"])
        self.assertEqual([line["text"] for line in parsed["lines"]], ["Primeira", "Segunda"])

    def test_latin1_fallback_and_limits(self):
        self.assertEqual(lyrics.parse_lrc("Canção".encode("latin-1"))["lines"][0]["text"], "Canção")
        long = "\n".join(f"[00:{i % 60:02d}]{'x' * 900}" for i in range(2500))
        parsed = lyrics.parse_lrc(long)
        self.assertEqual(len(parsed["lines"]), lyrics.MAX_LINES)
        self.assertEqual(len(parsed["lines"][0]["text"]), lyrics.MAX_LINE_LENGTH)
        with self.assertRaises(ValueError):
            lyrics.decode_lyrics(b"x" * (lyrics.MAX_BYTES + 1))

    def test_active_line(self):
        lines = lyrics.parse_lrc("[00:01]A\n[00:05]B")["lines"]
        self.assertEqual(lyrics.active_line(lines, 0.5), -1)
        self.assertEqual(lyrics.active_line(lines, 3), 0)
        self.assertEqual(lyrics.active_line(lines, 9), 1)
        self.assertEqual(lyrics.active_line([{"time": None, "text": "x"}], 9), -1)


class AccountAudio(AudioFixtures):
    def setUp(self):
        super().setUp()
        self.data = tempfile.TemporaryDirectory()
        self.addCleanup(self.data.cleanup)
        environment = patch.dict(os.environ, MEDIA_PLAY_DATA=self.data.name)
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(reset_user, select_user(None))
        legacy = patch.object(lyrics, "LEGACY_LYRICS_DIR", os.path.join(self.data.name, "legacy_lyrics"))
        legacy.start()
        self.addCleanup(legacy.stop)


class SourceTests(AccountAudio):
    def test_sidecar_and_upload_priority(self):
        path = self.write("song.mp3")
        Path(path).with_suffix(".lrc").write_text("[00:02]Ao lado", encoding="utf-8")
        track = {"id": "abc", "filepath": path}
        self.assertEqual(lyrics.track_lyrics(track)["source"], "arquivo .lrc")
        lyrics.save_lyrics("abc", "[00:01]Enviada".encode())
        found = lyrics.track_lyrics(track)
        self.assertEqual((found["source"], found["lines"][0]["text"]), ("upload", "Enviada"))
        self.assertTrue(lyrics.delete_lyrics("abc"))
        self.assertFalse(lyrics.delete_lyrics("abc"))
        self.assertEqual(lyrics.track_lyrics(track)["source"], "arquivo .lrc")

    def test_upload_is_scoped_to_account_and_validated(self):
        select_user("alice")
        lyrics.save_lyrics("abc", "Letra")
        self.assertTrue((user_directory() / "lyrics" / "abc.lrc").is_file())
        select_user("bob")
        self.assertIsNone(lyrics.track_lyrics({"id": "abc", "filepath": ""}))
        with self.assertRaises(ValueError):
            lyrics.save_lyrics("../x", "Letra")
        with self.assertRaises(ValueError):
            lyrics.save_lyrics("abc", "\n\n")
        self.assertIsNone(lyrics.track_lyrics({"id": "../x"}))

    def test_sidecar_outside_account_is_ignored(self):
        path = self.write("song.wav")
        Path(path).with_suffix(".lrc").write_text("[00:02]Fora", encoding="utf-8")
        select_user("alice")
        self.assertIsNone(lyrics.track_lyrics({"id": "x", "filepath": path}))

    def test_embedded_id3_synced_and_unsynced(self):
        path = self.write("song.mp3")
        tags = ID3()
        tags.add(USLT(encoding=3, lang="por", desc="", text="Sem tempo"))
        tags.save(path)
        self.assertEqual(lyrics.track_lyrics({"id": "a", "filepath": path})["source"], "tag do arquivo")
        tags.add(SYLT(encoding=3, lang="por", format=2, type=1, text=[("Olá", 1500), ("Fim", 61000)]))
        tags.save(path)
        found = lyrics.track_lyrics({"id": "a", "filepath": path})
        self.assertEqual([line["time"] for line in found["lines"]], [1.5, 61.0])

    def test_embedded_flac_and_files_without_lyrics(self):
        path = self.write("song.flac")
        self.assertIsNone(lyrics.track_lyrics({"id": "a", "filepath": path}))
        audio = FLAC(path)
        audio["LYRICS"] = "[00:03]Vorbis"
        audio.save()
        self.assertEqual(lyrics.track_lyrics({"id": "a", "filepath": path})["lines"][0]["time"], 3)
        broken = Path(self.directory.name) / "broken.mp3"
        broken.write_bytes(b"nope")
        self.assertIsNone(lyrics.embedded_lyrics(str(broken)))


if __name__ == "__main__":
    unittest.main()


UI_SCRIPT = '''
from core.user_storage import select_user
from ui.lyrics import render_lyrics_manager
select_user("alice")
render_lyrics_manager({"id": "abc", "filepath": ""})
'''


class LyricsUITests(AccountAudio):
    def test_manager_shows_source_and_removes_upload(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_string(UI_SCRIPT).run()
        self.assertIn("Sem letra", app.caption[0].value)
        select_user("alice")
        lyrics.save_lyrics("abc", "[00:01]A\n[00:02]B")
        app.run()
        self.assertIn("sincronizada (2 linhas), fonte: upload", app.caption[0].value)
        next(b for b in app.button if b.label.startswith("🗑")).click().run()
        self.assertIn("Sem letra", app.caption[0].value)
