"""Shared credential encryption; derivation remains compatible with Navidrome."""

import base64
import hashlib
import os

from cryptography.fernet import Fernet

from core.i18n import N_

KEY_ENV = "MEDIA_PLAY_CREDENTIAL_KEY"
MIN_KEY_LENGTH = 16
MSG_KEY_MISSING = N_("MEDIA_PLAY_CREDENTIAL_KEY não está configurada no servidor.")
MSG_KEY_WEAK = N_("MEDIA_PLAY_CREDENTIAL_KEY é muito curta.")


class KeyConfigError(ValueError):
    """Safe configuration error; never includes supplied key material."""


def key_material():
    value = os.environ.get(KEY_ENV, "")
    if not isinstance(value, str) or not value.strip():
        raise KeyConfigError(MSG_KEY_MISSING)
    value = value.strip()
    if len(value) < MIN_KEY_LENGTH:
        raise KeyConfigError(MSG_KEY_WEAK)
    return value


def fernet(material=None):
    material = material or key_material()
    key = base64.urlsafe_b64encode(hashlib.sha256(material.encode("utf-8")).digest())
    return Fernet(key)


def key_fingerprint():
    return hashlib.sha256(key_material().encode("utf-8")).hexdigest()[:16]
