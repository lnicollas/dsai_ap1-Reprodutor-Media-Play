from io import BytesIO
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from PIL import Image
from streamlit.testing.v1 import AppTest

from core import tag_editor
from core.audio_formats import read_audio_tags
from core.library import load_library, save_library
from core.user_storage import select_user, user_directory
from audio_fixture import AudioFixtures
from storage_case import StorageCase

VALUES = {"title": "Nova", "artist": "Banda", "album": "Disco", "album_artist": "Vários",
          "year": "2024", "genre": "Rock", "track_number": "3/12"}


def image(kind="PNG", size=(1600, 800)):
    output = BytesIO()
    Image.new("RGB", size, "red").save(output, format=kind)
    return output.getvalue()


class ValidationTests(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(tag_editor.validate_tags({"title": " A ", "year": ""}), {"title": "A", "year": ""})
        for values in ({"title": ""}, {"title": "x" * 201}, {"year": "24"}, {"track_number": "0"},
                       {"track_number": "1/"}, {"composer": "x"}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                tag_editor.validate_tags(values)

    def test_cover_conversion(self):
        cover = tag_editor.cover_jpeg(image("WEBP"))
        with Image.open(BytesIO(cover)) as result:
            self.assertEqual((result.format, result.size), ("JPEG", (1000, 500)))
        for data in (b"nope", image("GIF"), b"x" * (tag_editor.MAX_COVER_BYTES + 1)):
            with self.assertRaises(ValueError):
                tag_editor.cover_jpeg(data)


class WriteTests(AudioFixtures):
    def test_round_trip_text_and_cover_in_every_format(self):
        for extension in ("mp3", "wav", "flac"):
            with self.subTest(extension=extension):
                path = self.write(f"a.{extension}")
                tag_editor.write_verified(path, VALUES, tag_editor.cover_jpeg(image()))
                written, has_cover = read_audio_tags(path)
                self.assertEqual(written, VALUES)
                self.assertTrue(has_cover)
                tag_editor.write_verified(path, {"title": "Outra"}, tag_editor.cover_jpeg(image("JPEG")))
                self.assertEqual(read_audio_tags(path)[0]["title"], "Outra")

    def test_failure_restores_original_file(self):
        path = self.write("a.mp3")
        original = Path(path).read_bytes()
        with patch.object(tag_editor, "read_audio_tags", return_value=({"title": "errado"}, False)):
            with self.assertRaisesRegex(tag_editor.TagWriteError, "Título"):
                tag_editor.write_verified(path, {"title": "Nova"})
        self.assertEqual(Path(path).read_bytes(), original)
        with patch.object(tag_editor, "write_audio_tags", side_effect=OSError("disco cheio")):
            with self.assertRaisesRegex(tag_editor.TagWriteError, "disco cheio"):
                tag_editor.write_verified(path, {"title": "Nova"})
        self.assertEqual(Path(path).read_bytes(), original)


class LibraryFixture(StorageCase):
    def setUp(self):
        super().setUp()
        select_user("alice")
        fixtures = AudioFixtures()
        fixtures.setUp()
        self.addCleanup(fixtures.doCleanups)
        folder = user_directory() / "media"
        folder.mkdir(parents=True)
        self.paths = []
        for name in ("a.mp3", "b.flac"):
            target = folder / name
            Path(fixtures.write(name)).replace(target)
            self.paths.append(str(target))
        save_library([{"id": "a", "title": "A", "filepath": self.paths[0], "favorite": True, "gain_db": 2},
                      {"id": "b", "title": "B", "filepath": self.paths[1]},
                      {"id": "l", "title": "L", "source_type": "external", "external_url": "https://example.org/x"}])


class LibraryEditTests(LibraryFixture):
    def test_edit_updates_file_library_and_cover(self):
        track = tag_editor.edit_track("a", VALUES, image())
        self.assertEqual((track["title"], track["track_number"]), ("Nova", "3/12"))
        self.assertTrue(read_audio_tags(self.paths[0])[1])
        self.assertTrue(os.path.isfile(track["cover_path"]))
        with self.assertRaises(ValueError):
            tag_editor.edit_track("l", {"title": "x"})
        with self.assertRaises(ValueError):
            tag_editor.edit_track("missing", {"title": "x"})

    def test_batch_reports_per_track_and_reload_keeps_user_fields(self):
        results = tag_editor.batch_edit(["a", "b", "l"], {"artist": "Todos", "album": "", "year": "2020"})
        self.assertEqual([result["ok"] for result in results], [True, True, False])
        self.assertEqual(read_audio_tags(self.paths[1])[0], {"artist": "Todos", "year": "2020"})
        with self.assertRaises(ValueError):
            tag_editor.batch_edit(["a"], {"artist": " "})
        save_library([dict(item, title="Velho") if item["id"] == "a" else item for item in load_library()])
        track = tag_editor.reload_tags("a")
        self.assertEqual((track["artist"], track["favorite"], track["gain_db"]), ("Todos", True, 2))
        self.assertEqual(track["title"], "a")


UI_SCRIPT = '''
from core.user_storage import select_user
from core.library import load_library
from ui.tag_editor import render_track_editor, render_batch_editor
select_user("alice")
library = load_library()
render_track_editor(library[0])
render_track_editor(library[2])
render_batch_editor(library)
'''


class TagEditorUITests(LibraryFixture):
    def test_editor_and_batch_ui(self):
        app = AppTest.from_string(UI_SCRIPT).run()
        app.text_input(key="edit_year_a").input("99")
        app.button(key="save_edit_a").click().run()
        self.assertIn("quatro dígitos", app.error[0].value)
        app.text_input(key="edit_year_a").input("2001")
        app.button(key="save_edit_a").click().run()
        select_user("alice")
        self.assertEqual(read_audio_tags(self.paths[0])[0]["year"], "2001")
        app.text_input(key="edit_title_l").input("Link novo")
        app.button(key="save_edit_l").click().run()
        select_user("alice")
        self.assertEqual(load_library()[2]["title"], "Link novo")
        app.multiselect(key="batch_tracks").set_value(["a", "b"]).run()
        app.text_input(key="batch_genre").input("Jazz")
        app.button(key="batch_save").click().run()
        self.assertIn("2 de 2", app.success[0].value)
        app.button(key="reload_tags_a").click().run()
        self.assertEqual(len(app.exception), 0)


if __name__ == "__main__":
    unittest.main()
