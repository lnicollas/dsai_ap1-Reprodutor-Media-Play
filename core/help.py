"""User guide topics in Markdown, per language with an English fallback."""

from pathlib import Path
import re

from core.library_filters import normalized

DOCS = Path(__file__).resolve().parents[1] / "docs" / "ajuda"
FALLBACK = "en"


def language_folder(language):
    for code in (language, FALLBACK, "pt"):
        folder = DOCS / code
        if folder.is_dir() and any(folder.glob("*.md")):
            return code, folder
    raise FileNotFoundError("Guia do usuário não encontrado.")


def topics(language):
    """[(slug, title, markdown)] in file order."""
    _, folder = language_folder(language)
    result = []
    for path in sorted(folder.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        match = re.match(r"#\s+(.+)", text)
        result.append((path.stem, match.group(1).strip() if match else path.stem, text))
    return result


def search(language, query):
    """Topics whose text has every word of the query, with the first matching line."""
    words = [normalized(word) for word in str(query or "").split() if word.strip()]
    if not words:
        return []
    results = []
    for slug, title, text in topics(language):
        plain = normalized(text)
        if all(word in plain for word in words):
            line = next((line.strip("#|- ") for line in text.splitlines() if normalized(line) and words[0] in normalized(line)), title)
            results.append((slug, title, line))
    return results
