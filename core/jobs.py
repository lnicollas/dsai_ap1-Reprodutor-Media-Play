"""Account-scoped cooperative jobs with staging, receipts and honest resumes."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import shutil
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from core.user_storage import (
    atomic_json,
    current_user,
    reset_user,
    scoped_path,
    select_user,
    serialized,
)

LEGACY_JOBS = "storage/jobs"
JOB_VERSION = 1
JOB_ID = re.compile(r"[0-9a-f]{32}\Z")
KINDS = ("import_audio", "prepare_transfer")
ACTIVE_STATES = ("running", "cancel_requested")
UNFINISHED_STATES = ("queued", "running", "cancel_requested")
TERMINAL_STATES = ("succeeded", "completed_with_errors", "failed", "cancelled", "interrupted")
ITEM_STATES = ("pending", "running", "done", "failed", "skipped", "unavailable")
MAX_ITEMS = 200
MAX_JOB_BYTES = 200 * 1024 * 1024
MAX_STAGING_BYTES = 1024 * 1024 * 1024
MAX_TITLE = 120
MAX_ERROR = 300
AUDIO_EXTENSIONS = (".mp3", ".wav", ".flac")

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="media-play-jobs")
_futures: Dict[str, Any] = {}
_future_guard = threading.Lock()


class JobError(ValueError):
    """Invalid job input or state transition."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def jobs_directory() -> Path:
    return Path(scoped_path(LEGACY_JOBS, "jobs"))


def job_path(job_id: str) -> Path:
    if not JOB_ID.fullmatch(str(job_id)):
        raise JobError("Identificador de tarefa inválido.")
    return jobs_directory() / f"{job_id}.json"


def job_directory(job_id: str) -> Path:
    if not JOB_ID.fullmatch(str(job_id)):
        raise JobError("Identificador de tarefa inválido.")
    return jobs_directory() / str(job_id)


def staging_directory(job_id: str) -> Path:
    return job_directory(job_id) / "staging"


def _safe_name(value: Any) -> str:
    name = os.path.basename(str(value or "").replace("\\", "/"))
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("._")
    return (name[:120] or "arquivo")


def _safe_error(error: BaseException) -> str:
    text = str(error) or error.__class__.__name__
    text = re.sub(r"(?:[A-Za-z]:)?\\[^\s\"']+", lambda match: os.path.basename(match.group(0)), text)
    text = re.sub(r"/(?:Users|home|tmp|var)/[^\s\"']+", lambda match: os.path.basename(match.group(0)), text)
    return text[:MAX_ERROR]


def _worker_token() -> str:
    return f"{os.getpid()}:{threading.get_ident()}"


def _refresh_progress(job: Dict[str, Any]) -> None:
    items = job.get("items", [])
    job["progress"] = {
        "total": len(items),
        "done": sum(item.get("state") == "done" for item in items),
        "failed": sum(item.get("state") == "failed" for item in items),
        "skipped": sum(item.get("state") in ("skipped", "unavailable") for item in items),
    }


@serialized
def save_job(job: Dict[str, Any]) -> Dict[str, Any]:
    job = dict(job)
    job["version"] = JOB_VERSION
    job_path(job.get("id", ""))
    if not isinstance(job.get("items"), list):
        raise JobError("Itens da tarefa inválidos.")
    _refresh_progress(job)
    job["updated_at"] = _now()
    atomic_json(job_path(job["id"]), job)
    return job


@serialized
def load_job(job_id: str) -> Optional[Dict[str, Any]]:
    try:
        path = job_path(job_id)
    except JobError:
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("id") == path.stem else None


@serialized
def load_jobs() -> List[Dict[str, Any]]:
    directory = jobs_directory()
    if not directory.is_dir():
        return []
    jobs = []
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("id") == path.stem and JOB_ID.fullmatch(path.stem):
            jobs.append(data)
    return sorted(jobs, key=lambda item: item.get("created_at", ""), reverse=True)


