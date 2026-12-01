import unittest

from core.providers.base import AccessStatus, AuthMode, Capability, SupportLevel
from core.providers.registry import PROVIDERS, get, ids

EXPECTED = {
    "spotify": (SupportLevel.USER_LIBRARY, AccessStatus.APP_REGISTRATION),
    "youtube": (SupportLevel.USER_LIBRARY, AccessStatus.APP_REGISTRATION),
    "youtube_music": (SupportLevel.LINK_ONLY, AccessStatus.NO_PUBLIC_API),
    "apple_music": (SupportLevel.USER_LIBRARY, AccessStatus.APP_REGISTRATION),
    "deezer": (SupportLevel.USER_LIBRARY, AccessStatus.APP_REGISTRATION),
    "soundcloud": (SupportLevel.CATALOG, AccessStatus.APP_REGISTRATION),
    "tidal": (SupportLevel.LINK_ONLY, AccessStatus.PARTNER_APPROVAL),
    "amazon_music": (SupportLevel.LINK_ONLY, AccessStatus.NO_PUBLIC_API),
}


class RegistryTests(unittest.TestCase):
    def test_catalog_has_eight_unique_immutable_descriptors(self):
        self.assertIsInstance(PROVIDERS, tuple)
        self.assertEqual(len(PROVIDERS), 8)
        self.assertEqual(len({item.id for item in PROVIDERS}), 8)
        self.assertEqual(set(ids()), set(EXPECTED))
        for item in PROVIDERS:
            with self.subTest(provider=item.id):
                self.assertIs(get(item.id), item)
        with self.assertRaises(KeyError):
            get("unknown")

    def test_support_and_access_matrix_is_honest(self):
        for item in PROVIDERS:
            with self.subTest(provider=item.id):
                self.assertEqual((item.support, item.access), EXPECTED[item.id])

    def test_no_capability_is_enabled_before_an_adapter_exists(self):
        for item in PROVIDERS:
            with self.subTest(provider=item.id):
                self.assertEqual(item.capabilities, ())
                self.assertFalse(item.enabled)

    def test_link_only_providers_never_offer_connection(self):
        for item in PROVIDERS:
            if item.support is not SupportLevel.LINK_ONLY:
                continue
            with self.subTest(provider=item.id):
                self.assertIn(item.access, (AccessStatus.NO_PUBLIC_API, AccessStatus.PARTNER_APPROVAL))
                self.assertEqual(item.auth_modes, (AuthMode.NONE,))
                self.assertFalse(item.capabilities)

    def test_app_registration_providers_record_real_endpoints(self):
        for item in PROVIDERS:
            if item.access is not AccessStatus.APP_REGISTRATION:
                continue
            with self.subTest(provider=item.id):
                self.assertTrue(item.api_hosts)
                self.assertTrue(item.auth_hosts)
                self.assertNotEqual(item.auth_modes, (AuthMode.NONE,))

    def test_hosts_and_docs_are_strict(self):
        for item in PROVIDERS:
            with self.subTest(provider=item.id):
                for host in item.api_hosts + item.auth_hosts:
                    self.assertEqual(host, host.lower())
                    self.assertNotIn("://", host)
                    self.assertNotIn("/", host)
                    self.assertNotIn(":", host)
                self.assertTrue(item.docs_url.startswith("https://"))
                self.assertNotIn(" ", item.docs_url)

    def test_no_protected_playback_capability_is_announced(self):
        announced = {capability for item in PROVIDERS for capability in item.capabilities}
        self.assertFalse(announced)
        self.assertFalse(any("playback" in capability.value for capability in Capability))


if __name__ == "__main__":
    unittest.main()
