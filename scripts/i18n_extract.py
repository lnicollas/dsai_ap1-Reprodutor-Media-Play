"""List every translatable text: t("...")/N_("...") literals and fixed error messages.

Uso:
    python scripts/i18n_extract.py            # imprime as chaves
    python scripts/i18n_extract.py --missing  # chaves sem tradução em cada idioma
"""

import ast
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("app.py", "ui", "core", "api")
ERRORS = {"ValueError", "FeedError", "BackupError", "SearchSyntaxError", "TagWriteError", "DuplicateTrackError"}


def _files():
    for name in SOURCES:
        path = ROOT / name
        yield from sorted(path.rglob("*.py")) if path.is_dir() else [path]


def _literal(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.strip() else None


def keys_in(source):
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and node.args:
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            text = _literal(node.args[0])
            if text is None:
                continue
            if name in ("t", "N_"):
                found.add(text)
            elif name in ERRORS:
                found.add(text)
    return found


def extract():
    keys = set()
    for path in _files():
        keys |= keys_in(path.read_text(encoding="utf-8"))
    return sorted(keys)


def missing(code, keys=None):
    keys = keys if keys is not None else extract()
    try:
        catalog = json.loads((ROOT / "locales" / f"{code}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        catalog = {}
    return [key for key in keys if not str(catalog.get(key, "")).strip()]


def main(argv):
    keys = extract()
    if "--missing" in argv:
        sys.path.insert(0, str(ROOT))
        from core.i18n import LANGUAGES, SOURCE
        for code in LANGUAGES:
            if code != SOURCE:
                print(f"{code}: {len(missing(code, keys))} faltando")
        return 0
    print("\n".join(keys))
    print(f"# {len(keys)} chaves", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
