"""Verified tag edits on audio files, with restore on failure and batch edits."""

from core.i18n import N_
from io import BytesIO
import os
import re
import shutil
import tempfile

from PIL import Image, UnidentifiedImageError

from core.audio_formats import read_audio_tags, write_audio_tags
from core.library import load_library, parse_audio_metadata, resolve_filepath, save_custom_cover, save_library
from core.sources import is_local_track
from core.user_storage import accessible_path, serialized

FIELDS = ("title", "artist", "album", "album_artist", "year", "genre", "track_number")
BATCH_FIELDS = ("artist", "album", "album_artist", "year", "genre")
LABELS = {"title": N_("Título"), "artist": N_("Artista"), "album": N_("Álbum"), "album_artist": N_("Artista do álbum"),
          "year": N_("Ano"), "genre": N_("Gênero"), "track_number": N_("Número da faixa")}
MAX_TEXT = 200
COVER_SIZE = 1000
MAX_COVER_BYTES = 10 * 1024 * 1024


class TagWriteError(ValueError):
    """The file could not be updated; the original was restored."""


def validate_tags(values, require_title=True):
    cleaned = {}
    for field, value in values.items():
        if field not in FIELDS:
            raise ValueError(f"Campo desconhecido: {field}.")
        value = str(value).strip()
        if len(value) > MAX_TEXT:
            raise ValueError(f"{LABELS[field]}: use no máximo {MAX_TEXT} caracteres.")
        if field == "year" and value and not re.fullmatch(r"\d{4}", value):
            raise ValueError("Ano: use quatro dígitos (AAAA).")
        if field == "track_number" and value and not re.fullmatch(r"[1-9]\d{0,3}(/[1-9]\d{0,3})?", value):
            raise ValueError("Número da faixa: use N ou N/M.")
        cleaned[field] = value
    if require_title and not cleaned.get("title", "x"):
        raise ValueError("Informe o título da música.")
    return cleaned


def cover_jpeg(image_bytes):
    """PNG, JPG or WEBP converted to an RGB JPEG of at most 1000 px."""
    if len(image_bytes) > MAX_COVER_BYTES:
        raise ValueError("A capa deve ter no máximo 10 MB.")
    try:
        with Image.open(BytesIO(image_bytes)) as image:
            if image.format not in ("PNG", "JPEG", "WEBP"):
                raise ValueError("Use uma capa PNG, JPG ou WEBP.")
            image = image.convert("RGB")
            image.thumbnail((COVER_SIZE, COVER_SIZE))
            output = BytesIO()
            image.save(output, format="JPEG", quality=90)
            return output.getvalue()
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError("Imagem de capa inválida.") from error


def write_verified(filepath, values, cover=None):
    """Write tags, re-read and compare; restore the original copy on any failure."""
    if not accessible_path(filepath):
        raise ValueError("Arquivo fora da biblioteca do usuário.")
    descriptor, backup = tempfile.mkstemp(suffix=os.path.splitext(filepath)[1])
    os.close(descriptor)
    shutil.copy2(filepath, backup)
    try:
        write_audio_tags(filepath, {field: value for field, value in values.items() if value}, cover)
        written, has_cover = read_audio_tags(filepath)
        wrong = [LABELS[field] for field, value in values.items() if value and written.get(field) != value]
        if wrong or (cover is not None and not has_cover):
            raise TagWriteError("Tags não conferem após gravar: " + ", ".join(wrong or ["capa"]))
    except Exception as error:
        shutil.copy2(backup, filepath)
        if isinstance(error, TagWriteError):
            raise
        raise TagWriteError(f"Não foi possível gravar as tags: {error}") from error
    finally:
        os.unlink(backup)


def _local_track(library, track_id):
    track = next((item for item in library if item["id"] == track_id), None)
    if track is None or not is_local_track(track):
        raise ValueError("Escolha uma faixa local da biblioteca.")
    path = resolve_filepath(track.get("filepath", ""))
    if not path or not os.path.isfile(path):
        raise ValueError("Arquivo de áudio indisponível.")
    return track, path


@serialized
def edit_track(track_id, values, cover_bytes=None):
    """Edit tags in the file and in the library; returns the updated track."""
    values = validate_tags(values)
    library = load_library()
    track, path = _local_track(library, track_id)
    cover = cover_jpeg(cover_bytes) if cover_bytes else None
    write_verified(path, values, cover)
    track.update(values)
    save_library(library)
    if cover is not None:
        save_custom_cover(track_id, BytesIO(cover))
    return next(item for item in load_library() if item["id"] == track_id)


@serialized
def batch_edit(track_ids, values):
    """Apply shared fields (empty ones are kept) and report per track."""
    values = {field: value for field, value in validate_tags(values, require_title=False).items()
              if value and field in BATCH_FIELDS}
    if not values:
        raise ValueError("Preencha pelo menos um campo para editar em lote.")
    results = []
    for track_id in track_ids:
        try:
            edit_track(track_id, values)
        except ValueError as error:
            results.append({"track_id": track_id, "ok": False, "message": str(error)})
        else:
            results.append({"track_id": track_id, "ok": True, "message": "Tags gravadas."})
    return results


@serialized
def reload_tags(track_id):
    """Refresh library metadata from the file, keeping id, favorites and gain."""
    library = load_library()
    track, path = _local_track(library, track_id)
    fresh = parse_audio_metadata(path)
    extra, _ = read_audio_tags(path)
    for field in ("title", "artist", "album", "year", "genre", "duration", "duration_str"):
        track[field] = fresh[field]
    for field in ("album_artist", "track_number"):
        track[field] = extra.get(field, "")
    save_library(library)
    return track
