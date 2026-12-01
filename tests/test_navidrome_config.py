import os
from unittest.mock import patch

from core import navidrome_config as config
from core.user_storage import reset_user, select_user
from storage_case import StorageCase

KEY = "chave-de-teste-com-32-caracteres"


class NavidromeConfigTests(StorageCase):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch.dict(os.environ, MEDIA_PLAY_CREDENTIAL_KEY=KEY))
        self.token = select_user("config_account")
        self.addCleanup(reset_user, self.token)

    def test_save_encrypts_secret_and_repr_redacts_it(self):
        connection = config.save_connection("https://Music.Example.org/", "ana", "segredo-muito-forte")
        self.assertEqual(connection.server, "https://music.example.org")
        self.assertEqual(connection.username, "ana")
        self.assertEqual(connection.password(), "segredo-muito-forte")
        raw = config._path().read_text(encoding="utf-8")
        self.assertNotIn("segredo-muito-forte", raw)
        self.assertNotIn(KEY, raw)
        self.assertNotIn("segredo-muito-forte", repr(connection))
        self.assertNotIn(connection.ciphertext, repr(connection))
        self.assertNotIn(connection.nonce, repr(connection))
        self.assertEqual(set(connection.public()), {"server", "username", "key_fingerprint", "updated_at"})
        self.assertEqual(config.load_connection().password(), "segredo-muito-forte")

    def test_accounts_are_isolated_and_update_keeps_record_private(self):
        config.save_connection("https://a.example.org", "ana", "segredo-a")
        other = select_user("other_account")
        try:
            self.assertIsNone(config.load_connection())
            config.save_connection("https://b.example.org", "bruno", "segredo-b")
            self.assertEqual(config.load_connection().username, "bruno")
        finally:
            reset_user(other)
        self.assertEqual(config.load_connection().username, "ana")
        config.save_connection("https://a2.example.org", "ana", "novo-segredo-a")
        self.assertEqual(config.load_connection().server, "https://a2.example.org")
        self.assertEqual(config.load_connection().password(), "novo-segredo-a")

    def test_missing_and_changed_key_are_refused_without_overwriting(self):
        with patch.dict(os.environ, {"MEDIA_PLAY_CREDENTIAL_KEY": ""}):
            with self.assertRaises(config.ConfigError) as missing:
                config.save_connection("https://a.example.org", "ana", "segredo-a")
        self.assertEqual(str(missing.exception), config.MSG_KEY_MISSING)
        self.assertFalse(config.has_connection())
        config.save_connection("https://a.example.org", "ana", "segredo-a")
        original = config._path().read_text(encoding="utf-8")
        with patch.dict(os.environ, {"MEDIA_PLAY_CREDENTIAL_KEY": "outra-chave-com-32-caracteres"}):
            with self.assertRaises(config.ConfigError) as changed:
                config.load_connection()
        self.assertEqual(str(changed.exception), config.MSG_KEY_CHANGED)
        self.assertEqual(config._path().read_text(encoding="utf-8"), original)
        self.assertTrue(config.has_connection())

    def test_clear_removes_only_connection(self):
        config.save_connection("https://a.example.org", "ana", "segredo-a")
        self.assertTrue(config.clear_connection())
        self.assertIsNone(config.load_connection())
        self.assertFalse(config.clear_connection())

    def test_invalid_server_user_password_and_plaintext_record(self):
        for server in ("http://a.example.org", "https://user:pass@a.example.org", "https://a.example.org/music"):
            with self.subTest(server=server), self.assertRaises(config.ConfigError) as error:
                config.save_connection(server, "ana", "segredo-a")
            self.assertEqual(str(error.exception), config.MSG_INVALID_SERVER)
        with self.assertRaises(config.ConfigError) as user_error:
            config.save_connection("https://a.example.org", "", "segredo-a")
        self.assertEqual(str(user_error.exception), config.MSG_INVALID_USER)
        with self.assertRaises(config.ConfigError) as password_error:
            config.save_connection("https://a.example.org", "ana", "")
        self.assertEqual(str(password_error.exception), config.MSG_INVALID_PASSWORD)
        config.save_connection("https://a.example.org", "ana", "segredo-a")
        config._path().write_text('{"password": "texto", "username": "ana"}', encoding="utf-8")
        with self.assertRaises(config.ConfigError) as bad:
            config.load_connection()
        self.assertEqual(str(bad.exception), config.MSG_BAD_RECORD)


if __name__ == "__main__":
    import unittest
    unittest.main()
