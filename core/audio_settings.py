"""Per-account equalizer, loudness normalization and fade settings."""

from functools import lru_cache
import json
import math
import os
from pathlib import Path
import re

from core.user_storage import atomic_json, scoped_path, serialized

BANDS = (60, 230, 910, 3600, 14000)
BAND_LABELS = ("60 Hz", "230 Hz", "910 Hz", "3,6 kHz", "14 kHz")
GAIN_LIMIT = 12.0
MAX_FADE = 12.0
PRESETS = {
    "Plano": [0, 0, 0, 0, 0],
    "Graves": [6, 4, 0, 0, 0],
    "Vocal": [-2, 0, 4, 3, 0],
    "Rock": [4, 2, -1, 2, 4],
    "Pop": [-1, 2, 4, 2, -1],
    "Jazz": [3, 1, -1, 1, 3],
    "Clássica": [4, 2, 0, 2, 4],
}
VISUALIZERS = ("off", "spectrum", "oscilloscope", "both")
DEFAULTS = {"eq": [0.0] * len(BANDS), "normalize": False, "fade_seconds": 0.0, "visualizer": "off"}
LEGACY_SETTINGS = os.path.join("storage", "audio_settings.json")


def _number(value, low, high, message):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(message)
    if not low <= value <= high:
        raise ValueError(message)
    return float(value)


def validate_gain(value):
    return _number(value, -GAIN_LIMIT, GAIN_LIMIT, "O ganho deve ficar entre -12 e +12 dB.")


def validate_settings(settings):
    if not isinstance(settings, dict):
        raise ValueError("Configuração de áudio inválida.")
    eq = settings.get("eq", DEFAULTS["eq"])
    if not isinstance(eq, list) or len(eq) != len(BANDS):
        raise ValueError("O equalizador tem 5 bandas.")
    normalize = settings.get("normalize", False)
    if not isinstance(normalize, bool):
        raise ValueError("Normalização deve ser Sim ou Não.")
    visualizer = settings.get("visualizer", "off")
    if visualizer not in VISUALIZERS:
        raise ValueError("Visualizador inválido.")
    return {
        "eq": [validate_gain(value) for value in eq],
        "visualizer": visualizer,
        "normalize": normalize,
        "fade_seconds": _number(settings.get("fade_seconds", 0), 0, MAX_FADE, "A transição deve ter de 0 a 12 segundos."),
    }


def is_default(settings):
    return validate_settings(settings) == DEFAULTS


def preset_name(eq):
    return next((name for name, values in PRESETS.items() if [float(v) for v in values] == list(eq)), "Personalizado")


def _settings_path():
    return Path(scoped_path(LEGACY_SETTINGS, "audio_settings.json"))


@serialized
def load_audio_settings():
    """Missing or damaged files fall back to defaults; the file itself is kept."""
    path = _settings_path()
    try:
        return validate_settings(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {key: list(value) if isinstance(value, list) else value for key, value in DEFAULTS.items()}


@serialized
def save_audio_settings(settings):
    settings = validate_settings(settings)
    atomic_json(_settings_path(), settings)
    return settings


@serialized
def set_track_gain(track_id, gain):
    from core.library import load_library, save_library
    gain = validate_gain(gain)
    library = load_library()
    for track in library:
        if track["id"] == track_id:
            track["gain_db"] = gain
            save_library(library)
            return True
    return False


def track_gain(track):
    try:
        return validate_gain(track.get("gain_db", 0))
    except ValueError:
        return 0.0


def _parse_gain(text):
    match = re.match(r"\s*([+-]?\d+(?:\.\d+)?)\s*dB", str(text), flags=re.I)
    return max(-GAIN_LIMIT, min(GAIN_LIMIT, float(match.group(1)))) if match else None


@lru_cache(maxsize=512)
def _replaygain_cached(filepath, modified, size):
    from core.audio_formats import read_audio
    try:
        audio = read_audio(filepath)
    except ValueError:
        return None
    tags = getattr(audio, "tags", None)
    if not tags:
        return None
    if hasattr(tags, "getall"):
        for frame in tags.getall("TXXX"):
            if frame.desc.lower() == "replaygain_track_gain" and frame.text:
                return _parse_gain(frame.text[0])
        return None
    values = tags.get("REPLAYGAIN_TRACK_GAIN") or tags.get("replaygain_track_gain")
    return _parse_gain(values[0]) if values else None


def replaygain_db(filepath):
    """Track gain from ReplayGain tags, or None when the file has none."""
    try:
        info = os.stat(filepath)
    except OSError:
        return None
    # Tamanho junto da data: regravar a tag no mesmo instante ainda invalida o cache.
    return _replaygain_cached(filepath, info.st_mtime_ns, info.st_size)
