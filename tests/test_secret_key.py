import base64
import hashlib
import os
import unittest
from unittest.mock import patch

from cryptography.fernet import Fernet, InvalidToken

from core import secret_key


class SecretKeyTests(unittest.TestCase):
    def test_missing_and_short_keys_have_safe_errors(self):
        for value, message in (("", secret_key.MSG_KEY_MISSING),
                               ("  ", secret_key.MSG_KEY_MISSING),
                               ("short", secret_key.MSG_KEY_WEAK)):
            with self.subTest(value=value), patch.dict(os.environ, {secret_key.KEY_ENV: value}):
                with self.assertRaises(secret_key.KeyConfigError) as error:
                    secret_key.fernet()
                self.assertEqual(str(error.exception), message)

    def test_derivation_is_backward_compatible_and_trimmed(self):
        material = "deterministic-test-key-material"
        old = Fernet(base64.urlsafe_b64encode(hashlib.sha256(material.encode()).digest()))
        with patch.dict(os.environ, {secret_key.KEY_ENV: f" {material} "}):
            encrypted = old.encrypt(b"private-payload")
            self.assertEqual(secret_key.fernet().decrypt(encrypted), b"private-payload")
            self.assertEqual(secret_key.key_material(), material)
            self.assertEqual(secret_key.key_fingerprint(), hashlib.sha256(material.encode()).hexdigest()[:16])
        with patch.dict(os.environ, {secret_key.KEY_ENV: "different-test-key-material"}):
            with self.assertRaises(InvalidToken):
                secret_key.fernet().decrypt(encrypted)
