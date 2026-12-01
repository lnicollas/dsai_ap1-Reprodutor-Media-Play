import unittest

from streamlit.testing.v1 import AppTest

from core import help as guide
from core.i18n import set_language


class HelpTests(unittest.TestCase):
    def test_topics_and_fallback(self):
        portuguese = guide.topics("pt")
        english = guide.topics("en")
        self.assertEqual(len(portuguese), len(english))
        self.assertEqual(portuguese[0][1], "Primeiros passos")
        self.assertEqual(english[0][1], "Getting started")
        self.assertEqual(guide.language_folder("ko")[0], "en")
        self.assertEqual([slug for slug, _, _ in portuguese], [slug for slug, _, _ in english])

    def test_search(self):
        hits = guide.search("pt", "podcast HTTPS")
        self.assertIn("06-podcasts-radios", [slug for slug, _, _ in hits])
        self.assertEqual(guide.search("pt", "   "), [])
        self.assertEqual(guide.search("en", "zzzqqq"), [])
        self.assertTrue(any("karaoke" in line.lower() for _, _, line in guide.search("en", "karaoke")))


class HelpUITests(unittest.TestCase):
    def tearDown(self):
        set_language("pt")

    def test_page_search_and_topic(self):
        app = AppTest.from_string("from ui.help import render_help\nrender_help()").run()
        self.assertIn("Primeiros passos", app.markdown[-1].value)
        app.text_input(key="help_search").input("backup").run()
        app.button(key="help_hit_09-conta-privacidade").click().run()
        self.assertIn("# Conta e privacidade", app.markdown[-1].value)
        self.assertEqual(len(app.exception), 0)
