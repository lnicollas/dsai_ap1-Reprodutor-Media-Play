"""Gettext-style translations: the Portuguese text is the key, catalogs live in locales/."""

from contextvars import ContextVar
from functools import lru_cache
import json
from pathlib import Path
import string

LOCALES = Path(__file__).resolve().parents[1] / "locales"
SOURCE = "pt"
LANGUAGES = {
    "pt": "Português (Brasil)", "en": "English", "es": "Español", "fr": "Français",
    "it": "Italiano", "de": "Deutsch", "nl": "Nederlands", "pl": "Polski", "ru": "Русский",
    "tr": "Türkçe", "ja": "日本語", "zh": "中文（简体）", "ko": "한국어",
}
# Idiomas adicionados depois: cada um entra aqui junto com o seu catálogo em locales/.
EXTRA_LANGUAGES = {
    "sw": "Kiswahili",
    "fil": "Filipino",
    "bn": "বাংলা",
    "ur": "اردو",
    "fa": "فارسی",
    "he": "עברית",
    "ar": "العربية",
    "hi": "हिन्दी",
    "th": "ไทย",
    "vi": "Tiếng Việt",
    "ms": "Bahasa Melayu",
    "id": "Bahasa Indonesia",
    "ca": "Català",
    "et": "Eesti",
    "lv": "Latviešu",
    "lt": "Lietuvių",
    "sk": "Slovenčina",
    "sl": "Slovenščina",
    "sr": "Српски",
    "hr": "Hrvatski",
    "bg": "Български",
    "ro": "Română",
    "hu": "Magyar",
    "el": "Ελληνικά",
    "fi": "Suomi",
    "nb": "Norsk bokmål",
    "da": "Dansk",
    "sv": "Svenska",
    "cs": "Čeština",
    "uk": "Українська",
}
LANGUAGES.update(EXTRA_LANGUAGES)
RTL = {"ar", "he", "fa", "ur"}
ALIASES = {"no": "nb", "nn": "nb", "tl": "fil", "iw": "he", "in": "id"}
_language = ContextVar("language", default=SOURCE)


@lru_cache(maxsize=None)
def catalog(code):
    if code == SOURCE:
        return {}
    path = LOCALES / f"{code}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {key: value for key, value in data.items() if isinstance(key, str) and isinstance(value, str)}


def set_language(code):
    return _language.set(code if code in LANGUAGES else SOURCE)


def current_language():
    return _language.get()


def placeholders(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def t(text, **values):
    """Translate `text` to the current language; missing entries fall back to Portuguese."""
    if not isinstance(text, str):
        return str(text)
    translated = catalog(_language.get()).get(text, text)
    if not values:
        return translated
    try:
        return translated.format(**values)
    except (KeyError, IndexError, ValueError):
        return text.format(**values)


def best_language(accept_language):
    """Pick a supported language from an Accept-Language header value."""
    for part in str(accept_language or "").split(","):
        code = part.split(";")[0].strip().lower()
        for candidate in (code, code.split("-")[0]):
            candidate = ALIASES.get(candidate, candidate)
            if candidate in LANGUAGES:
                return candidate
    return SOURCE


def N_(text):
    """Mark a constant for translation where it is defined; `t()` translates it on display."""
    return text


def is_rtl(code=None):
    """Arabic, Hebrew, Persian and Urdu are written right to left."""
    return (code or _language.get()) in RTL
