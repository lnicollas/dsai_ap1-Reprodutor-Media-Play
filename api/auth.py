"""Bearer tokens kept in memory, with a short lockout after repeated failures."""

import secrets
import threading
import time

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from core.user_storage import account_name, authenticate, select_user

TOKEN_SECONDS = 12 * 3600
MAX_FAILURES = 5
LOCK_SECONDS = 60
_tokens = {}
_failures = {}
_guard = threading.Lock()
_bearer = HTTPBearer(auto_error=False)


def reset():
    with _guard:
        _tokens.clear()
        _failures.clear()


def login(username, password, now=None):
    now = time.time() if now is None else now
    try:
        key = account_name(username)
    except ValueError:
        key = str(username).strip().lower()
    with _guard:
        count, since = _failures.get(key, (0, 0))
        if count >= MAX_FAILURES and now - since < LOCK_SECONDS:
            raise HTTPException(429, "Muitas tentativas. Aguarde um minuto.")
    identity = authenticate(username, password)
    with _guard:
        if identity is None:
            count, since = _failures.get(key, (0, now))
            if now - since >= LOCK_SECONDS:
                count, since = 0, now
            _failures[key] = (count + 1, since)
            raise HTTPException(401, "Usuário ou senha inválidos.")
        _failures.pop(key, None)
        token = secrets.token_urlsafe(32)
        _tokens[token] = (identity, now + TOKEN_SECONDS)
    return token


def logout(token):
    with _guard:
        _tokens.pop(token, None)


def _token(credentials):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "Envie Authorization: Bearer <token>.", headers={"WWW-Authenticate": "Bearer"})
    return credentials.credentials


async def account(credentials: HTTPAuthorizationCredentials = Depends(_bearer)):
    """Resolve the token and select the account for this request's context.

    Async on purpose: it runs in the request task, so the selected account is
    copied into the worker thread of each sync endpoint. A sync dependency would
    set it in a separate thread context that the endpoint never sees.
    """
    token = _token(credentials)
    with _guard:
        identity, expires = _tokens.get(token, (None, 0))
        if identity is None or expires < time.time():
            _tokens.pop(token, None)
            raise HTTPException(401, "Token inválido ou expirado.", headers={"WWW-Authenticate": "Bearer"})
    select_user(identity)
    return identity


def current_token(credentials: HTTPAuthorizationCredentials = Depends(_bearer)):
    return _token(credentials)
