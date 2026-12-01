"""End-to-end checks of the pages added on 2026-11-28 against a temporary Streamlit server."""

from datetime import datetime, timedelta, timezone
import io
import math
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import soundfile as sf
from playwright.sync_api import expect, sync_playwright

from core.library import import_uploaded_files
from core.listening_history import history_path, history_state
from core.radio import add_station
from core.user_storage import atomic_json, register, reset_user, select_user

USER, PASSWORD = "pages_test", "temporary-pages-password"


def tone(name, seconds=8, rate=16000):
    content = io.BytesIO()
    sf.write(content, [0.1 * math.sin(2 * math.pi * 440 * i / rate) for i in range(rate * seconds)], rate,
             format=name.rsplit(".", 1)[1].upper())
    content.name = name
    return content


def prepare():
    """Account with music, history, a downloaded podcast episode and a radio station."""
    register(USER, PASSWORD)
    token = select_user(USER)
    try:
        tracks = import_uploaded_files([tone("Primeira.flac"), tone("Segunda.mp3"), tone("Terceira.wav")])
        now = datetime.now(timezone.utc)
        state = history_state()
        state["events"] = [{"attempt_id": uuid.uuid4().hex, "track_id": tracks[i % 3]["id"], "title": tracks[i % 3]["title"],
                            "artist": "Artista Desconhecido", "album": "Album Desconhecido",
                            "played_at": (now - timedelta(days=i * 20)).isoformat()} for i in range(4)]
        atomic_json(history_path(), state)
        from core import podcasts
        feed_id, episode_id = "feed_" + "a" * 16, "pod_" + "b" * 16
        folder = podcasts._root() / feed_id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{episode_id}.mp3").write_bytes(tone("ep.mp3").getvalue())
        podcasts._save([{"id": feed_id, "url": "https://feeds.example.com/x.xml", "title": "Podcast de Teste",
                         "author": "Equipe", "description": "", "image": "", "updated_at": now.isoformat(),
                         "episodes": [{"id": episode_id, "guid": "1", "title": "Episódio Um", "published": now.isoformat(),
                                       "duration": 8, "description": "Teste", "audio_url": "https://cdn.example.com/1.mp3",
                                       "audio_type": "audio/mpeg", "size": 0, "position": 0.0, "listened": False,
                                       "file": f"{episode_id}.mp3"}]}])
        add_station("https://stream.example.com/jazz.mp3", "Rádio Jazz")
    finally:
        reset_user(token)


def ready(page):
    expect(page.get_by_test_id("stApp")).to_have_attribute("data-test-script-state", "notRunning")


def go(page, label):
    ready(page)
    page.get_by_text(label, exact=True).click()
    ready(page)


def check_pages(page):
    frame = page.frame_locator('iframe[src*="media_play_browser"]')
    audio = frame.locator("audio")
    go(page, "✨ Descobrir")
    expect(page.get_by_text("Mais tocadas", exact=True).first).to_be_visible()
    page.get_by_role("button", name="▶ Tocar").first.click()
    assert audio.evaluate("""async (a) => {
        for(let i=0;i<100 && !a.src;i++) await new Promise(r=>setTimeout(r,50));
        return Boolean(a.src);
    }"""), "Discover play did not load the player"

    go(page, "🎁 Retrospectiva")
    expect(page.get_by_text("Reproduções", exact=True).first).to_be_visible()
    page.get_by_role("tab", name="Conquistas e metas").click()
    expect(page.get_by_text("Conquistas (", exact=False).first).to_be_visible()

    go(page, "🎙️ Podcasts")
    expect(page.get_by_text("Podcast de Teste", exact=False).first).to_be_visible()
    page.get_by_role("button", name="▶ Tocar").first.click()
    assert audio.evaluate("""async (a) => {
        for(let i=0;i<100 && tracks[index]?.title!=='Episódio Um';i++) await new Promise(r=>setTimeout(r,50));
        return tracks[index]?.title==='Episódio Um' && a.src.startsWith('data:audio/mpeg');
    }"""), "Podcast episode did not reach the player"

    go(page, "🧹 Organizar")
    page.get_by_role("button", name="🔍 Procurar duplicatas").click()
    expect(page.get_by_text("Nenhuma duplicata encontrada.", exact=True)).to_be_visible()

    go(page, "📚 Biblioteca de Mídias")
    page.get_by_text("Álbuns", exact=True).click()
    ready(page)
    page.get_by_role("button", name="Álbum desconhecido").click()
    expect(page.get_by_role("button", name="← Voltar")).to_be_visible()
    page.get_by_role("button", name="← Voltar").click()
    page.get_by_text("Lista", exact=True).click()
    ready(page)
    page.get_by_label("🔍 Buscar por título, artista ou álbum:").fill("format:flac")
    page.keyboard.press("Enter")
    expect(page.get_by_text("Exibindo 1 de 4 faixas", exact=False)).to_be_visible()
    page.get_by_label("🔍 Buscar por título, artista ou álbum:").fill("source:radio")
    page.keyboard.press("Enter")
    page.get_by_role("button", name="📻 Ouvir rádio").click()
    expect(page.get_by_text("Rádio Jazz", exact=False).first).to_be_visible()
    page.get_by_role("button", name="⏹ Parar rádio").click()

    go(page, "⚙️ Configurações")
    page.get_by_label("🌐 Idioma / Language").click()
    page.get_by_role("option", name="English").click()
    expect(page.get_by_text("🎧 Now Playing", exact=True)).to_be_visible()
    expect(page.get_by_role("tab", name="Preferences")).to_be_visible()
    page.get_by_label("🌐 Idioma / Language").click()
    page.get_by_role("option", name="Português (Brasil)").click()
    expect(page.get_by_text("🎧 Tocando Agora", exact=True)).to_be_visible()
    assert page.get_by_test_id("stException").count() == 0


def run():
    with tempfile.TemporaryDirectory() as directory:
        os.environ["MEDIA_PLAY_DATA"] = directory
        prepare()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        log = open(Path(directory) / "server.log", "w", encoding="utf-8")
        process = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless=true",
                                    f"--server.port={port}", "--browser.gatherUsageStats=false",
                                    "--server.fileWatcherType=none"], stdout=log, stderr=log)
        try:
            for _ in range(100):
                try:
                    urllib.request.urlopen(url + "/_stcore/health", timeout=1)
                    break
                except OSError:
                    time.sleep(.2)
            with sync_playwright() as playwright:
                options = {"headless": True, "args": ["--autoplay-policy=no-user-gesture-required"]}
                if os.environ.get("BROWSER_EXECUTABLE"):
                    options["executable_path"] = os.environ["BROWSER_EXECUTABLE"]
                browser = playwright.chromium.launch(**options)
                page = browser.new_page(locale="pt-BR", viewport={"width": 1500, "height": 1100})
                page.goto(url)
                page.get_by_label("Usuário", exact=True).fill(USER)
                page.get_by_label("Senha", exact=True).fill(PASSWORD)
                page.get_by_role("button", name="Continuar", exact=True).click()
                check_pages(page)
                browser.close()
            print("PASS: Descobrir, Retrospectiva, Podcasts, Organizar, navegação por álbum, busca avançada, rádio e troca de idioma")
        finally:
            process.terminate()
            process.wait(timeout=15)
            log.close()


if __name__ == "__main__":
    run()
