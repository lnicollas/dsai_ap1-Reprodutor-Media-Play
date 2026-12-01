import hashlib
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core import preferences
from core.library import save_library
from core.user_storage import (
    authenticate, change_password, delete_account, register, select_user, storage_usage, user_directory,
)
from storage_case import StorageCase

PASSWORD = "uma-senha-bem-longa"


class AccountCase(StorageCase):
    def setUp(self):
        super().setUp()
        fast = lambda password, salt: hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 1).hex()
        self.stack.enter_context(patch("core.user_storage.password_hash", fast))
        register("alice", PASSWORD)
        select_user("alice")


class PasswordTests(AccountCase):
    def test_change_password_rules(self):
        for current, new, message in ((("x" * 12), "y" * 12, "atual"), (PASSWORD, "curta", "12"), (PASSWORD, PASSWORD, "diferente")):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                change_password("alice", current, new)
        change_password("alice", PASSWORD, "outra-senha-longa")
        self.assertIsNone(authenticate("alice", PASSWORD))
        self.assertEqual(authenticate("alice", "outra-senha-longa"), "alice")

    def test_delete_account_removes_data(self):
        save_library([{"id": "a"}])
        directory = user_directory()
        with self.assertRaisesRegex(ValueError, "incorreta"):
            delete_account("alice", "errada-errada")
        delete_account("alice", PASSWORD)
        self.assertFalse(directory.exists())
        self.assertIsNone(authenticate("alice", PASSWORD))
        register("alice", PASSWORD)

    def test_storage_usage(self):
        select_user(None)
        self.assertEqual(sum(storage_usage().values()), 0)
        select_user("alice")
        (user_directory() / "media").mkdir(parents=True)
        (user_directory() / "media" / "a.mp3").write_bytes(b"x" * 10)
        save_library([])
        usage = storage_usage()
        self.assertEqual(usage["media"], 10)
        self.assertGreater(usage["data"], 0)


class PreferenceTests(AccountCase):
    def test_defaults_validation_and_merge(self):
        self.assertEqual(preferences.load_preferences(), preferences.DEFAULTS)
        saved = preferences.save_preferences({"language": "it", "page_size": 20})
        self.assertEqual((saved["language"], saved["page_size"], saved["restore_queue"]), ("it", 20, True))
        self.assertEqual(preferences.save_preferences({"restore_queue": False})["language"], "it")
        for values in ({"language": "xx"}, {"start_page": "Nada"}, {"page_size": 5}, {"page_size": True},
                       {"restore_queue": "sim"}, "x"):
            with self.subTest(values=values), self.assertRaises(ValueError):
                preferences.validate_preferences(values)


SCRIPT = '''
import streamlit as st
from core.user_storage import select_user
from ui.settings import render_settings
st.session_state.setdefault("identity", "alice")
select_user("alice")
render_settings()
'''


class SettingsUITests(AccountCase):
    def test_preferences_password_and_delete(self):
        app = AppTest.from_string(SCRIPT).run()
        app.selectbox[0].set_value("de")
        app.number_input[0].set_value(30)
        app.button[0].click().run()
        select_user("alice")
        self.assertEqual((preferences.load_preferences()["language"], preferences.load_preferences()["page_size"]), ("de", 30))
        self.assertEqual(app.session_state["pending_language"], "de")
        inputs = app.text_input
        inputs[0].input(PASSWORD)
        inputs[1].input("nova-senha-segura")
        inputs[2].input("diferente-diferente")
        app.button[1].click().run()
        self.assertIn("não conferem", app.error[0].value)
        app.text_input[3].input("bob")
        app.text_input[4].input(PASSWORD)
        app.button[2].click().run()
        self.assertTrue(any("não confere" in error.value for error in app.error))
        app.text_input[3].input("alice")
        app.text_input[4].input(PASSWORD)
        app.button[2].click().run()
        self.assertNotIn("backup_zip", app.session_state)  # sessão limpa após excluir
        self.assertIsNone(authenticate("alice", PASSWORD))
        register("alice", PASSWORD)
