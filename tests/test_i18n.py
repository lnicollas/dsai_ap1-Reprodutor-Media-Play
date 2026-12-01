import json
from pathlib import Path
import sys
import unittest

from streamlit.testing.v1 import AppTest

from core import i18n
from storage_case import StorageCase

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import i18n_extract  # noqa: E402


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = i18n_extract.extract()

    def test_every_language_translates_every_key(self):
        self.assertGreater(len(self.keys), 500)
        for code in i18n.LANGUAGES:
            if code == i18n.SOURCE:
                continue
            with self.subTest(language=code):
                self.assertEqual(i18n_extract.missing(code, self.keys), [])

    def test_catalogs_are_valid_have_no_stale_keys_and_keep_placeholders(self):
        expected = set(self.keys)
        for path in sorted((ROOT / "locales").glob("*.json")):
            with self.subTest(catalog=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(set(data) - expected, set())
                for key, value in data.items():
                    self.assertEqual(i18n.placeholders(key), i18n.placeholders(value), key)
        self.assertEqual({path.stem for path in (ROOT / "locales").glob("*.json")}, set(i18n.LANGUAGES) - {"pt"})

    def test_extractor_finds_t_n_and_error_messages(self):
        source = 't("Um")\nN_("Dois")\nraise ValueError("Três")\nraise ValueError(f"{x}")\nprint("Quatro")\nt(nome)'
        self.assertEqual(i18n_extract.keys_in(source), {"Um", "Dois", "Três"})


class TranslateTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("pt")

    def test_translation_fallback_and_formatting(self):
        i18n.set_language("en")
        self.assertEqual(i18n.t("Salvar"), "Save")
        self.assertEqual(i18n.t("Conta: {name}", name="ana"), "Account: ana")
        self.assertEqual(i18n.t("Texto que não existe"), "Texto que não existe")
        self.assertEqual(i18n.t(42), "42")
        i18n.set_language("xx")
        self.assertEqual(i18n.current_language(), "pt")
        self.assertEqual(i18n.t("Salvar"), "Salvar")
        self.assertEqual(i18n.N_("Marcado"), "Marcado")

    def test_broken_translation_falls_back_to_portuguese_format(self):
        i18n.set_language("en")
        i18n.catalog.cache_clear()
        original = i18n.catalog("en")
        broken = dict(original, **{"Conta: {name}": "Account: {nome}"})
        with unittest.mock.patch.object(i18n, "catalog", lambda code: broken):
            self.assertEqual(i18n.t("Conta: {name}", name="ana"), "Conta: ana")

    def test_browser_language_and_missing_catalog(self):
        self.assertEqual(i18n.best_language("it-IT,it;q=0.9,en;q=0.8"), "it")
        self.assertEqual(i18n.best_language("en-GB"), "en")
        self.assertEqual(i18n.best_language("xh-ZA, xx"), "pt")
        self.assertEqual(i18n.best_language(None), "pt")
        self.assertEqual(i18n.catalog("pt"), {})
        with unittest.mock.patch.object(i18n, "LOCALES", ROOT / "nada"):
            i18n.catalog.cache_clear()
            self.assertEqual(i18n.catalog("de"), {})
        i18n.catalog.cache_clear()


class AppLanguageTests(StorageCase):
    def open(self, language, page=None):
        # O AppTest não conhece o format_func do app: cada página roda numa execução nova.
        app = AppTest.from_file(str(ROOT / "app.py"))
        app.session_state["identity"] = "alice"
        app.session_state["language"] = language
        if page:
            app.session_state["navigation_menu"] = page
        return app.run()

    def test_navigation_and_texts_follow_the_language(self):
        for language, label in (("en", "🎧 Now Playing"), ("de", "🎧 Läuft gerade"), ("ja", "🎧 再生中")):
            with self.subTest(language=language):
                app = self.open(language)
                self.assertEqual(len(app.exception), 0)
                navigation = app.sidebar.radio[0]
                self.assertIn(label, navigation.options)

    def test_pages_render_without_errors_in_another_language(self):
        for page in ("📚 Biblioteca de Mídias", "🎵 Playlists", "📊 Histórico", "✨ Descobrir",
                     "🎁 Retrospectiva", "🎙️ Podcasts", "🧹 Organizar", "📁 Importar Áudios"):
            with self.subTest(page=page):
                self.assertEqual(len(self.open("fr", page).exception), 0)
        app = self.open("fr", "⚙️ Configurações")
        self.assertTrue(any("Paramètres" in item.value for item in app.subheader))
        self.assertTrue(any(button.label == "Se déconnecter" for button in app.sidebar.button))

import unittest.mock  # noqa: E402

if __name__ == "__main__":
    unittest.main()


class RightToLeftTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("pt")

    def test_rtl_and_aliases(self):
        self.assertTrue(i18n.is_rtl("ar"))
        self.assertFalse(i18n.is_rtl("en"))
        i18n.set_language("pt")
        self.assertFalse(i18n.is_rtl())
        self.assertEqual(i18n.ALIASES["no"], "nb")
