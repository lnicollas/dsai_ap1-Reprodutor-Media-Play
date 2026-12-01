"""Rename and move audio files from their tags, with a preview before applying."""

import os
from pathlib import Path, PurePosixPath
import re
import shutil

from core.library import MEDIA_DIR, load_library, resolve_filepath, save_library
from core.library_filters import normalized
from core.sources import is_local_track
from core.user_storage import scoped_path, serialized

DEFAULT_PATTERN = "{album_artist}/{album}/{track} - {title}"
FIELDS = ("artist", "album_artist", "album", "year", "genre", "track", "title", "format")
UNKNOWN = {"artista desconhecido", "album desconhecido", "genero desconhecido", "n/a", ""}
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
MAX_PART = 120


def clean_part(value):
    """Safe folder/file name on Windows, macOS and Linux."""
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(value)).strip().strip(".")
    value = re.sub(r"\s+", " ", value)[:MAX_PART].strip().strip(".")
    if not value or value in (".", ".."):
        value = "Desconhecido"
    if value.split(".")[0].lower() in RESERVED:
        value = f"_{value}"
    return value


def _field(track, name):
    if name == "track":
        number = str(track.get("track_number") or "").split("/")[0]
        return f"{int(number):02d}" if number.isdigit() else "00"
    if name == "format":
        return Path(track.get("filepath", "")).suffix.lstrip(".").lower()
    if name == "album_artist":
        return _field(track, "album_artist_raw") or _field(track, "artist")
    key = "album_artist" if name == "album_artist_raw" else name
    value = str(track.get(key) or "").strip()
    if name == "year":
        match = re.match(r"\d{4}", value)
        return match.group() if match else ""
    return "" if normalized(value) in UNKNOWN else value


def validate_pattern(pattern):
    pattern = str(pattern or "").strip().strip("/")
    if not pattern or len(pattern) > 300:
        raise ValueError("Informe um padrão de 1 a 300 caracteres.")
    names = re.findall(r"\{([^{}]*)\}", pattern)
    unknown = [name for name in names if name not in FIELDS]
    if unknown:
        raise ValueError(f"Campo desconhecido no padrão: {{{unknown[0]}}}")
    if "{title}" not in pattern:
        raise ValueError("O padrão precisa ter {title}.")
    if "\\" in pattern or ".." in pattern.split("/"):
        raise ValueError("Use / para pastas, sem .. no padrão.")
    return pattern


def render_path(track, pattern):
    """Relative path (POSIX) for a track, extension preserved."""
    pattern = validate_pattern(pattern)
    parts = []
    for piece in pattern.split("/"):
        text = re.sub(r"\{(\w+)\}", lambda match: _field(track, match.group(1)) or "Desconhecido", piece)
        parts.append(clean_part(text))
    extension = Path(track.get("filepath", "")).suffix.lower()
    parts[-1] = clean_part(parts[-1])[:MAX_PART - len(extension)] + extension
    return PurePosixPath(*parts)


def plan(library, pattern, root=None):
    """Preview rows: {track_id, old, new, status} with status move|same|conflict|outside|missing."""
    root = Path(root or scoped_path(MEDIA_DIR, "media")).resolve()
    rows, taken = [], {}
    existing = {str(Path(resolve_filepath(t.get("filepath", ""))).resolve()).casefold()
                for t in library if is_local_track(t) and t.get("filepath")}
    for track in library:
        if not is_local_track(track):
            continue
        path = resolve_filepath(track.get("filepath", ""))
        row = {"track_id": track["id"], "title": track.get("title", ""), "old": path, "new": "", "status": "move"}
        if not path or not os.path.isfile(path):
            row["status"] = "missing"
        elif not Path(path).resolve().is_relative_to(root):
            row["status"] = "outside"
        else:
            target = root / render_path(track, pattern)
            base, number = target, 2
            while str(target).casefold() in taken or (str(target.resolve()).casefold() in existing
                                                     and target.resolve() != Path(path).resolve()):
                target = base.with_name(f"{base.stem} ({number}){base.suffix}")
                number += 1
            row["new"] = str(target)
            taken[str(target).casefold()] = track["id"]
            if target.resolve() == Path(path).resolve():
                row["status"] = "same"
            elif target != base:
                row["status"] = "conflict"
        rows.append(row)
    return rows


def _remove_empty(folder, root):
    folder = Path(folder)
    while folder != root and folder.is_relative_to(root) and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
        folder = folder.parent


@serialized
def apply(pattern, root=None):
    """Move files as planned; each failure is reported without stopping the rest."""
    root = Path(root or scoped_path(MEDIA_DIR, "media")).resolve()
    library = load_library()
    lookup = {track["id"]: track for track in library}
    results = []
    for row in plan(library, pattern, root):
        if row["status"] not in ("move", "conflict"):
            continue
        old, new = Path(row["old"]), Path(row["new"])
        try:
            new.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old), str(new))
            lyrics = old.with_suffix(".lrc")
            if lyrics.is_file():
                shutil.move(str(lyrics), str(new.with_suffix(".lrc")))
            lookup[row["track_id"]]["filepath"] = str(new)
            _remove_empty(old.parent, root)
            results.append(dict(row, ok=True, message="Movido."))
        except OSError as error:
            results.append(dict(row, ok=False, message=str(error)))
    save_library(library)
    return results
