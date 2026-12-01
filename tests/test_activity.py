from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core import activity
from core.user_storage import select_user
from storage_case import StorageCase


class ActivityTests(StorageCase):
    @patch.object(activity, "LIMIT", 20)
    def test_log_filter_limit_and_export(self):
        select_user(None)
        self.assertIsNone(activity.log_activity("login"))
        select_user("alice")
        start = datetime(2026, 11, 1, tzinfo=timezone.utc)
        for i in range(activity.LIMIT + 5):
            activity.log_activity("import" if i % 2 else "login", f"evento {i}", now=start + timedelta(minutes=i))
        events = activity.load_activity()
        self.assertEqual(len(events), activity.LIMIT)
        self.assertEqual(events[-1]["summary"], f"evento {activity.LIMIT + 4}")
        logins = activity.filter_activity(events, ["login"])
        self.assertTrue(all(event["kind"] == "login" for event in logins))
        self.assertGreater(logins[0]["at"], logins[-1]["at"])
        self.assertIn("Data/hora (UTC),Tipo,Resumo", activity.export_activity(events[:1]))
        with self.assertRaises(ValueError):
            activity.log_activity("hack")
        select_user("bob")
        self.assertEqual(activity.load_activity(), [])

    def test_secrets_and_paths_are_removed(self):
        text = activity.clean("senha: hunter2 token=abc em /home/eu/musica/a.mp3 e C:\\Users\\eu\\x.mp3 " + "x" * 300)
        self.assertNotIn("hunter2", text)
        self.assertNotIn("abc", text)
        self.assertNotIn("/home/eu", text)
        self.assertNotIn("Users", text)
        self.assertLessEqual(len(text), 200)

    def test_damaged_file(self):
        select_user("alice")
        activity._path().parent.mkdir(parents=True, exist_ok=True)
        activity._path().write_text("{", encoding="utf-8")
        self.assertEqual(activity.load_activity(), [])

    def test_settings_section(self):
        select_user("alice")
        activity.log_activity("backup", "Backup preparado")
        script = "import streamlit as st\nfrom core.user_storage import select_user\nfrom ui.activity import render_activity\nselect_user('alice')\nrender_activity()"
        app = AppTest.from_string(script).run()
        self.assertEqual(len(app.get("download_button")), 1)
        app.multiselect(key="activity_kinds").set_value(["login"]).run()
        self.assertTrue(any("Nenhuma atividade" in c.value for c in app.caption))