def list_jobs() -> List[Dict[str, Any]]:
    """Jobs visible in the current account, newest first."""
    return load_jobs()


@serialized
def create_job(kind: str, title: str, items: Iterable[Dict[str, Any]], owner: Optional[str] = None) -> Dict[str, Any]:
    if kind not in KINDS:
        raise JobError("Tipo de tarefa inválido.")
    entries = [dict(item) for item in items]
    if not entries or len(entries) > MAX_ITEMS:
        raise JobError("A tarefa deve ter de 1 a 200 itens.")
    normalized = []
    for index, item in enumerate(entries, 1):
        payload = item.get("payload")
        if payload is not None:
            try:
                payload = json.loads(json.dumps(payload, ensure_ascii=False))
            except (TypeError, ValueError) as error:
                raise JobError("Dados da tarefa inválidos.") from error
        normalized.append({
            "index": index,
            "label": _safe_name(item.get("label") or f"Item {index}")[:120],
            "state": "pending",
            "attempts": 0,
            "receipt": None,
            "error": None,
            "staged": None,
            "bytes": 0,
            "payload": payload,
        })
    job = {
        "id": uuid.uuid4().hex,
        "version": JOB_VERSION,
        "kind": kind,
        "title": str(title or kind)[:MAX_TITLE],
        "owner": owner or current_user(),
        "state": "queued",
        "created_at": _now(),
        "updated_at": _now(),
        "worker_id": None,
        "error": None,
        "items": normalized,
        "progress": {"total": len(normalized), "done": 0, "failed": 0, "skipped": 0},
    }
    return save_job(job)


@serialized
def staging_usage() -> int:
    directory = jobs_directory()
    if not directory.is_dir():
        return 0
    return sum(path.stat().st_size for path in directory.rglob("*") if path.is_file())


@serialized
def stage_files(job_id: str, files: Iterable[Any]) -> Dict[str, Any]:
    """Copy uploads into the account's job staging before any background work."""
    job = load_job(job_id)
    if not job:
        raise JobError("Tarefa não encontrada nesta conta.")
    if job["kind"] != "import_audio" or job["state"] not in ("queued", "interrupted"):
        raise JobError("Esta tarefa não aceita arquivos.")
    uploads = list(files)
    if not uploads or len(uploads) != len(job["items"]):
        raise JobError("Número de arquivos diferente dos itens da tarefa.")
    used = staging_usage() - sum(int(item.get("bytes") or 0) for item in job["items"])
    target = staging_directory(job_id)
    if target.is_dir():
        shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True, exist_ok=True)
    staged = []
    for item, upload in zip(job["items"], uploads):
        name = _safe_name(getattr(upload, "name", item.get("label")))
        extension = Path(name).suffix.lower()
        if extension not in AUDIO_EXTENSIONS:
            raise JobError("Formato não suportado: use MP3, WAV ou FLAC.")
        getter = getattr(upload, "getbuffer", None)
        content = bytes(getter() if callable(getter) else upload.read())
        if not content:
            raise JobError("Arquivo vazio.")
        used += len(content)
        if len(content) > MAX_JOB_BYTES or used > MAX_STAGING_BYTES:
            raise JobError("Limite de armazenamento da tarefa excedido.")
        relative = name
        count = 2
        while (target / relative).exists():
            stem = Path(name).stem
            relative = f"{stem}_{count}{extension}"
            count += 1
        (target / relative).write_bytes(content)
        item["staged"] = relative
        item["label"] = _safe_name(name)
        item["bytes"] = len(content)
        staged.append(relative)
    return save_job(job)


def staged_file(job_id: str, item: Dict[str, Any]) -> "StagedUpload":
    name = item.get("staged")
    if not name or Path(name).name != name or not Path(name).suffix.lower() in AUDIO_EXTENSIONS:
        raise JobError("Arquivo temporário indisponível.")
    path = staging_directory(job_id) / name
    if not path.is_file():
        raise JobError("Arquivo temporário indisponível.")
    return StagedUpload(path, item.get("label") or name)


