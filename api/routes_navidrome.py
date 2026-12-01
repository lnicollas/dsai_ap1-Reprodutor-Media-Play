"""Authenticated Navidrome playback gateway.

Only the opaque token crosses the browser boundary. The account token selects the
account, the playback token is scoped to that account and connection, and the
Subsonic URL/credentials stay inside the server process.
"""

import re

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from api import auth
from api.auth import account
from core import navidrome_config as config
from core import navidrome_library as remote_library
from core import navidrome_playback as playback
from core.i18n import N_
from core.library import load_library
from core.subsonic_client import SubsonicClient, SubsonicError
from core.user_storage import reset_user, select_user

router = APIRouter(prefix="/navidrome", tags=["navidrome"])
RANGE = re.compile(r"^bytes=(?:\d+-\d*|\d*-\d+)$")
MAX_RANGE_CHARS = 64

MSG_NOT_FOUND = N_("Faixa não encontrada.")
MSG_FORBIDDEN = N_("Faixa não autorizada nesta conta.")
MSG_BAD_RANGE = N_("Intervalo de áudio inválido.")
MSG_NO_CONNECTION = N_("Nenhuma conexão Navidrome salva nesta conta.")


class PlaybackRequest(BaseModel):
    track_id: str = Field(min_length=1, max_length=playback.MAX_TRACK_ID)


def build_client(connection):
    """Indirection used by tests so no fake response can be mistaken for live data."""
    return SubsonicClient(connection.server, connection.username, connection.password())


def _connection():
    try:
        connection = config.load_connection()
    except config.ConfigError as error:
        raise HTTPException(400, str(error)) from None
    if connection is None:
        raise HTTPException(400, MSG_NO_CONNECTION)
    return connection


async def optional_account(credentials: HTTPAuthorizationCredentials | None = Depends(auth._bearer)):
    """Bearer selects an account; the audio element can present only the opaque token."""
    return await account(credentials) if credentials is not None else None


def _local_track(track_id, connection=None):
    track = next((item for item in load_library() if item.get("id") == track_id), None)
    if track is None or not remote_library.is_navidrome(track):
        raise HTTPException(404, MSG_NOT_FOUND)
    if connection is not None and track.get("connection_fingerprint") != connection.key_fingerprint:
        raise HTTPException(403, MSG_FORBIDDEN)
    return track


@router.post("/playback-token")
def playback_token(body: PlaybackRequest, user: str = Depends(account)):
    _local_track(body.track_id)
    connection = _connection()
    _local_track(body.track_id, connection)
    try:
        token = playback.issue(user, body.track_id, connection)
    except playback.PlaybackError as error:
        raise HTTPException(400, str(error)) from None
    return {"token": token, "expires_in": playback.TOKEN_SECONDS}


@router.get("/stream/{opaque_token}")
def stream(opaque_token: str, range_header: str | None = Header(default=None, alias="Range"),
           user: str | None = Depends(optional_account)):
    context_token = None
    try:
        if user is None:
            identity, _, _ = playback.resolve(opaque_token)
            context_token = select_user(identity)
        else:
            identity = user
            playback.verify_identity(opaque_token, identity)
        connection = _connection()
        track_id = playback.verify(opaque_token, identity, connection)
        track = _local_track(track_id, connection)
        if range_header is not None:
            if len(range_header) > MAX_RANGE_CHARS or not RANGE.match(range_header):
                raise HTTPException(400, MSG_BAD_RANGE)
        try:
            result = build_client(connection).stream(track["remote_id"], range_header=range_header)
            checked = playback.validate_audio(result)
        except (SubsonicError, playback.PlaybackError) as error:
            raise HTTPException(502, str(error)) from None
        headers = {
            name: value for name, value in checked["headers"].items()
            if name.lower() not in ("content-type", "content-length")
        }
        headers["content-type"] = checked["content_type"]
        headers["content-length"] = str(len(checked["body"]))
        return Response(content=checked["body"], status_code=checked["status"], headers=headers)
    except playback.TokenError as error:
        raise HTTPException(403, str(error)) from None
    finally:
        if context_token is not None:
            reset_user(context_token)
