from pathlib import Path
import os
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from core import jobs, user_storage
from storage_case import StorageCase

APP = str(Path(__file__).resolve().parents[1] / "app.py")


class JobsUITests(StorageCase):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch("core.player.PYGAME_AVAILABLE", False))
        token = user_storage.select_user("jobs_ui")
        self.addCleanup(user_storage.reset_user, token)
        self.media = str(user_storage.user_directory() / "media")
        os.makedirs(self.media, exist_ok=True)

    def open_app(self):
        app = AppTest.from_file(APP)
        app.session_state["identity"] = "jobs_ui"
        app.run(timeout=20)
        self.assertEqual(len(app.exception), 0)
        app.sidebar.radio[0].set_value("📁 Importar Áudios").run()
        self.assertEqual(len(app.exception), 0)
        return app

    def test_empty_panel_and_background_option(self):
        app = self.open_app()
        self.assertTrue(any("Nenhuma tarefa nesta conta." in item.value for item in app.info))
        self.assertTrue(any(item.label == "Atualizar painel" for item in app.button))

    def test_cancel_and_delete_from_panel(self):
        job = jobs.create_job("import_audio", "Lote da UI", [{"label": "musica.wav"}])
        app = self.open_app()
        self.assertTrue(any(job["title"] in item.label for item in app.expander))
        app.button(key=f"jobs_cancel_{job['id']}").click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(jobs.load_job(job["id"])["state"], "cancelled")
        app.button(key=f"jobs_delete_{job['id']}").click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertIsNone(jobs.load_job(job["id"]))
