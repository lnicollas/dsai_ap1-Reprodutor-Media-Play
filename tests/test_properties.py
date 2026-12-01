"""Property-based tests (Hypothesis) for parsers and generators."""

from pathlib import PurePosixPath
import string
import unittest

from hypothesis import HealthCheck, given, settings, strategies as st

from core import file_organizer, i18n, lyrics, playlist_io, search_query

settings.register_profile("ci", max_examples=80, derandomize=True, deadline=None,
                          suppress_health_check=[HealthCheck.too_slow])
settings.load_profile("ci")

TEXT = st.text(alphabet=st.characters(blacklist_categories=("Cs", "Cc")), max_size=40)
LINE = st.text(alphabet=st.characters(blacklist_categories=("Cs", "Cc", "Zl", "Zp"), blacklist_characters="[]\n\r"),
               min_size=1, max_size=40).filter(lambda text: text.strip() == text and text.strip())


class LyricsProperties(unittest.TestCase):
    @given(st.lists(st.tuples(st.integers(0, 59 * 60 * 100), LINE), min_size=1, max_size=30))
    def test_build_then_parse_keeps_times_and_texts(self, rows):
        lines = [{"time": centis / 100, "text": text} for centis, text in rows]
        parsed = lyrics.parse_lrc(lyrics.build_lrc(lines))
        self.assertTrue(parsed["synced"])
        expected = sorted(((line["time"], line["text"]) for line in lines), key=lambda item: item[0])
        self.assertEqual([(line["time"], line["text"]) for line in parsed["lines"]], expected)

    @given(TEXT)
    def test_parser_never_crashes(self, text):
        result = lyrics.parse_lrc(text)
        self.assertIn(result["synced"], (True, False))
        self.assertLessEqual(len(result["lines"]), lyrics.MAX_LINES)


class SearchProperties(unittest.TestCase):
    @given(st.text(alphabet=string.printable + "áéíóúç", max_size=80))
    def test_parser_ends_with_result_or_syntax_error(self, query):
        try:
            alternatives = search_query.parse_query(query)
        except search_query.SearchSyntaxError as error:
            self.assertGreaterEqual(error.position, 0)
        else:
            self.assertIsInstance(alternatives, list)
            search_query.search([{"id": "a", "title": "x", "year": "2000", "duration": 10}], query)


class PlaylistProperties(unittest.TestCase):
    track = st.builds(
        lambda n, title, artist: {"id": f"t{n}", "title": title or f"Faixa {n}", "artist": artist,
                                  "duration": n, "filepath": f"/musica/arquivo_{n}.mp3"},
        st.integers(1, 10 ** 6), LINE.filter(lambda t: " - " not in t), LINE.filter(lambda t: " - " not in t),
    )

    @given(st.lists(track, min_size=1, max_size=15, unique_by=lambda t: t["id"]), st.sampled_from(playlist_io.FORMATS))
    def test_export_then_import_keeps_tracks(self, tracks, kind):
        content = playlist_io.export_playlist("Mix", tracks, kind)
        _, entries = playlist_io.parse_playlist(content.encode("utf-8"), f"mix.{kind}")
        found, missing = playlist_io.match_entries(entries, tracks)
        self.assertEqual((found, missing), ([track["id"] for track in tracks], []))


class OrganizerProperties(unittest.TestCase):
    @given(st.fixed_dictionaries({"title": TEXT, "artist": TEXT, "album": TEXT, "track_number": TEXT, "year": TEXT}),
           st.sampled_from(("{album_artist}/{album}/{track} - {title}", "{artist}/{title}", "{year}/{genre}/{title}")))
    def test_generated_paths_are_safe(self, values, pattern):
        path = file_organizer.render_path(dict(values, filepath="/m/a.flac"), pattern)
        self.assertIsInstance(path, PurePosixPath)
        self.assertTrue(str(path).endswith(".flac"))
        for part in path.parts:
            self.assertNotIn(part, ("", ".", ".."))
            self.assertFalse(set(part) & set('<>:"/\\|?*'))
            self.assertLessEqual(len(part), file_organizer.MAX_PART)


class TranslationProperties(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("pt")

    @given(st.sampled_from(sorted(i18n.LANGUAGES)), st.sampled_from(["Conta: {name}", "Salvar", "{count} faixa(s)", "nada"]),
           st.dictionaries(st.sampled_from(["name", "count", "extra"]), TEXT, max_size=3))
    def test_t_never_fails(self, language, text, values):
        i18n.set_language(language)
        try:
            result = i18n.t(text, **values)
        except KeyError:
            needed = i18n.placeholders(text)
            self.assertTrue(needed - set(values))
        else:
            self.assertIsInstance(result, str)


if __name__ == "__main__":
    unittest.main()
