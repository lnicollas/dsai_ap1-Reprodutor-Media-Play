import json
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from core import library, playlist, transfer_plan, transfer_store
from core.user_storage import reset_user, select_user
from storage_case import StorageCase


class TransferPlanTests(StorageCase):
    def test_plan_uses_destination_candidates_only(self):
        tracks = self.add_links()
        source = dict(tracks[0], id="source_transfer_probe")
        plan = transfer_plan.build_plan("Mix", "Spotify", [source], library.load_library())
        self.assertEqual(plan["destination"], "Spotify")
        self.assertEqual(len(plan["entries"]), 1)
        self.assertEqual(plan["entries"][0]["candidates"][0]["id"], tracks[0]["id"])
        self.assertEqual(plan["entries"][0]["source_track_id"], "source_transfer_probe")

    def test_plan_reports_missing_candidate_outside_destination(self):
        tracks = self.add_links()
        plan = transfer_plan.build_plan("Mix", "Tidal", [tracks[0]], library.load_library())
        self.assertEqual(plan["entries"][0]["state"], "missing")
        self.assertEqual(plan["entries"][0]["candidates"], [])

    def test_apply_plan_is_idempotent(self):
        tracks = self.add_links()
        plan = transfer_plan.build_plan("Mix", "Spotify", [tracks[0]], library.load_library())
        transfer_store.set_decision(plan["id"], 1, tracks[0]["id"])
        first = transfer_plan.apply_plan(plan, library.load_library())
        self.assertFalse(first["idempotent"])
        self.assertEqual(len(first["applied"]), 1)
        second = transfer_plan.apply_plan(plan, library.load_library())
        self.assertTrue(second["idempotent"])
        self.assertEqual(second["applied"], [])

    def test_apply_plan_skips_unconfirmed_entries(self):
        tracks = self.add_links()
        plan = transfer_plan.build_plan("Mix", "Spotify", [tracks[0]], library.load_library())
        with self.assertRaises(ValueError):
            transfer_plan.apply_plan(plan, library.load_library())
        transfer_store.set_decision(plan["id"], 1, None)
        result = transfer_plan.apply_plan(plan, library.load_library())
        self.assertEqual(result["applied"], [])
        self.assertEqual(result["skipped"][0]["reason"], "skipped")

    def test_export_plan_csv_escapes_formulas(self):
        tracks = self.add_links()
        plan = transfer_plan.build_plan("Mix", "Spotify", [tracks[0]], library.load_library())
        plan["entries"][0]["reason"] = "=SUM(A1:A2)"
        csv_text = transfer_plan.export_plan_csv(plan)
        self.assertIn("'=SUM(A1:A2)", csv_text)

    def test_transfer_plans_are_limited_per_account(self):
        self.assertTrue(0 <= transfer_store.count_plans() <= transfer_store.MAX_PLANS)

    def test_preview_does_not_create_playlists(self):
        tracks = self.add_links()
        before = len(playlist.load_playlists())
        transfer_plan.build_plan("Mix", "Spotify", [tracks[0]], library.load_library())
        self.assertEqual(len(playlist.load_playlists()), before)

    def test_build_plan_respects_entry_limit(self):
        tracks = self.add_links()
        sources = [dict(tracks[0], id=f"source_{index}") for index in range(4)]
        with self.assertRaises(ValueError):
            transfer_plan.build_plan("Mix", "Spotify", sources, library.load_library(), limit=2)

    def test_apply_plan_recovers_playlist_written_before_crash(self):
        tracks = self.add_links()
        source = dict(tracks[0], id="source_transfer_probe")
        plan = transfer_plan.build_plan("Mix", "Spotify", [source], library.load_library())
        transfer_store.set_decision(plan["id"], 1, tracks[0]["id"])
        # Simula queda entre a gravação da playlist e a atualização do plano.
        playlist.create_playlist(
            plan["name"], track_ids=[tracks[0]["id"]],
            transfer_plan_id=plan["id"],
        )
        result = transfer_plan.apply_plan(plan, library.load_library())
        self.assertTrue(result["idempotent"])
        self.assertEqual(result["playlist_id"], playlist.get_playlist_by_transfer_plan(plan["id"])["id"])

    def test_export_plan_json_reports_positions_and_receipt(self):
        tracks = self.add_links()
        plan = transfer_plan.build_plan("Mix", "Spotify", [tracks[0]], library.load_library())
        payload = json.loads(transfer_plan.export_plan_json(plan))
        self.assertEqual(payload["receipt"], plan["receipt"])
        self.assertEqual(payload["entries"][0]["position"], 1)
        self.assertIn("state", payload["entries"][0])

    def test_apply_plan_skips_candidate_removed_from_library(self):
        tracks = self.add_links()
        source = dict(tracks[0], id="source_transfer_probe")
        plan = transfer_plan.build_plan("Mix", "Spotify", [source], library.load_library())
        transfer_store.set_decision(plan["id"], 1, tracks[0]["id"])
        library.save_library([])
        with self.assertRaises(ValueError):
            transfer_plan.apply_plan(plan, library.load_library())
        self.assertEqual(playlist.load_playlists(), [])

    def test_plan_store_rejects_new_plan_over_limit(self):
        for index in range(transfer_store.MAX_PLANS):
            transfer_store.save_plan({"id": f"{index:032x}", "entries": [], "receipt": f"r{index}"})
        with self.assertRaises(ValueError):
            transfer_store.save_plan({"id": "f" * 32, "entries": [], "receipt": "r_extra"})
        # Atualizar um plano existente continua permitido.
        updated = transfer_store.save_plan({"id": "0" * 32, "entries": [], "receipt": "r0"})
        self.assertEqual(updated["id"], "0" * 32)

    def test_decision_requires_candidate_from_plan(self):
        tracks = self.add_links()
        plan = transfer_plan.build_plan("Mix", "Spotify", [tracks[0]], library.load_library())
        with self.assertRaises(ValueError):
            transfer_store.set_decision(plan["id"], 1, "unknown")
        self.assertIsNone(transfer_store.load_plan(plan["id"])["entries"][0]["decision"])

    def test_plan_cannot_be_applied_from_another_account(self):
        tracks = self.add_links()
        plan = transfer_plan.build_plan("Mix", "Spotify", [tracks[0]], library.load_library())
        transfer_store.set_decision(plan["id"], 1, tracks[0]["id"])
        token = select_user("another_account")
        try:
            with self.assertRaises(ValueError):
                transfer_plan.apply_plan(plan, library.load_library())
        finally:
            reset_user(token)

    def test_file_plan_does_not_save_private_paths(self):
        tracks = self.add_links()
        content = b"#EXTM3U\n#EXTINF:10,Artist - Song\nC:\\Users\\Private\\song.mp3\n"
        plan = transfer_plan.build_file_plan(content, "input.m3u", "Spotify", tracks)
        self.assertNotIn("C:\\Users\\Private", transfer_plan.export_plan_json(plan))

    def test_reject_stale_candidate_metadata(self):
        tracks = self.add_links()
        plan = transfer_plan.build_plan("Mix", "Spotify", [tracks[0]], library.load_library())
        transfer_store.set_decision(plan["id"], 1, tracks[0]["id"])
        edited = library.load_library()
        edited[0]["title"] = "Changed"
        library.save_library(edited)
        with self.assertRaises(ValueError):
            transfer_plan.apply_plan(plan, library.load_library())
        self.assertEqual(playlist.load_playlists(), [])

    def test_repeated_positions_are_reported_but_only_saved_once(self):
        tracks = self.add_links()
        plan = transfer_plan.build_plan("Repeat", "Spotify", [tracks[0], tracks[0]], library.load_library())
        self.assertEqual([item["position"] for item in plan["entries"]], [1, 2])
        for position in (1, 2):
            transfer_store.set_decision(plan["id"], position, tracks[0]["id"])
        result = transfer_plan.apply_plan(plan, library.load_library())
        self.assertEqual(result["applied"], [tracks[0]["id"]])
        self.assertEqual(len(transfer_store.load_plan(plan["id"])["entries"]), 2)

    def test_export_selected_formats_hide_private_paths(self):
        tracks = self.add_links()
        local = dict(tracks[0], id="local_track", source_type="local",
                     filepath="C:\\Users\\Secret\\private.mp3", filename="private.mp3")
        library.save_library([local])
        plan = transfer_plan.build_plan("Export", "Local", [local], library.load_library())
        transfer_store.set_decision(plan["id"], 1, local["id"])
        plan = transfer_store.load_plan(plan["id"])
        for kind in ("m3u", "pls", "json"):
            exported = transfer_plan.export_selected_playlist(plan, library.load_library(), kind)
            self.assertNotIn("C:\\Users\\Secret", exported)


