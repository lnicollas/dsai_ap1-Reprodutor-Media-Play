"""FastAPI entry point: `uvicorn api.main:app`."""

import os

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from api import auth, routes_history, routes_library, routes_navidrome, routes_playlists, routes_queue

app = FastAPI(
    title="Media Play API",
    version="1.0.0",
    description="Biblioteca, playlists, fila, histórico e reprodução Navidrome das contas do Media Play.",
)

# O player do browser busca o áudio e o BPM diretamente do gateway; o token opaco
# é a única credencial nessa requisição, então CORS não precisa de cookies.
_ORIGINS = os.environ.get("MEDIA_PLAY_CORS_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in _ORIGINS if origin.strip()] or ["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Range", "Content-Type"],
    allow_credentials=False,
)


class Credentials(BaseModel):
    username: str = Field(max_length=40)
    password: str = Field(max_length=256)


@app.post("/auth/token", tags=["autenticação"])
def token(body: Credentials):
    return {"access_token": auth.login(body.username, body.password), "token_type": "bearer",
            "expires_in": auth.TOKEN_SECONDS}


@app.post("/auth/logout", status_code=204, tags=["autenticação"])
def logout(token: str = Depends(auth.current_token)):
    auth.logout(token)


@app.get("/health", tags=["status"])
def health():
    return {"status": "ok"}


for router in (routes_library.router, routes_playlists.router, routes_queue.router,
               routes_history.router, routes_navidrome.router):
    app.include_router(router)
