"""Validated, declarative rules evaluated against the current user's library."""

from datetime import datetime, timedelta, timezone
import math
from core.library_filters import normalized, track_format, missing_metadata
from core.sources import is_local_track, source_type, track_platform, PLATFORMS

TEXT_FIELDS = ("title", "artist", "album", "genre")
TEXT_OPERATORS = ("contains", "equals", "not_contains")
SORT_FIELDS = ("title", "artist", "album", "duration", "format")
MAX_RULES = 20
MAX_TOTAL_RULES = 40
MAX_DEPTH = 3
HISTORY_FIELDS = ("plays", "last_played_days", "never_played")


def validate_rule(rule):
    if not isinstance(rule, dict):
        raise ValueError("Cada regra deve ser um objeto.")
    field = rule.get("field")
    operator = rule.get("operator")
    value = rule.get("value")
    if field in TEXT_FIELDS:
        if operator not in TEXT_OPERATORS:
            raise ValueError("Operador de texto inválido.")
        if not isinstance(value, str) or not value.strip() or len(value) > 200:
            raise ValueError("Informe um texto de 1 a 200 caracteres.")
        value = value.strip()
    elif field == "format":
        if operator not in ("equals", "not_equals"):
            raise ValueError("Operador de formato inválido.")
        if value not in ("mp3", "wav", "flac"):
            raise ValueError("Selecione MP3, WAV ou FLAC.")
    elif field in ("source_type", "platform"):
        if operator not in ("equals", "not_equals"):
            raise ValueError("Operador de origem inválido.")
        choices = ("local", "external", "radio", "navidrome") if field == "source_type" else PLATFORMS
        if value not in choices:
            raise ValueError("Selecione uma origem ou plataforma válida.")
    elif field == "duration":
        if operator not in ("gte", "lte"):
            raise ValueError("Operador de duração inválido.")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("A duração deve ser um número em segundos.")
        if not math.isfinite(value) or value < 0:
            raise ValueError("A duração deve ser finita e não negativa.")
        value = float(value)
    elif field == "rating":
        if operator not in ("gte", "lte"):
            raise ValueError("Operador de nota inválido.")
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 5:
            raise ValueError("A nota deve ser um número inteiro de 0 a 5.")
    elif field == "plays":
        if operator not in ("gte", "lte"):
            raise ValueError("Operador de reproduções inválido.")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100000 or value != int(value):
            raise ValueError("Reproduções: use um número inteiro de 0 a 100000.")
        value = int(value)
    elif field == "last_played_days":
        if operator not in ("within", "older"):
            raise ValueError("Operador de última reprodução inválido.")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 1 <= value <= 3650 or value != int(value):
            raise ValueError("Dias: use um número inteiro de 1 a 3650.")
        value = int(value)
    elif field in ("favorite", "missing_metadata", "never_played"):
        if operator != "equals" or not isinstance(value, bool):
            raise ValueError("A regra deve comparar Sim ou Não.")
    else:
        raise ValueError("Campo de regra inválido.")
    return {"field": field, "operator": operator, "value": value}


def validate_group(group, depth=1, counter=None):
    """Nested group of rules and subgroups (version 2), at most 3 levels and 40 rules."""
    counter = counter if counter is not None else [0]
    if not isinstance(group, dict):
        raise ValueError("Grupo de regras inválido.")
    if depth > MAX_DEPTH:
        raise ValueError(f"Use no máximo {MAX_DEPTH} níveis de grupos.")
    match = group.get("match", "all")
    if match not in ("all", "any"):
        raise ValueError("Escolha combinar todas ou qualquer regra.")
    items = group.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_RULES:
        raise ValueError(f"Cada grupo deve ter entre 1 e {MAX_RULES} itens.")
    result = []
    for item in items:
        if isinstance(item, dict) and "items" in item:
            result.append(validate_group(item, depth + 1, counter))
        else:
            counter[0] += 1
            if counter[0] > MAX_TOTAL_RULES:
                raise ValueError(f"Use no máximo {MAX_TOTAL_RULES} regras no total.")
            result.append(validate_rule(item))
    return {"match": match, "items": result}


def _options(definition):
    sort = definition.get("sort", "title")
    if sort not in SORT_FIELDS:
        raise ValueError("Ordenação inválida.")
    descending = definition.get("descending", False)
    if not isinstance(descending, bool):
        raise ValueError("Direção de ordenação inválida.")
    limit = definition.get("limit", 0)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 0 <= limit <= 10000:
        raise ValueError("O limite deve estar entre 0 e 10000 faixas.")
    return {"sort": sort, "descending": descending, "limit": limit}