class StagedUpload:
    """Upload-compatible view of a staged file for the existing importer."""

    def __init__(self, path: Path, name: str):
        self.path = path
        self.name = str(name or path.name)

    def getbuffer(self):
        return memoryview(self.path.read_bytes())

    def read(self):
        return self.path.read_bytes()


@serialized
def _active_count(owner: Optional[str], exclude: str = "") -> int:
    return sum(
        job.get("state") in ACTIVE_STATES and job.get("id") != exclude
        for job in load_jobs()
        if owner is None or job.get("owner") == owner
    )


def _submitted_for_owner(owner: Optional[str], exclude: str) -> bool:
    """Include queued submissions whose worker has not changed state yet."""
    with _future_guard:
        candidates = [(other, future) for other, future in _futures.items() if other != exclude]
    for other, future in candidates:
        if future.done():
            continue
        other_job = load_job(other)
        if other_job and (owner is None or other_job.get("owner") == owner):
            return True
    return False


def submit_job(job_id: str) -> Dict[str, Any]:
    job = load_job(job_id)
    if not job:
        raise JobError("Tarefa não encontrada nesta conta.")
    if job["state"] not in ("queued", "interrupted"):
        raise JobError("Tarefa não está disponível para execução.")
    if _active_count(job.get("owner"), exclude=job_id) or _submitted_for_owner(job.get("owner"), job_id):
        raise JobError("Já existe uma tarefa ativa nesta conta.")
    with _future_guard:
        if job_id in _futures:
            raise JobError("Tarefa já está em execução.")
        future = _executor.submit(_run_job, job_id, job.get("owner") or current_user())
        _futures[job_id] = future
    future.add_done_callback(lambda done: _futures.pop(job_id, None))
    return job


def execute_inline(job_id: str) -> Dict[str, Any]:
    """Run a queued job in the caller thread; useful for tests and local scripts."""
    job = load_job(job_id)
    if not job:
        raise JobError("Tarefa não encontrada nesta conta.")
    return _run_job(job_id, job.get("owner") or current_user() or "")


def _run_job(job_id: str, owner: Optional[str]) -> Dict[str, Any]:
    from core.job_handlers import HANDLERS

    token = select_user(owner)
    try:
        job = load_job(job_id)
        if not job or job["state"] not in ("queued", "cancel_requested"):
            return job or {}
        job["state"] = "running"
        job["worker_id"] = _worker_token()
        job["error"] = None
        save_job(job)
        handler = HANDLERS.get(job.get("kind"))
        if handler is None:
            raise JobError("Tipo de tarefa inválido.")
        for index, item in enumerate(job["items"]):
            current = load_job(job_id)
            if not current or current["state"] == "cancel_requested":
                break
            if item["state"] in ("done", "skipped", "unavailable"):
                continue
            item["state"] = "running"
            item["attempts"] += 1
            save_job(job)
            try:
                receipt = handler(job, item)
                item["state"] = "done"
                item["receipt"] = receipt
                item["error"] = None
            except Exception as error:  # one bad item must not hide the others
                item["state"] = "failed"
                item["error"] = _safe_error(error)
            current = load_job(job_id)
            if current and current["state"] in ("cancel_requested", "cancelled"):
                current["items"][index] = item
                save_job(current)
            else:
                save_job(job)
        final = load_job(job_id) or job
        if final["state"] == "cancel_requested":
            final["state"] = "cancelled"
            for item in final["items"]:
                if item["state"] in ("pending", "running"):
                    item["state"] = "skipped"
        else:
            failed = any(item["state"] == "failed" for item in final["items"])
            final["state"] = "completed_with_errors" if failed else "succeeded"
        final["worker_id"] = None
        return save_job(final)
    except Exception as error:
        job = load_job(job_id) or {"id": job_id, "items": []}
        job["state"] = "failed"
        job["error"] = _safe_error(error)
        job["worker_id"] = None
        return save_job(job)
    finally:
        reset_user(token)


