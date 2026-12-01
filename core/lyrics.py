"""Synchronized lyrics: LRC parsing and per-track lookup (upload, sidecar, embedded)."""

from pathlib import Path
import re

from core.i18n import N_
from core.user_storage import scoped_path, accessible_path, serialized

MAX_BYTES = 256 * 1024
MAX_LINES = 2000
MAX_LINE_LENGTH = 500
LEGACY_LYRICS_DIR = "storage/lyrics"
_STAMP = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
_TAG = re.compile(r"^\[([a-zA-Z#]+):(.*)\]\s*$")


def decode_lyrics(content):
    """Bytes from uploads or files: UTF-8 (BOM allowed) with a Latin-1 fallback."""
    if isinstance(content, str):
        return content
    if len(content) > MAX_BYTES:
        raise ValueError("A letra deve ter no máximo 256 KB.")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("latin-1")


def _stamp_seconds(match):
    minutes, seconds, fraction = match.groups()
    value = int(minutes) * 60 + int(seconds)
    if fraction:
        value += int(fraction) / (10 ** len(fraction))
    return value


def parse_lrc(text):
    """Return {"synced": bool, "lines": [{"time": seconds|None, "text": str}]}."""
    text = decode_lyrics(text)
    offset = 0.0
    timed, plain = [], []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        tag = _TAG.match(line)
        if tag and not _STAMP.match(line):
            if tag.group(1).lower() == "offset":
                try:
                    offset = int(tag.group(2).strip()) / 1000
                except ValueError:
                    pass
            continue
        stamps = []
        while True:
            match = _STAMP.match(line)
            if not match:
                break
            stamps.append(_stamp_seconds(match))
            line = line[match.end():].lstrip()
        content = line[:MAX_LINE_LENGTH]
        if stamps:
            timed.extend((stamp, content) for stamp in stamps)
        else:
            plain.append(content)
    if timed:
        # Positive offset in LRC means lyrics appear earlier.
        ordered = sorted(timed, key=lambda item: item[0])[:MAX_LINES]
        lines = [{"time": round(max(0.0, stamp - offset), 3), "text": content} for stamp, content in ordered]
        return {"synced": True, "lines": lines}
    return {"synced": False, "lines": [{"time": None, "text": content} for content in plain[:MAX_LINES]]}


def active_line(lines, position):
    """Index of the line being sung at `position`, or -1 before the first stamp."""
    current = -1
    for index, line in enumerate(lines):
        if line["time"] is None or line["time"] > position:
            break
        current = index
    return current


def _uploaded_path(track_id):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", str(track_id)):
        raise ValueError("Faixa inválida.")
    return Path(scoped_path(LEGACY_LYRICS_DIR, "lyrics")) / f"{track_id}.lrc"


@serialized
def save_lyrics(track_id, content):
    text = decode_lyrics(content)
    parsed = parse_lrc(text)
    if not parsed["lines"]:
        raise ValueError("O arquivo não contém linhas de letra.")
    path = _uploaded_path(track_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return parsed


@serialized
def delete_lyrics(track_id):
    path = _uploaded_path(track_id)
    if path.exists():
        path.unlink()
        return True
    return False


def _sidecar(filepath):
    if not filepath or not accessible_path(filepath):
        return None
    candidate = Path(filepath).with_suffix(".lrc")
    if candidate.is_file() and candidate.stat().st_size <= MAX_BYTES:
        return candidate.read_bytes()
    return None


def embedded_lyrics(filepath):
    """SYLT/USLT from ID3, LYRICS/UNSYNCEDLYRICS from FLAC Vorbis comments."""
    from core.audio_formats import read_audio
    try:
        audio = read_audio(filepath)
    except ValueError:
        return None
    tags = getattr(audio, "tags", None)
    if not tags:
        return None
    if hasattr(tags, "getall"):
        for frame in tags.getall("SYLT"):
            if frame.format == 2 and frame.text:
                stamps = "\n".join(f"[{ms // 60000:02d}:{ms % 60000 / 1000:05.2f}]{text}" for text, ms in frame.text)
                return stamps
        for frame in tags.getall("USLT"):
            if str(frame.text).strip():
                return str(frame.text)
        return None
    for key in ("LYRICS", "UNSYNCEDLYRICS"):
        values = tags.get(key) or tags.get(key.lower())
        if values and str(values[0]).strip():
            return str(values[0])
    return None


def track_lyrics(track):
    """Lyrics for a library track, or None. Priority: upload, sidecar .lrc, embedded."""
    try:
        uploaded = _uploaded_path(track.get("id", ""))
    except ValueError:
        return None
    if uploaded.is_file():
        return dict(parse_lrc(uploaded.read_bytes()), source=N_("upload"))
    filepath = track.get("filepath", "")
    sidecar = _sidecar(filepath)
    if sidecar is not None:
        parsed = parse_lrc(sidecar)
        if parsed["lines"]:
            return dict(parsed, source=N_("arquivo .lrc"))
    if filepath and Path(filepath).is_file():
        text = embedded_lyrics(filepath)
        if text:
            parsed = parse_lrc(text)
            if parsed["lines"]:
                return dict(parsed, source=N_("tag do arquivo"))
    return None


def format_stamp(seconds):
    """`[mm:ss.xx]` body for LRC; negatives become zero."""
    centiseconds = int(round(max(0.0, float(seconds)) * 100))
    minutes, rest = divmod(centiseconds, 6000)
    return f"{minutes:02d}:{rest // 100:02d}.{rest % 100:02d}"


def parse_stamp(text):
    """Seconds from `mm:ss`, `mm:ss.x` or `mm:ss.xx`; ValueError otherwise."""
    match = re.fullmatch(r"\s*(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\s*", str(text))
    if not match or int(match.group(2)) > 59:
        raise ValueError("Use o tempo no formato mm:ss.xx.")
    return _stamp_seconds(match)


def build_lrc(lines, title="", artist=""):
    """LRC text from [{"time": seconds|None, "text": str}]; untimed lines are kept plain."""
    output = []
    if title:
        output.append(f"[ti:{title}]")
    if artist:
        output.append(f"[ar:{artist}]")
    for line in lines[:MAX_LINES]:
        text = str(line.get("text", ""))[:MAX_LINE_LENGTH].replace("\n", " ")
        stamp = line.get("time")
        output.append(f"[{format_stamp(stamp)}]{text}" if stamp is not None else text)
    return "\n".join(output) + "\n"


def shift_lines(lines, seconds):
    return [dict(line, time=None if line.get("time") is None else round(max(0.0, line["time"] + seconds), 2))
            for line in lines]


def lines_from_text(text):
    return [{"time": None, "text": line.strip()} for line in str(text).splitlines() if line.strip()][:MAX_LINES]


def apply_stamps(lines, stamps):
    """Give the first len(stamps) lines the marked times; the rest stay untimed."""
    result = []
    for position, line in enumerate(lines):
        stamp = stamps[position] if position < len(stamps) else None
        if stamp is not None:
            try:
                stamp = round(max(0.0, float(stamp)), 2)
            except (TypeError, ValueError):
                stamp = None
        result.append({"time": stamp, "text": line.get("text", "")})
    return result