def validate_definition(definition):
    if not isinstance(definition, dict):
        raise ValueError("Definição de playlist inválida.")
    if definition.get("version") == 2:
        return dict({"version": 2, "group": validate_group(definition.get("group"))}, **_options(definition))
    rules = definition.get("rules")
    if not isinstance(rules, list) or not 1 <= len(rules) <= MAX_RULES:
        raise ValueError(f"Use entre 1 e {MAX_RULES} regras.")
    match = definition.get("match", "all")
    if match not in ("all", "any"):
        raise ValueError("Escolha combinar todas ou qualquer regra.")
    sort = definition.get("sort", "title")
    if sort not in SORT_FIELDS:
        raise ValueError("Ordenação inválida.")
    descending = definition.get("descending", False)
    if not isinstance(descending, bool):
        raise ValueError("Direção de ordenação inválida.")
    limit = definition.get("limit", 0)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 0 <= limit <= 10000:
        raise ValueError("O limite deve estar entre 0 e 10000 faixas.")
    return {
        "rules": [validate_rule(rule) for rule in rules],
        "match": match,
        "sort": sort,
        "descending": descending,
        "limit": limit,
    }


def history_stats(events):
    """track_id -> (plays, last played datetime) from confirmed history events."""
    stats = {}
    for event in events or ():
        try:
            moment = datetime.fromisoformat(event["played_at"])
        except (KeyError, TypeError, ValueError):
            continue
        plays, last = stats.get(event.get("track_id"), (0, None))
        stats[event.get("track_id")] = (plays + 1, moment if last is None or moment > last else last)
    return stats


def _history_matches(track, rule, stats, now):
    plays, last = stats.get(track.get("id"), (0, None))
    field, operator, expected = rule["field"], rule["operator"], rule["value"]
    if field == "plays":
        return plays >= expected if operator == "gte" else plays <= expected
    if field == "never_played":
        return (plays == 0) == expected
    if last is None:
        return operator == "older"
    recent = last >= now - timedelta(days=expected)
    return recent if operator == "within" else not recent


def uses_history(definition):
    def walk(group):
        return any(walk(item) if "items" in item else item.get("field") in HISTORY_FIELDS for item in group["items"])
    try:
        definition = validate_definition(definition)
    except ValueError:
        return False
    if definition.get("version") == 2:
        return walk(definition["group"])
    return any(rule["field"] in HISTORY_FIELDS for rule in definition["rules"])


def rule_matches(track, rule, stats=None, now=None):
    field, operator, expected = rule["field"], rule["operator"], rule["value"]
    if field in HISTORY_FIELDS:
        return _history_matches(track, rule, stats or {}, now or datetime.now(timezone.utc))
    if field in ("source_type", "platform"):
        actual = source_type(track) if field == "source_type" else track_platform(track)
        equal = actual == expected
        return equal if operator == "equals" else not equal
    if field in TEXT_FIELDS:
        actual = normalized(track.get(field) or "")
        expected = normalized(expected)
        if operator == "contains":
            return expected in actual
        if operator == "not_contains":
            return expected not in actual
        return actual == expected
    if field == "format":
        equal = track_format(track).lower() == expected
        return equal if operator == "equals" else not equal
    if field == "favorite":
        return bool(track.get("favorite", False)) == expected
    if field == "rating":
        from core.ratings import track_rating
        return track_rating(track) >= expected if operator == "gte" else track_rating(track) <= expected
    if field == "missing_metadata":
        return missing_metadata(track) == expected
    if not is_local_track(track):
        return False
    try:
        duration = float(track.get("duration", 0))
    except (TypeError, ValueError):
        return False
    if not math.isfinite(duration) or duration < 0:
        return False
    return duration >= expected if operator == "gte" else duration <= expected


def _duration(track):
    try:
        value = float(track.get("duration", 0))
        return value if math.isfinite(value) and value >= 0 else 0
    except (ValueError, TypeError):
        return 0


def group_matches(track, group, stats, now):
    combine = all if group["match"] == "all" else any
    return combine(group_matches(track, item, stats, now) if "items" in item else rule_matches(track, item, stats, now)
                   for item in group["items"])


def evaluate(definition, library, events=None, now=None):
    definition = validate_definition(definition)
    group = definition["group"] if definition.get("version") == 2 else {"match": definition["match"], "items": definition["rules"]}
    stats, now = history_stats(events), now or datetime.now(timezone.utc)
    tracks = []
    seen = set()
    for track in library:
        identity = track.get("id")
        if not identity or identity in seen:
            continue
        if group_matches(track, group, stats, now):
            tracks.append(track)
            seen.add(identity)
    field = definition["sort"]
    def key(track):
        if field == "duration":
            value = _duration(track)
        elif field == "format":
            value = normalized(track_format(track))
        else:
            value = normalized(track.get(field) or "")
        return value, normalized(track.get("title") or ""), str(track["id"])
    tracks.sort(key=key, reverse=definition["descending"])
    return tracks[:definition["limit"]] if definition["limit"] else tracks
