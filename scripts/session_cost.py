"""Somar tokens e custo das sessões do Claude Code de um dia.

Uso:
    python scripts/session_cost.py                 # hoje, imprime a tabela
    python scripts/session_cost.py --date 2026-11-27 --write
"""

import argparse
from collections import defaultdict
from datetime import date, datetime
import json
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
TIMEZONE = ZoneInfo("America/Sao_Paulo")
KINDS = ("input", "output", "cache_write_5m", "cache_write_1h", "cache_read")
LABELS = {
    "input": "Entrada", "output": "Saída", "cache_write_5m": "Cache 5 min",
    "cache_write_1h": "Cache 1 h", "cache_read": "Leitura cache",
}
# US$ por milhão de tokens, preço de tabela da API da Anthropic.
PRICES = {
    "claude-opus-5-5": {"input": 4, "output": 20, "cache_write_5m": 5, "cache_write_1h": 8, "cache_read": .20},
    "claude-sonnet-5-5": {"input": 2, "output": 10, "cache_write_5m": 2.5, "cache_write_1h": 4, "cache_read": .10},
    "claude-haiku-5-5": {"input": .10, "output": .50, "cache_write_5m": .125, "cache_write_1h": .20, "cache_read": .01},
    "claude-fable-5-2": {"input": 8, "output": 40, "cache_write_5m": 10, "cache_write_1h": 16, "cache_read": .20},
}


def transcripts_dir(project=ROOT, home=Path.home()):
    """Pasta onde o Claude Code guarda as transcrições deste projeto."""
    return home / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(project))


def usage_tokens(usage):
    """Separar o uso de uma resposta nos tipos de token cobrados."""
    created = usage.get("cache_creation") or {}
    hour = created.get("ephemeral_1h_input_tokens", 0)
    minutes = created.get("ephemeral_5m_input_tokens")
    if minutes is None:
        minutes = max(usage.get("cache_creation_input_tokens", 0) - hour, 0)
    return {
        "input": usage.get("input_tokens", 0), "output": usage.get("output_tokens", 0),
        "cache_write_5m": minutes, "cache_write_1h": hour,
        "cache_read": usage.get("cache_read_input_tokens", 0),
    }


def collect(lines, day):
    """Totais por modelo das respostas do dia, contando cada resposta uma vez."""
    totals = defaultdict(lambda: dict.fromkeys(KINDS, 0))
    seen = set()
    for line in lines:
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        message = record.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("usage"), dict):
            continue
        identity = message.get("id") or record.get("requestId")
        if not identity or identity in seen:
            continue
        try:
            moment = datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00"))
        except (KeyError, AttributeError, ValueError):
            continue
        if moment.astimezone(TIMEZONE).date() != day:
            continue
        seen.add(identity)
        model = message.get("model", "desconhecido")
        if model.startswith("<"):
            continue  # respostas sintéticas do cliente, sem cobrança
        for kind, amount in usage_tokens(message["usage"]).items():
            totals[model][kind] += amount
    return dict(totals)


def cost(model, tokens):
    prices = PRICES.get(model)
    if prices is None:
        return None
    return sum(tokens[kind] * prices[kind] for kind in KINDS) / 1_000_000


def money(value):
    return f"{value:.2f}".replace(".", ",")


def read_lines(folder):
    for path in sorted(Path(folder).glob("**/*.jsonl")):
        with open(path, encoding="utf-8") as handle:
            yield from handle


def render(totals):
    """Seção ## Custo em Markdown."""
    lines = [
        "## Custo", "",
        "_Gerado por `scripts/session_cost.py` a partir das transcrições do Claude Code;_",
        "_estimativa pelo preço de tabela da API (US$ por milhão de tokens)._", "",
    ]
    if not totals:
        return "\n".join(lines + ["Nenhuma resposta do agente registrada neste dia.", ""])
    lines.append("| Modelo | " + " | ".join(LABELS[k] for k in KINDS) + " | Custo (US$) |")
    lines.append("|---" * (len(KINDS) + 2) + "|")
    known = 0.0
    for model in sorted(totals):
        tokens = totals[model]
        value = cost(model, tokens)
        known += value or 0
        shown = "n/d" if value is None else money(value)
        lines.append(f"| {model} | " + " | ".join(f"{tokens[k]:,}".replace(",", ".") for k in KINDS) + f" | {shown} |")
    lines += ["", f"**Total estimado:** US$ {money(known)}", ""]
    return "\n".join(lines)


def write_section(path, day, section):
    """Substituir só a seção ## Custo do arquivo da sessão."""
    path = Path(path)
    text = path.read_text(encoding="utf-8") if path.exists() else f"# Sessão {day.isoformat()}\n"
    match = re.search(r"^## Custo\b.*?(?=^## |\Z)", text, flags=re.M | re.S)
    if match:
        text = text[:match.start()] + section + ("\n" if text[match.end():] else "") + text[match.end():]
    else:
        text = text.rstrip("\n") + "\n\n" + section
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", type=date.fromisoformat, default=datetime.now(TIMEZONE).date())
    parser.add_argument("--transcripts", type=Path, default=transcripts_dir())
    parser.add_argument("--write", action="store_true", help="atualizar prompts/sessoes/<data>.md")
    args = parser.parse_args(argv)
    totals = collect(read_lines(args.transcripts), args.date)
    section = render(totals)
    if args.write:
        if not totals:
            return 0  # não cria sessão para dias sem resposta do agente
        write_section(ROOT / "prompts" / "sessoes" / f"{args.date.isoformat()}.md", args.date, section)
    else:
        sys.stdout.write(section)
    return 0


if __name__ == "__main__":
    sys.exit(main())