@serialized
def cancel_job(job_id: str) -> bool:
    job = load_job(job_id)
    if not job or job["state"] in TERMINAL_STATES:
        return False
    if job["state"] == "queued":
        job["state"] = "cancelled"
        for item in job["items"]:
            if item["state"] == "pending":
                item["state"] = "skipped"
    else:
        job["state"] = "cancel_requested"
    return bool(save_job(job))


@serialized
def retry_job(job_id: str) -> Dict[str, Any]:
    job = load_job(job_id)
    if not job or job["state"] not in TERMINAL_STATES:
        raise JobError("Tarefa não pode ser retomada.")
    if job["state"] in ("succeeded", "cancelled") and not any(
        item["state"] in ("failed", "unavailable") for item in job["items"]
    ):
        raise JobError("Não há itens para retomar.")
    for item in job["items"]:
        if item["state"] in ("failed", "unavailable", "running"):
            item["state"] = "pending"
            item["error"] = None
    job["state"] = "queued"
    job["error"] = None
    job["worker_id"] = None
    if job["kind"] == "import_audio":
        for item in job["items"]:
            if item["state"] == "pending" and not (
                item.get("staged") and staging_directory(job_id).joinpath(item["staged"]).is_file()
            ):
                item["state"] = "unavailable"
                item["error"] = "Arquivo temporário indisponível."
    return save_job(job)


@serialized
def delete_job(job_id: str) -> bool:
    job = load_job(job_id)
    if not job:
        return False
    if job["state"] in ACTIVE_STATES or job_id in _futures:
        raise JobError("Tarefa ativa não pode ser removida.")
    directory = job_directory(job_id)
    if directory.is_dir():
        shutil.rmtree(directory, ignore_errors=True)
    path = job_path(job_id)
    if path.exists():
        path.unlink()
    return True


@serialized
def reconcile_jobs() -> int:
    """Mark executions whose worker disappeared without silently resuming writes."""
    active_threads = {thread.ident for thread in threading.enumerate()}
    changed = 0
    for job in load_jobs():
        if job.get("state") not in ACTIVE_STATES:
            continue
        worker = str(job.get("worker_id") or "")
        pid, _, ident = worker.partition(":")
        alive = (
            pid == str(os.getpid())
            and bool(ident)
            and ident.isdigit()
            and int(ident) in active_threads
        )
        if alive:
            continue
        job["state"] = "interrupted"
        job["worker_id"] = None
        for item in job.get("items", []):
            if item.get("state") == "running":
                item["state"] = "pending"
            if job.get("kind") == "import_audio" and item.get("state") == "pending":
                name = item.get("staged")
                if not name or not staging_directory(job["id"]).joinpath(name).is_file():
                    item["state"] = "unavailable"
                    item["error"] = "Arquivo temporário indisponível."
        save_job(job)
        changed += 1
    return changed


def job_report(job_id: str) -> Dict[str, List[Dict[str, Any]]]:
    job = load_job(job_id)
    if not job:
        raise JobError("Tarefa não encontrada nesta conta.")
    report: Dict[str, List[Dict[str, Any]]] = {
        "done": [], "failed": [], "skipped": [], "pending": []
    }
    for item in job["items"]:
        row = {
            "position": item["index"],
            "label": item["label"],
            "message": item.get("error") or "",
            "receipt": item.get("receipt") or "",
        }
        if item["state"] == "done":
            report["done"].append(row)
        elif item["state"] == "failed":
            report["failed"].append(row)
        elif item["state"] in ("skipped", "unavailable"):
            report["skipped"].append(row)
        else:
            report["pending"].append(row)
    return report


def digest_payload(payload: Dict[str, Any]) -> str:
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def hash_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
