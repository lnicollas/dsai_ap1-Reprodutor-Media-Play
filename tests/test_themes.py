from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

from core import themes
from core.preferences import load_preferences, save_preferences, validate_preferences
from core.user_storage import select_user
from storage_case import StorageCase

ROOT = Path(__file__).resolve().parents[1]


class ContrastTests(unittest.TestCase):
    def test_wcag_formula(self):
        self.assertAlmostEqual(themes.contrast("#000000", "#ffffff"), 21, places=2)
        self.assertAlmostEqual(themes.contrast("#777777", "#777777"), 1)
        with self.assertRaises(ValueError):
            themes.luminance("blue")

    def test_every_theme_has_readable_text(self):
        for key, theme in themes.THEMES.items():
            with self.subTest(theme=key):
                player = theme["player"]
                self.assertGreaterEqual(themes.contrast(player["fg"], player["bg"]), 4.5)
                if theme["file"]:
                    colors = themes.theme_colors(ROOT / "assets" / "themes" / theme["file"])
                    self.assertGreaterEqual(themes.contrast(colors["text"], colors["bg-dark"]), 4.5)
                    self.assertGreaterEqual(themes.contrast(colors["text"], colors["panel-bg"]), 4.5)
                    minimum = 7 if key == "contrast" else 4.5
                    self.assertGreaterEqual(themes.contrast(colors["text"], colors["bg-dark"]), minimum)

    def test_stylesheet_combinations(self):
        self.assertEqual(themes.stylesheet(), "")
        css = themes.stylesheet("contrast", 130, True)
        self.assertIn("#ffff00", css)
        self.assertIn("font-size: 130%", css)
        self.assertIn("animation: none", css)
        for args in (("neon",), ("dark", 200)):
            with self.assertRaises(ValueError):
                themes.stylesheet(*args)
        self.assertEqual(themes.player_theme("nada"), themes.THEMES["classic"]["player"])


class PreferenceTests(StorageCase):
    def test_theme_preferences(self):
        select_user("alice")
        saved = save_preferences({"theme": "sepia", "font_scale": 115, "reduce_motion": True})
        self.assertEqual((saved["theme"], load_preferences()["font_scale"]), ("sepia", 115))
        for values in ({"theme": "neon"}, {"font_scale": 101}, {"font_scale": True}, {"reduce_motion": "sim"}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                validate_preferences(values)

    def test_app_injects_theme_and_player_gets_colors(self):
        select_user("alice")
        save_preferences({"theme": "contrast"})
        app = AppTest.from_file(str(ROOT / "app.py"))
        app.session_state["identity"] = "alice"
        app.run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("#ffff00" in item.value for item in app.markdown if item.proto.allow_html))
        from ui import browser_player
        self.assertEqual(browser_player._player_theme()["accent"], "#ffff00")
