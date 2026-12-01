"""Per-account activity log (last 1,000 events), never storing secrets or file paths."""

import csv
from datetime import datetime, timezone
from io import StringIO
import json
from pathlib import Path
import re

from core.i18n import N_
from core.user_storage import atomic_json, scoped_path, serialized, user_directory

LIMIT = 1000
LEGACY_FILE = "storage/activity.json"
KINDS = {
    "login": N_("Login"), "password": N_("Troca de senha"), "import": N_("Importação"),
    "delete": N_("Exclusão"), "backup": N_("Backup"), "restore": N_("Restauração"),
    "organize": N_("Organização de arquivos"), "merge": N_("Mesclagem de duplicatas"),
    "podcast": N_("Podcast"), "history": N_("Histórico"), "settings": N_("Configurações"),
}
_SECRET = re.compile(r"(senha|password|token)\s*[:=]\s*\S+", re.I)
_PATH = re.compile(r"(?:[A-Za-z]:\\|/)(?:[^\s/\\]+[/\\])+[^\s/\\]*")


def clean(summary):
    """Short summary without anything that looks like a secret or an absolute path."""
    text = _SECRET.sub(r"\1: ***", str(summary or ""))
    text = _PATH.sub("…", text)
    return " ".join(text.split())[:200]


def _path():
    return Path(scoped_path(LEGACY_FILE, "activity.json"))


@serialized
def load_activity():
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []


@serialized
def log_activity(kind, summary="", now=None):
    """Append an event for the current account; silently ignored outside an account."""
    if kind not in KINDS:
        raise ValueError("Tipo de atividade inválido.")
    if user_directory() is None:
        return None
    moment = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()
    event = {"at": moment, "kind": kind, "summary": clean(summary)}
    events = (load_activity() + [event])[-LIMIT:]
    atomic_json(_path(), events)
    return event


def filter_activity(events, kinds=()):
    chosen = [event for event in events if not kinds or event.get("kind") in kinds]
    return sorted(chosen, key=lambda event: event.get("at", ""), reverse=True)


def export_activity(events):
    output = StringIO()
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(["Data/hora (UTC)", "Tipo", "Resumo"])
    for event in events:
        writer.writerow([event.get("at", ""), event.get("kind", ""), event.get("summary", "")])
    return "﻿" + output.getvalue()
