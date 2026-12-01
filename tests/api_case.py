"""Shared FastAPI fixture: two accounts, a small library and logged-in clients."""

import hashlib
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api import auth
from api.main import app
from audio_fixture import AudioFixtures
from core.library import import_files
from core.user_storage import register, select_user, user_directory
from storage_case import StorageCase

PASSWORD = "very-secret-password"


class ApiCase(StorageCase):
    def setUp(self):
        super().setUp()
        # PBKDF2 com 600 mil iterações deixaria cada login lento nos testes.
        fast = lambda password, salt: hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 1).hex()
        self.stack.enter_context(patch("core.user_storage.password_hash", fast))
        auth.reset()
        self.addCleanup(auth.reset)
        self.client = TestClient(app)
        fixtures = AudioFixtures()
        fixtures.setUp()
        self.addCleanup(fixtures.doCleanups)
        for name in ("alice", "bob"):
            register(name, PASSWORD)
        select_user("alice")
        media = user_directory() / "media"
        media.mkdir(parents=True)
        paths = []
        for name in ("one.mp3", "two.flac", "three.wav"):
            target = media / name
            Path(fixtures.write(name)).replace(target)
            paths.append(str(target))
        self.tracks = import_files(paths)
        self.ids = [track["id"] for track in self.tracks]
        select_user(None)
        self.headers = self.login("alice")

    def login(self, name):
        response = self.client.post("/auth/token", json={"username": name, "password": PASSWORD})
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def call(self, method, path, status=200, headers=None, **kwargs):
        response = self.client.request(method, path, headers=headers or self.headers, **kwargs)
        self.assertEqual(response.status_code, status, response.text)
        return response.json() if response.content and "json" in response.headers.get("content-type", "") else response
