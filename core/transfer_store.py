"""Per-account transfer plans with receipts and safe cleanup."""

import json
import re
from pathlib import Path
from typing import Any, Dict, Optional

from core.user_storage import atomic_json, scoped_path, serialized

LEGACY_TRANSFERS = "storage/transfers"
TRANSFER_VERSION = 1
MAX_PLANS = 50
MAX_ENTRIES = 5000
PLAN_ID = re.compile(r"[0-9a-f]{32}\Z")


def transfers_path(plan_id: str) -> Path:
    if not PLAN_ID.fullmatch(plan_id):
        raise ValueError("Identificador de plano inválido.")
    return Path(scoped_path(LEGACY_TRANSFERS, "transfers")) / f"{plan_id}.json"


def transfers_directory() -> Path:
    return Path(scoped_path(LEGACY_TRANSFERS, "transfers"))


@serialized
def save_plan(plan: Dict[str, Any]) -> Dict[str, Any]:
    plan = dict(plan)
    plan["version"] = TRANSFER_VERSION
    plan_id = str(plan.get("id") or "")
    transfers_path(plan_id)
    if not isinstance(plan.get("entries"), list) or len(plan["entries"]) > MAX_ENTRIES:
        raise ValueError("Plano de transferência excede o limite de entradas.")
    known = load_plans()
    if plan_id not in known and len(known) >= MAX_PLANS:
        raise ValueError("Limite de planos por conta atingido. Remova um plano antigo antes de criar outro.")
    atomic_json(transfers_path(plan_id), plan)
    return plan


@serialized
def load_plans() -> Dict[str, Dict[str, Any]]:
    directory = transfers_directory()
    plans: Dict[str, Dict[str, Any]] = {}
    if not directory.is_dir():
        return plans
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("id") == path.stem and PLAN_ID.fullmatch(path.stem):
            plans[str(data["id"])] = data
    return plans


@serialized
def load_plan(plan_id: str) -> Optional[Dict[str, Any]]:
    if not PLAN_ID.fullmatch(str(plan_id)):
        return None
    return load_plans().get(str(plan_id)) or None


@serialized
def find_plan_by_receipt(receipt: str) -> Optional[Dict[str, Any]]:
    for plan in load_plans().values():
        if plan.get("receipt") == receipt:
            return plan
    return None


@serialized
def delete_plan(plan_id: str) -> bool:
    plan = load_plan(str(plan_id))
    if plan is None:
        return False
    path = transfers_path(str(plan_id))
    if path.exists():
        path.unlink()
    return True


@serialized
def set_decision(plan_id: str, position: int, candidate_id: Optional[str]) -> Dict[str, Any]:
    """Persist one reviewed position; None means explicit omission."""
    plan = load_plan(plan_id)
    if not plan or plan.get("playlist_id"):
        raise ValueError("Plano indisponível para revisão.")
    entries = plan.get("entries", [])
    if not isinstance(position, int) or position < 1 or position > len(entries):
        raise ValueError("Posição inválida no plano.")
    entry = entries[position - 1]
    if entry.get("position") != position:
        raise ValueError("Posição inválida no plano.")
    if candidate_id is None:
        entry["decision"] = "skipped"
        entry["candidate_id"] = None
    else:
        candidate_id = str(candidate_id)
        candidate = next((item for item in entry.get("candidates", []) if item["id"] == candidate_id), None)
        if candidate is None:
            raise ValueError("Candidato não pertence ao plano.")
        entry["decision"] = "confirmed"
        entry["candidate_id"] = candidate_id
        entry["candidate_fingerprint"] = candidate["fingerprint"]
    return save_plan(plan)


def count_plans() -> int:
    return len(load_plans())
