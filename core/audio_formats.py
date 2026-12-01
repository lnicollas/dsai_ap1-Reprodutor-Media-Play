"""Format recognition and native tag handling shared by import and playback."""

import os

import mutagen
from mutagen.flac import FLAC
from mutagen.mp3 import MP3
from mutagen.wave import WAVE
from mutagen.flac import Picture
from mutagen.id3 import APIC, TIT2, TPE1, TPE2, TALB, TDRC, TCON, TRCK


AUDIO_TYPES = {
    ".mp3": (MP3, "audio/mpeg"),
    ".wav": (WAVE, "audio/wav"),
    ".flac": (FLAC, "audio/flac"),
}


def supported_audio(filename):
    """Extensions are case insensitive; content is checked separately."""
    extension = os.path.splitext(os.fspath(filename))[1].lower()
    return extension in AUDIO_TYPES


def audio_mime_type(filename):
    extension = os.path.splitext(os.fspath(filename))[1].lower()
    if extension not in AUDIO_TYPES:
        raise ValueError(f"Formato de áudio não suportado: {extension}")
    return AUDIO_TYPES[extension][1]


def read_audio(source, filename=None):
    """Reject corrupt files and extensions that disagree with actual content."""
    name = filename if filename is not None else os.fspath(source)
    extension = os.path.splitext(name)[1].lower()
    if extension not in AUDIO_TYPES:
        raise ValueError(f"Formato de áudio não suportado: {extension}")
    expected_class = AUDIO_TYPES[extension][0]
    try:
        audio = mutagen.File(source)
        # Streams sem nome (upload) podem não pontuar MP3 MPEG-2.5 no detector.
        # O parser do formato esperado ainda valida os frames, sem aceitar lixo.
        if audio is None:
            if hasattr(source, "seek"):
                source.seek(0)
            audio = expected_class(source)
    except (mutagen.MutagenError, OSError, ValueError, EOFError) as error:
        raise ValueError(f"Arquivo inválido ou ilegível: {name}") from error
    if not isinstance(audio, expected_class):
        raise ValueError(f"Conteúdo incompatível com a extensão: {name}")
    return audio


VORBIS_FIELDS = {"title": "title", "artist": "artist", "album": "album", "album_artist": "albumartist",
                 "year": "date", "genre": "genre", "track_number": "tracknumber"}
ID3_FIELDS = {"title": TIT2, "artist": TPE1, "album": TALB, "album_artist": TPE2,
              "year": TDRC, "genre": TCON, "track_number": TRCK}


def write_audio_tags(filepath, values, cover=None):
    """Write Vorbis comments for FLAC and native ID3 chunks for WAV/MP3.

    `cover` is JPEG bytes that replace the front cover picture.
    """
    audio = read_audio(filepath)
    if audio.tags is None:
        audio.add_tags()
    if isinstance(audio, FLAC):
        for field, tag in VORBIS_FIELDS.items():
            if field in values:
                audio[tag] = [str(values[field])]
        if cover is not None:
            kept = [picture for picture in audio.pictures if picture.type != 3]
            audio.clear_pictures()
            for picture in kept:
                audio.add_picture(picture)
            picture = Picture()
            picture.type, picture.mime, picture.desc, picture.data = 3, "image/jpeg", "Cover", cover
            audio.add_picture(picture)
    else:
        for field, frame in ID3_FIELDS.items():
            if field in values:
                audio.tags.add(frame(encoding=3, text=str(values[field])))
        if cover is not None:
            audio.tags.delall("APIC")
            audio.tags.add(APIC(encoding=3, mime="image/jpeg", type=3, desc="Cover", data=cover))
    audio.save()


def read_audio_tags(filepath):
    """Current text tags (only those present) and whether a front cover exists."""
    audio = read_audio(filepath)
    tags = audio.tags
    values = {}
    if isinstance(audio, FLAC):
        for field, tag in VORBIS_FIELDS.items():
            found = (tags or {}).get(tag) if tags else None
            if found:
                values[field] = str(found[0])
        has_cover = any(picture.type == 3 for picture in audio.pictures)
    else:
        for field, frame in ID3_FIELDS.items():
            found = tags.getall(frame.__name__) if tags else []
            if found and found[0].text:
                values[field] = str(found[0].text[0])
        has_cover = bool(tags and any(frame.type == 3 for frame in tags.getall("APIC")))
    return values, has_cover
