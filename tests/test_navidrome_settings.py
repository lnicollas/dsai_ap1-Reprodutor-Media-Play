import os
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core import navidrome_config as config
from core.subsonic_client import AuthError
from core.user_storage import reset_user, select_user
from storage_case import StorageCase

KEY = "chave-de-teste-com-32-caracteres"
SCRIPT = """
import streamlit as st
from core.user_storage import select_user
from ui.navidrome_settings import render_navidrome_settings
st.session_state.setdefault("identity", "alice")
select_user("alice")
render_navidrome_settings()
"""


class FakeClient:
    calls = []

    def __init__(self, server, username, password):
        self.calls.append((server, username, password))

    def ping(self):
        if self.calls[-1][1] == "ruim":
            raise AuthError("Usuário ou senha do Navidrome incorretos.")
        return {"status": "ok"}


class NavidromeSettingsUITests(StorageCase):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch.dict(os.environ, MEDIA_PLAY_CREDENTIAL_KEY=KEY))
        self.stack.enter_context(patch("ui.navidrome_settings.SubsonicClient", FakeClient))
        token = select_user("alice")
        self.addCleanup(reset_user, token)
        FakeClient.calls = []

    def app(self):
        return AppTest.from_string(SCRIPT).run()

    def test_test_does_not_save_and_never_stores_secret(self):
        app = self.app()
        app.text_input[0].input("https://music.example.org")
        app.text_input[1].input("ana")
        app.text_input[2].input("segredo-muito-forte")
        app.button[0].click().run()
        self.assertTrue(any("testada com sucesso" in item.value for item in app.success))
        self.assertIsNone(config.load_connection())
        self.assertEqual(FakeClient.calls[-1], ("https://music.example.org", "ana", "segredo-muito-forte"))
        serialized = str(app.session_state)
        self.assertNotIn("segredo-muito-forte", serialized)
        self.assertNotIn("t=", serialized)

    def test_save_requires_both_confirmations(self):
        app = self.app()
        app.text_input[0].input("https://music.example.org")
        app.text_input[1].input("ana")
        app.text_input[2].input("segredo-muito-forte")
        app.button[1].click().run()
        self.assertIn("Marque a opção", app.error[0].value)
        self.assertIsNone(config.load_connection())

        app = self.app()
        app.text_input[0].input("https://music.example.org")
        app.text_input[1].input("ana")
        app.text_input[2].input("segredo-muito-forte")
        app.checkbox[0].check()
        app.button[1].click().run()
        self.assertIn("Confirme a exigência", app.error[0].value)
        self.assertIsNone(config.load_connection())

    def test_save_encrypts_and_remove_clears(self):
        app = self.app()
        app.text_input[0].input("https://music.example.org")
        app.text_input[1].input("ana")
        app.text_input[2].input("segredo-muito-forte")
        app.checkbox[0].check()
        app.checkbox[1].check()
        app.button[1].click().run()
        self.assertEqual([item.value for item in app.error], [])
        saved = config.load_connection()
        self.assertEqual(saved.server, "https://music.example.org")
        self.assertEqual(saved.password(), "segredo-muito-forte")
        self.assertNotIn("segredo-muito-forte", config._path().read_text(encoding="utf-8"))
        self.assertNotIn("segredo-muito-forte", str(app.session_state))

        app.button[0].click().run()
        self.assertIsNone(config.load_connection())

    def test_auth_error_is_translated_and_safe(self):
        app = self.app()
        app.text_input[0].input("https://music.example.org")
        app.text_input[1].input("ruim")
        app.text_input[2].input("segredo-muito-forte")
        app.button[0].click().run()
        self.assertIn("incorretos", app.error[0].value)
        self.assertNotIn("segredo-muito-forte", str(app.error))
        self.assertIsNone(config.load_connection())


if __name__ == "__main__":
    import unittest
    unittest.main()
