import unittest

from core.providers import errors


class ProviderErrorTests(unittest.TestCase):
    def test_taxonomy_and_public_fields(self):
        cases = (
            (errors.ProviderError, "provider_error", False, None),
            (errors.ConfigError, "configuration", False, None),
            (errors.AuthError, "authentication", False, 401),
            (errors.ForbiddenError, "forbidden", False, 403),
            (errors.NotFoundError, "not_found", False, 404),
            (errors.RateLimited, "rate_limited", True, 429),
            (errors.UnavailableError, "unavailable", True, 503),
            (errors.ProtocolError, "protocol", False, None),
            (errors.LimitError, "limit", False, None),
            (errors.UnsupportedCapability, "unsupported", False, None),
            (errors.ReauthRequired, "reauth_required", False, 401),
        )
        for kind, code, retryable, status in cases:
            with self.subTest(kind=kind):
                error = kind()
                self.assertIsInstance(error, errors.ProviderError)
                self.assertEqual(error.code, code)
                self.assertEqual(error.retryable, retryable)
                self.assertEqual(error.http_status, status)
                self.assertEqual(str(error), error.message)
                self.assertEqual(error.public()["message"], error.message)
                self.assertIn(code, repr(error))

    def test_arbitrary_remote_messages_are_not_accepted(self):
        secret = "https://user:private-token@evil.example/?access_token=secret"
        for kind in errors.ProviderError.__subclasses__() + [errors.ProviderError, errors.ReauthRequired]:
            with self.subTest(kind=kind):
                with self.assertRaises(TypeError):
                    kind(secret)
                self.assertNotIn(secret, repr(kind()))
                self.assertNotIn(secret, str(kind()))

    def test_retry_interval_is_numeric_finite_and_nonnegative(self):
        for value in (-1, float("nan"), float("inf"), True, "secret"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                errors.RateLimited(retry_after=value)
        error = errors.RateLimited(retry_after=12.5)
        self.assertEqual(error.retry_after, 12.5)
        self.assertEqual(error.public()["retry_after"], 12.5)
