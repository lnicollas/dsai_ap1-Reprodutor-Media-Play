"""Per-account preferences."""

import json
from pathlib import Path

from core.i18n import N_, LANGUAGES
from core.user_storage import atomic_json, scoped_path, serialized

PAGES = (N_("🎧 Tocando Agora"), N_("📚 Biblioteca de Mídias"), N_("🎵 Playlists"), N_("📁 Importar Áudios"), N_("📊 Histórico"),
         N_("✨ Descobrir"), N_("🎁 Retrospectiva"), N_("🎙️ Podcasts"), N_("🧹 Organizar"), N_("⚙️ Configurações"), N_("❓ Ajuda"))
DEFAULTS = {"language": "", "start_page": PAGES[0], "page_size": 50, "restore_queue": True, "confirm_clear_queue": True,
            "theme": "classic", "font_scale": 100, "reduce_motion": False}
LEGACY_FILE = "storage/preferences.json"


def validate_preferences(values):
    if not isinstance(values, dict):
        raise ValueError("Preferências inválidas.")
    result = dict(DEFAULTS)
    result.update({key: value for key, value in values.items() if key in DEFAULTS})
    if result["language"] not in ("", *LANGUAGES):
        raise ValueError("Idioma inválido.")
    if result["start_page"] not in PAGES:
        raise ValueError("Página inicial inválida.")
    size = result["page_size"]
    if isinstance(size, bool) or not isinstance(size, int) or not 10 <= size <= 200:
        raise ValueError("Itens por página: use de 10 a 200.")
    from core.themes import FONT_SCALES, THEMES
    if result["theme"] not in THEMES:
        raise ValueError("Tema inválido.")
    if isinstance(result["font_scale"], bool) or result["font_scale"] not in FONT_SCALES:
        raise ValueError("Tamanho de fonte inválido.")
    for key in ("restore_queue", "confirm_clear_queue", "reduce_motion"):
        if not isinstance(result[key], bool):
            raise ValueError("Preferência inválida.")
    return result


def _path():
    return Path(scoped_path(LEGACY_FILE, "preferences.json"))


@serialized
def load_preferences():
    try:
        return validate_preferences(json.loads(_path().read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return dict(DEFAULTS)


@serialized
def save_preferences(values):
    values = validate_preferences(dict(load_preferences(), **values))
    atomic_json(_path(), values)
    return values
