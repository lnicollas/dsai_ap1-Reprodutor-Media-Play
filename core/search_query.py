"""Advanced library search: `artist:"a b" year:>2000 -genre:rock OR fav:sim`."""

import math
import re

from core.library_filters import normalized, track_format
from core.playback_queue import duration_seconds
from core.sources import is_local_track, track_platform

FIELDS = {
    "title": "title", "titulo": "title", "título": "title",
    "artist": "artist", "artista": "artist",
    "album": "album", "álbum": "album",
    "genre": "genre", "genero": "genre", "gênero": "genre",
    "year": "year", "ano": "year",
    "dur": "duration", "duration": "duration", "duracao": "duration", "duração": "duration",
    "format": "format", "formato": "format",
    "fav": "favorite", "favorite": "favorite", "favorita": "favorite",
    "source": "source", "origem": "source",
    "platform": "platform", "plataforma": "platform",
    "plays": "plays", "reproducoes": "plays", "reproduções": "plays",
    "lyrics": "lyrics", "letra": "lyrics",
    "rating": "rating", "nota": "rating", "stars": "rating", "estrelas": "rating",
}
TEXT = ("title", "artist", "album", "genre", "platform")
NUMBERS = ("year", "duration", "plays", "rating")
BOOLEANS = ("favorite", "lyrics")
TRUE = {"sim", "s", "yes", "y", "true", "1"}
FALSE = {"nao", "não", "n", "no", "false", "0"}
SOURCES = {"local": "local", "link": "external", "external": "external", "externo": "external", "radio": "radio", "rádio": "radio"}
MAX_LENGTH = 500
MAX_TERMS = 30


class SearchSyntaxError(ValueError):
    def __init__(self, message, position):
        super().__init__(message)
        self.position = position


def is_advanced(query):
    return bool(re.search(r'(^|\s)-\S|"|\w:|(^|\s)OR(\s|$)', query or ""))


def _tokens(query):
    """Yield (text, position, quoted) splitting on spaces outside quotes."""
    position, length = 0, len(query)
    while position < length:
        if query[position].isspace():
            position += 1
            continue
        start, buffer, quoted = position, [], False
        while position < length and not query[position].isspace():
            if query[position] == '"':
                end = query.find('"', position + 1)
                if end < 0:
                    raise SearchSyntaxError("Aspas sem fechamento.", position)
                buffer.append(query[position + 1:end])
                quoted = True
                position = end + 1
            else:
                buffer.append(query[position])
                position += 1
        yield "".join(buffer), start, quoted


def _duration(text, position):
    match = re.fullmatch(r"(\d{1,3}):([0-5]\d)", text)
    if match:
        return int(match.group(1)) * 60 + int(match.group(2))
    return _number(text, position)


def _number(text, position):
    try:
        value = float(text.replace(",", "."))
    except ValueError:
        raise SearchSyntaxError(f"Número inválido: {text}", position) from None
    if not math.isfinite(value):
        raise SearchSyntaxError(f"Número inválido: {text}", position)
    return value


def _numeric(field, text, position):
    parse = _duration if field == "duration" else _number
    if ".." in text:
        low, _, high = text.partition("..")
        return ("between", (parse(low, position), parse(high, position)))
    match = re.match(r"(>=|<=|>|<|=)?(.*)", text)
    operator, value = match.group(1) or "=", match.group(2)
    if not value:
        raise SearchSyntaxError("Falta o valor depois do operador.", position)
    return (operator, parse(value, position))


def _term(raw, position, quoted):
    negate = raw.startswith("-") and len(raw) > 1 and not quoted
    body = raw[1:] if negate else raw
    name, separator, value = body.partition(":")
    if not separator:
        return {"field": "any", "operator": "contains", "value": normalized(body), "negate": negate}
    field = FIELDS.get(normalized(name)) or FIELDS.get(name.lower())
    if field is None:
        if quoted:
            return {"field": "any", "operator": "contains", "value": normalized(body), "negate": negate}
        raise SearchSyntaxError(f"Campo desconhecido: {name}", position)
    if not value:
        raise SearchSyntaxError(f"Falta o valor de {name}:", position)
    if field in NUMBERS:
        operator, parsed = _numeric(field, value, position)
    elif field in BOOLEANS:
        lowered = normalized(value)
        if lowered not in TRUE | FALSE:
            raise SearchSyntaxError(f"Use sim ou não em {name}:", position)
        operator, parsed = "=", lowered in TRUE
    elif field == "source":
        if normalized(value) not in SOURCES:
            raise SearchSyntaxError("Origem: use local, link ou radio.", position)
        operator, parsed = "=", SOURCES[normalized(value)]
    elif field == "format":
        operator, parsed = "=", normalized(value)
    else:
        exact = value.startswith("=")
        operator, parsed = ("equals" if exact else "contains"), normalized(value[1:] if exact else value)
    return {"field": field, "operator": operator, "value": parsed, "negate": negate}


def parse_query(query):
    """Return alternatives (OR) of term lists (AND)."""
    if len(query or "") > MAX_LENGTH:
        raise SearchSyntaxError("A busca deve ter no máximo 500 caracteres.", MAX_LENGTH)
    alternatives, current, count = [], [], 0
    for raw, position, quoted in _tokens(query or ""):
        if raw == "OR" and not quoted:
            if not current:
                raise SearchSyntaxError("OR precisa de termos dos dois lados.", position)
            alternatives.append(current)
            current = []
            continue
        count += 1
        if count > MAX_TERMS:
            raise SearchSyntaxError("Use no máximo 30 termos.", position)
        current.append(_term(raw, position, quoted))
    if not current and alternatives:
        raise SearchSyntaxError("OR precisa de termos dos dois lados.", len(query))
    if current:
        alternatives.append(current)
    return alternatives


def _compare(operator, actual, expected):
    if operator == "between":
        low, high = expected
        return low <= actual <= high
    return {"=": actual == expected, ">": actual > expected, "<": actual < expected,
            ">=": actual >= expected, "<=": actual <= expected}[operator]


def _actual(track, field, context):
    if field == "year":
        match = re.match(r"\d{4}", str(track.get("year") or ""))
        return int(match.group()) if match else None
    if field == "duration":
        return duration_seconds(track) if is_local_track(track) else None
    if field == "plays":
        return context.get("plays", {}).get(track.get("id"), 0)
    if field == "rating":
        from core.ratings import track_rating
        return track_rating(track)
    if field == "favorite":
        return bool(track.get("favorite", False))
    if field == "lyrics":
        return bool(context.get("has_lyrics", lambda item: False)(track))
    if field == "source":
        return track.get("source_type") if track.get("source_type") in ("external", "radio") else "local"
    if field == "format":
        return track_format(track)
    if field == "platform":
        return normalized(track_platform(track))
    return normalized(track.get(field) or "")


def term_matches(track, term, context):
    field, operator, expected = term["field"], term["operator"], term["value"]
    if field == "any":
        result = any(expected in normalized(track.get(name) or "") for name in ("title", "artist", "album"))
    else:
        actual = _actual(track, field, context)
        if field in NUMBERS:
            result = actual is not None and _compare(operator, actual, expected)
        elif field in TEXT:
            result = actual == expected if operator == "equals" else expected in actual
        else:
            result = actual == expected
    return result != term["negate"]


def search(library, query, context=None):
    alternatives = parse_query(query)
    if not alternatives:
        return list(library)
    context = context or {}
    return [track for track in library
            if any(all(term_matches(track, term, context) for term in terms) for terms in alternatives)]
