"""Fixed, account-safe handlers for cooperative jobs.

No caller-supplied function or arbitrary path is ever executed. Each handler
returns a short receipt so retries can recognise effects that already happened.
"""

import os
from typing import Any, Dict

from core import jobs
from core.library import import_uploaded_files, load_library
from core.transfer_plan import build_plan
from core.transfer_store import find_plan_by_receipt, save_plan


def _expected_filename(name: str, digest: str) -> str:
    stem, extension = os.path.splitext(os.path.basename(name))
    return f"{stem}_{digest}{extension.lower()}"


def handle_import_audio(job: Dict[str, Any], item: Dict[str, Any]) -> str:
    """Import one staged file, reusing the receipt when the file is already there."""
    upload = jobs.staged_file(job["id"], item)
    content = upload.read()
    receipt = jobs.hash_bytes(content)
    expected = _expected_filename(upload.name, receipt)
    for track in load_library():
        if os.path.basename(str(track.get("filepath") or "")) == expected:
            return receipt
    import_uploaded_files([upload])
    return receipt


def handle_prepare_transfer(job: Dict[str, Any], item: Dict[str, Any]) -> str:
    """Build one reviewed transfer plan without touching external services."""
    payload = dict(item.get("payload") or {})
    receipt = jobs.digest_payload(payload)
    if find_plan_by_receipt(receipt):
        return receipt
    library = load_library()
    wanted = [str(value) for value in payload.get("source_ids", [])]
    if not wanted:
        raise ValueError("Selecione pelo menos uma faixa de origem.")
    by_id = {str(track.get("id")): track for track in library}
    sources = []
    for track_id in wanted:
        track = by_id.get(track_id)
        if not track:
            raise ValueError("Faixa de origem indisponível.")
        sources.append(track)
    plan = build_plan(
        str(payload.get("name") or "Transferência"),
        str(payload.get("destination") or "Local"),
        sources,
        library,
    )
    plan["receipt"] = receipt
    save_plan(plan)
    return receipt


HANDLERS = {
    "import_audio": handle_import_audio,
    "prepare_transfer": handle_prepare_transfer,
}
