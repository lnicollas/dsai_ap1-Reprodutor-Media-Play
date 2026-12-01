from datetime import date
import json
from pathlib import Path
import tempfile
import unittest

from scripts import session_cost

DAY = date(2026, 11, 27)


def line(message_id, timestamp="2026-11-27T20:00:00Z", model="claude-opus-5-5", **usage):
    usage = {"input_tokens": 10, "output_tokens": 100, "cache_read_input_tokens": 1000, **usage}
    return json.dumps({"timestamp": timestamp, "requestId": "req_" + message_id,
                       "message": {"id": message_id, "model": model, "usage": usage}})


class SessionCostTests(unittest.TestCase):
    def test_each_response_is_counted_once(self):
        totals = session_cost.collect([line("a"), line("a"), line("b")], DAY)
        self.assertEqual(totals["claude-opus-5-5"]["output"], 200)

    def test_day_follows_sao_paulo_time(self):
        lines = [line("late", "2026-11-28T02:30:00Z"), line("next", "2026-11-28T03:30:00Z")]
        totals = session_cost.collect(lines, DAY)
        self.assertEqual(totals["claude-opus-5-5"]["input"], 10)

    def test_invalid_and_synthetic_lines_are_ignored(self):
        lines = ["not json", json.dumps({"message": "text"}), json.dumps({"message": {"usage": {}}}),
                 line("no-time", timestamp=None), line("fake", model="<synthetic>")]
        self.assertEqual(session_cost.collect(lines, DAY), {})

    def test_cache_writes_are_split_by_ttl(self):
        detailed = session_cost.usage_tokens({"cache_creation_input_tokens": 30, "cache_creation": {
            "ephemeral_5m_input_tokens": 10, "ephemeral_1h_input_tokens": 20}})
        legacy = session_cost.usage_tokens({"cache_creation_input_tokens": 30})
        self.assertEqual((detailed["cache_write_5m"], detailed["cache_write_1h"]), (10, 20))
        self.assertEqual((legacy["cache_write_5m"], legacy["cache_write_1h"]), (30, 0))

    def test_cost_uses_price_table_and_unknown_models_have_none(self):
        tokens = {"input": 1_000_000, "output": 1_000_000, "cache_write_5m": 1_000_000,
                  "cache_write_1h": 1_000_000, "cache_read": 1_000_000}
        self.assertAlmostEqual(session_cost.cost("claude-opus-5-5", tokens), 37.2)
        self.assertIsNone(session_cost.cost("other-model", tokens))

    def test_render_lists_models_and_total(self):
        totals = session_cost.collect([line("a"), line("b", model="other-model")], DAY)
        section = session_cost.render(totals)
        self.assertIn("| other-model | 10 | 100 | 0 | 0 | 1.000 | n/d |", section)
        self.assertIn("**Total estimado:** US$ 0,00", section)
        self.assertIn("Nenhuma resposta", session_cost.render({}))

    def test_write_replaces_only_cost_section(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "2026-11-27.md"
            path.write_text("# Sessão\n\n## Pedido\n\noi\n\n## Custo\n\nvelho\n\n## Notas\n\nfim\n", encoding="utf-8")
            session_cost.write_section(path, DAY, "## Custo\n\nnovo\n")
            text = path.read_text(encoding="utf-8")
            self.assertEqual(text, "# Sessão\n\n## Pedido\n\noi\n\n## Custo\n\nnovo\n\n## Notas\n\nfim\n")
            created = Path(folder) / "nova" / "2026-11-28.md"
            session_cost.write_section(created, date(2026, 11, 28), "## Custo\n\nx\n")
            self.assertEqual(created.read_text(encoding="utf-8"), "# Sessão 2026-11-28\n\n## Custo\n\nx\n")

    def test_main_reads_transcripts_and_skips_empty_days(self):
        with tempfile.TemporaryDirectory() as folder:
            nested = Path(folder) / "session" / "subagents"
            nested.mkdir(parents=True)
            (nested / "agent.jsonl").write_text(line("a") + "\n", encoding="utf-8")
            self.assertEqual(session_cost.main(["--date", "2026-11-26", "--transcripts", folder, "--write"]), 0)
            self.assertEqual(session_cost.collect(session_cost.read_lines(folder), DAY)["claude-opus-5-5"]["output"], 100)

    def test_transcripts_dir_matches_claude_code_naming(self):
        path = session_cost.transcripts_dir(Path("/home/u/dsai_ap2-Media"), Path("/home/u"))
        self.assertEqual(path, Path("/home/u/.claude/projects/-home-u-dsai-ap2-Media"))


if __name__ == "__main__":
    unittest.main()
