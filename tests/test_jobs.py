import io
import struct
import unittest
import wave
from concurrent.futures import Future
from unittest.mock import patch

from core import jobs, library, user_storage
from storage_case import StorageCase


def tone(name="Musica.wav", seconds=1):
    buffer = io.BytesIO()
    seed = sum(ord(character) for character in name)
    frames = b"".join(
        struct.pack("<h", ((seed + index) % 200) - 100)
        for index in range(8000 * seconds)
    )
    with wave.open(buffer, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(8000)
        output.writeframes(frames)
    buffer.name = name
    buffer.seek(0)
    return buffer


class JobModelTests(StorageCase):
    def setUp(self):
        super().setUp()
        token = user_storage.select_user("alice")
        self.addCleanup(user_storage.reset_user, token)

    def test_create_load_and_validate_job(self):
        job = jobs.create_job("import_audio", "Lote", [{"label": "a.wav"}, {"label": "b.wav"}])
        loaded = jobs.load_job(job["id"])
        self.assertEqual(loaded["state"], "queued")
        self.assertEqual(loaded["progress"], {"total": 2, "done": 0, "failed": 0, "skipped": 0})
        self.assertEqual(loaded["owner"], "alice")
        self.assertIsNone(jobs.load_job("xyz"))
        with self.assertRaises(ValueError):
            jobs.create_job("unknown", "x", [{"label": "a"}])
        with self.assertRaises(ValueError):
            jobs.create_job("import_audio", "x", [{"label": str(i)} for i in range(201)])

    def test_serialization_keeps_receipts_and_errors_by_item(self):
        job = jobs.create_job("import_audio", "Lote", [{"label": "a.wav"}, {"label": "b.wav"}])
        job["items"][0].update(state="done", receipt="abc")
        job["items"][1].update(state="failed", error="falha")
        jobs.save_job(job)
        loaded = jobs.load_job(job["id"])
        self.assertEqual(loaded["items"][0]["receipt"], "abc")
        self.assertEqual(loaded["items"][1]["error"], "falha")
        self.assertEqual(loaded["progress"]["done"], 1)
        self.assertEqual(loaded["progress"]["failed"], 1)

    def test_stage_files_and_account_isolation(self):
        job = jobs.create_job("import_audio", "Lote", [{"label": "a.wav"}])
        jobs.stage_files(job["id"], [tone("a.wav")])
        staged = jobs.staging_directory(job["id"]) / "a.wav"
        self.assertTrue(staged.is_file())
        token = user_storage.select_user("bob")
        try:
            self.assertIsNone(jobs.load_job(job["id"]))
            self.assertEqual(jobs.list_jobs(), [])
            with self.assertRaises(ValueError):
                jobs.stage_files(job["id"], [tone("a.wav")])
        finally:
            user_storage.reset_user(token)
        self.assertTrue(staged.is_file())

    def test_stage_files_rejects_invalid_extension(self):
        job = jobs.create_job("import_audio", "Lote", [{"label": "a.txt"}])
        bad = tone("a.txt")
        with self.assertRaises(ValueError):
            jobs.stage_files(job["id"], [bad])

    def test_inline_import_and_duplicate_retry(self):
        job = jobs.create_job("import_audio", "Dois áudios", [{"label": "a.wav"}, {"label": "b.wav"}])
        jobs.stage_files(job["id"], [tone("a.wav"), tone("b.wav")])
        done = jobs.execute_inline(job["id"])
        self.assertEqual(done["state"], "succeeded")
        self.assertEqual(len(library.load_library()), 2)
        receipts = [item["receipt"] for item in done["items"]]
        self.assertEqual(len(set(receipts)), 2)
        with self.assertRaises(ValueError):
            jobs.retry_job(job["id"])

    def test_retry_only_failed_items_keeps_receipts(self):
        from core import job_handlers

        job = jobs.create_job("import_audio", "Lote", [{"label": "a.wav"}, {"label": "b.wav"}])
        jobs.stage_files(job["id"], [tone("a.wav"), tone("b.wav")])
        calls = {"count": 0}
        original = job_handlers.HANDLERS["import_audio"]

        def flaky(current, item):
            calls["count"] += 1
            if calls["count"] == 2:
                raise ValueError("falha temporária")
            return original(current, item)

        with patch.dict(job_handlers.HANDLERS, {"import_audio": flaky}):
            partial = jobs.execute_inline(job["id"])
        self.assertEqual(partial["state"], "completed_with_errors")
        self.assertEqual(partial["progress"]["done"], 1)
        self.assertEqual(len(library.load_library()), 1)
        first_receipt = partial["items"][0]["receipt"]
        with patch.dict(job_handlers.HANDLERS, {"import_audio": original}):
            jobs.retry_job(job["id"])
            final = jobs.execute_inline(job["id"])
        self.assertEqual(final["state"], "succeeded")
        self.assertEqual(final["items"][0]["receipt"], first_receipt)
        self.assertEqual(len(library.load_library()), 2)

    def test_cancel_between_items(self):
        from core import job_handlers

        job = jobs.create_job("import_audio", "Lote", [
            {"label": "a.wav"}, {"label": "b.wav"}, {"label": "c.wav"}
        ])
        jobs.stage_files(job["id"], [tone("a.wav"), tone("b.wav"), tone("c.wav")])
        original = job_handlers.HANDLERS["import_audio"]
        calls = {"count": 0}

        def stopping(current, item):
            calls["count"] += 1
            if calls["count"] == 2:
                jobs.cancel_job(job["id"])
            return original(current, item)

        with patch.dict(job_handlers.HANDLERS, {"import_audio": stopping}):
            done = jobs.execute_inline(job["id"])
        self.assertEqual(done["state"], "cancelled")
        self.assertEqual(done["progress"]["done"], 2)
        self.assertEqual(done["progress"]["skipped"], 1)
        self.assertEqual(len(library.load_library()), 2)

    def test_prepare_transfer_reuses_plan_receipt(self):
        track = library.add_external_track(
            "https://open.spotify.com/track/123", "Spotify", "Cantor", "Álbum"
        )[0]
        payload = {"name": "Plano", "destination": "Spotify", "source_ids": [track["id"]]}
        job = jobs.create_job("prepare_transfer", "Plano", [{"label": "Plano", "payload": payload}])
        done = jobs.execute_inline(job["id"])
        self.assertEqual(done["state"], "succeeded")
        from core.transfer_store import load_plans
        self.assertEqual(len(load_plans()), 1)
        self.assertEqual(done["items"][0]["receipt"], jobs.digest_payload(payload))
        again = jobs.create_job("prepare_transfer", "Plano", [{"label": "Plano", "payload": payload}])
        self.assertEqual(jobs.execute_inline(again["id"])["state"], "succeeded")
        self.assertEqual(len(load_plans()), 1)

    def test_prepare_transfer_rejects_missing_source(self):
        job = jobs.create_job("prepare_transfer", "Plano", [{
            "label": "Plano",
            "payload": {"name": "Plano", "destination": "Local", "source_ids": ["ausente"]},
        }])
        done = jobs.execute_inline(job["id"])
        self.assertEqual(done["state"], "completed_with_errors")
        self.assertIn("indisponível", done["items"][0]["error"])

    def test_reconcile_marks_interrupted_and_missing_uploads(self):
        job = jobs.create_job("import_audio", "Lote", [{"label": "a.wav"}, {"label": "b.wav"}])
        jobs.stage_files(job["id"], [tone("a.wav"), tone("b.wav")])
        staged = jobs.staging_directory(job["id"])
        (staged / "b.wav").unlink()
        current = jobs.load_job(job["id"])
        current["state"] = "running"
        current["worker_id"] = "999999:1"
        jobs.save_job(current)
        self.assertEqual(jobs.reconcile_jobs(), 1)
        interrupted = jobs.load_job(job["id"])
        self.assertEqual(interrupted["state"], "interrupted")
        self.assertEqual(interrupted["items"][0]["state"], "pending")
        self.assertEqual(interrupted["items"][1]["state"], "unavailable")
        self.assertIn("temporário", interrupted["items"][1]["error"])

    def test_report_delete_and_cross_account_access(self):
        job = jobs.create_job("import_audio", "Lote", [{"label": "a.wav"}])
        jobs.stage_files(job["id"], [tone("a.wav")])
        jobs.execute_inline(job["id"])
        report = jobs.job_report(job["id"])
        self.assertEqual(len(report["done"]), 1)
        self.assertEqual(report["failed"], [])
        token = user_storage.select_user("bob")
        try:
            self.assertFalse(jobs.delete_job(job["id"]))
            with self.assertRaises(ValueError):
                jobs.job_report(job["id"])
        finally:
            user_storage.reset_user(token)
        self.assertTrue(jobs.delete_job(job["id"]))
        self.assertFalse(jobs.staging_directory(job["id"]).exists())

    def test_active_job_limit_and_terminal_cleanup(self):
        class PendingExecutor:
            def submit(self, function, *args):
                return Future()

        first = jobs.create_job("import_audio", "A", [{"label": "a.wav"}])
        jobs.stage_files(first["id"], [tone("a.wav")])
        second = jobs.create_job("import_audio", "B", [{"label": "b.wav"}])
        jobs.stage_files(second["id"], [tone("b.wav")])
        with patch.object(jobs, "_executor", PendingExecutor()):
            jobs.submit_job(first["id"])
            with self.assertRaises(ValueError):
                jobs.submit_job(second["id"])
            jobs._futures[first["id"]].cancel()
        jobs.cancel_job(first["id"])
        jobs.execute_inline(second["id"])
        self.assertTrue(jobs.delete_job(first["id"]))


if __name__ == "__main__":
    unittest.main()