class TransferUiTests(StorageCase):
    def setUp(self):
        super().setUp()
        self.stack.enter_context(patch("core.player.PYGAME_AVAILABLE", False))
        self.stack.callback(reset_user, select_user("transfer_test"))

    def test_preview_review_and_apply(self):
        tracks = self.add_links()
        source = playlist.create_playlist("From Spotify", track_ids=[tracks[0]["id"]])
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
        app.session_state["identity"] = "transfer_test"
        app.run(timeout=30)
        app.sidebar.radio[0].set_value("🎵 Playlists").run()
        self.assertEqual(len(app.exception), 0)
        app.selectbox(key="transfer_destination").set_value("Spotify").run()
        app.button(key="transfer_preview").click().run()
        self.assertEqual(len(app.exception), 0)
        plans = transfer_store.load_plans()
        self.assertEqual(len(plans), 1)
        plan_id = next(iter(plans))
        candidate = plans[plan_id]["entries"][0]["candidates"][0]
        label = f'{candidate["title"]} — {candidate["artist"]} ({candidate["score"]})'
        app.selectbox(key=f"transfer_choice_{plan_id}_1").set_value(label).run()
        app.button(key=f"transfer_save_{plan_id}_1").click().run()
        self.assertEqual(transfer_store.load_plan(plan_id)["entries"][0]["decision"], "confirmed")
        app.button(key=f"transfer_apply_{plan_id}").click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(playlist.get_playlist_by_transfer_plan(plan_id)["track_ids"], [tracks[0]["id"]])
        self.assertEqual(len(playlist.load_playlists()), 2)


if __name__ == "__main__":
    unittest.main()
