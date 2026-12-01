import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mutagen.flac import FLAC
from mutagen.id3 import ID3, TXXX
from streamlit.testing.v1 import AppTest

from core import audio_settings
from core.library import load_library, save_library
from core.user_storage import select_user, reset_user, user_directory
from audio_fixture import AudioFixtures


class AccountCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = patch.dict(os.environ, MEDIA_PLAY_DATA=directory.name)
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(reset_user, select_user("alice"))


class SettingsTests(AccountCase):
    def test_defaults_when_missing_or_damaged(self):
        self.assertEqual(audio_settings.load_audio_settings(), audio_settings.DEFAULTS)
        path = user_directory() / "audio_settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{broken", encoding="utf-8")
        self.assertEqual(audio_settings.load_audio_settings(), audio_settings.DEFAULTS)
        self.assertEqual(path.read_text(encoding="utf-8"), "{broken")

    def test_save_validates_and_isolates_accounts(self):
        saved = audio_settings.save_audio_settings({"eq": [6, 4, 0, 0, 0], "normalize": True, "fade_seconds": 3})
        self.assertEqual(audio_settings.load_audio_settings(), saved)
        self.assertFalse(audio_settings.is_default(saved))
        self.assertEqual(audio_settings.preset_name(saved["eq"]), "Graves")
        select_user("bob")
        self.assertTrue(audio_settings.is_default(audio_settings.load_audio_settings()))

    def test_invalid_values_are_rejected(self):
        for settings in (
            None, {"eq": [0] * 4}, {"eq": [13, 0, 0, 0, 0]}, {"eq": [True, 0, 0, 0, 0]},
            {"eq": [float("nan"), 0, 0, 0, 0]}, {"normalize": "sim"}, {"fade_seconds": 20},
        ):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                audio_settings.validate_settings(settings)
        self.assertEqual(audio_settings.preset_name([1, 1, 1, 1, 1]), "Personalizado")

    def test_track_gain_is_saved_in_library(self):
        save_library([{"id": "a", "title": "A"}])
        self.assertTrue(audio_settings.set_track_gain("a", -3.5))
        self.assertFalse(audio_settings.set_track_gain("missing", 1))
        self.assertEqual(audio_settings.track_gain(load_library()[0]), -3.5)
        self.assertEqual(audio_settings.track_gain({"gain_db": "x"}), 0)
        with self.assertRaises(ValueError):
            audio_settings.set_track_gain("a", 40)


class ReplayGainTests(AudioFixtures):
    def test_reads_id3_and_flac_tags(self):
        mp3 = self.write("a.mp3")
        tags = ID3()
        tags.add(TXXX(encoding=3, desc="REPLAYGAIN_TRACK_GAIN", text=["-6.20 dB"]))
        tags.save(mp3)
        self.assertEqual(audio_settings.replaygain_db(mp3), -6.2)
        flac = self.write("a.flac")
        self.assertIsNone(audio_settings.replaygain_db(flac))
        audio = FLAC(flac)
        audio["REPLAYGAIN_TRACK_GAIN"] = "+30 dB"
        audio.save()
        self.assertEqual(audio_settings.replaygain_db(flac), 12)

    def test_files_without_gain(self):
        self.assertIsNone(audio_settings.replaygain_db(self.write("a.wav")))
        self.assertIsNone(audio_settings.replaygain_db(str(Path(self.directory.name) / "missing.mp3")))
        broken = Path(self.directory.name) / "broken.mp3"
        broken.write_bytes(b"x")
        self.assertIsNone(audio_settings.replaygain_db(str(broken)))
        self.assertIsNone(audio_settings._parse_gain("alto"))


UI_SCRIPT = '''
import streamlit as st
from core.user_storage import select_user
from ui.audio_settings import render_audio_settings
select_user("alice")
render_audio_settings({"id": "a", "title": "A"})
'''


class AudioSettingsUITests(AccountCase):
    def test_preset_form_and_track_gain(self):
        save_library([{"id": "a", "title": "A"}])
        app = AppTest.from_string(UI_SCRIPT).run()
        app.selectbox(key="eq_preset").set_value("Rock").run()
        self.assertEqual(app.slider(key="eq_60 Hz").value, 4)
        app.checkbox[0].check()
        app.button[0].click().run()
        select_user("alice")
        saved = audio_settings.load_audio_settings()
        self.assertEqual((saved["eq"], saved["normalize"]), ([4, 2, -1, 2, 4], True))
        app.slider(key="track_gain_a").set_value(2.5)
        next(b for b in app.button if b.label == "Salvar ganho da faixa").click().run()
        select_user("alice")
        self.assertEqual(load_library()[0]["gain_db"], 2.5)
        self.assertEqual(len(app.exception), 0)


if __name__ == "__main__":
    unittest.main()
