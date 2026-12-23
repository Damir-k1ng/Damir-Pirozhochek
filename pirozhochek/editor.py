# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Видеоредактор с шаблонами: скачивает готовую сборку и открывает её в браузере."""
import functools
import http.server
import os
import shutil
import tempfile
import threading
import urllib.error
import urllib.request
import webbrowser
import zipfile

from . import REPO_URL, __version__
from .media import HOME, UserError

MARK = "pirozhochek-editor.json"
LOCAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dist", "editor")
ARCHIVE = f"{REPO_URL}/releases/download/v{__version__}/pirozhochek-editor.zip"


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm",
                      ".woff2": "font/woff2", ".webp": "image/webp", ".webmanifest": "application/manifest+json"}

    def end_headers(self):
        # Без этих заголовков браузер не даёт нейросетям редактора работать в несколько потоков.
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *args):
        pass


def ready(folder):
    return os.path.isfile(os.path.join(folder, MARK)) and os.path.isfile(os.path.join(folder, "index.html"))


def download(folder, log=print):
    """Скачивает сборку своей версии. Недокачанный архив не остаётся в папке программы."""
    parent = os.path.dirname(folder)
    os.makedirs(parent, exist_ok=True)
    log(f"Скачиваю редактор: {ARCHIVE}")
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        archive, unpacked = os.path.join(tmp, "editor.zip"), os.path.join(tmp, "editor")
        try:
            with urllib.request.urlopen(ARCHIVE, timeout=60) as src, open(archive, "wb") as dst:
                shutil.copyfileobj(src, dst)
            with zipfile.ZipFile(archive) as z:
                z.extractall(unpacked)
        except (urllib.error.URLError, OSError, zipfile.BadZipFile) as e:
            raise UserError(f"не удалось скачать редактор ({e}). Проверьте интернет или соберите его сами: bash editor/build.sh")
        if not ready(unpacked):
            raise UserError("в скачанном архиве нет редактора, попробуйте позже")
        shutil.rmtree(folder, ignore_errors=True)
        os.rename(unpacked, folder)


def find(folder=None, log=print):
    if folder:
        folder = os.path.abspath(os.path.expanduser(folder))
        if not ready(folder):
            raise UserError(f"в папке {folder} нет собранного редактора")
        return folder
    if ready(LOCAL):
        return LOCAL
    folder = os.path.join(HOME, "editor", __version__)
    if not ready(folder):
        download(folder, log)
    return folder


def server(folder, port):
    handler = functools.partial(Handler, directory=folder)
    try:
        return http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    except OSError:
        raise UserError(f"порт {port} занят. Редактор уже открыт или нужен другой порт: --port {port + 1}")


def serve(folder=None, port=8321, browser=True, log=print):
    # Порт постоянный: браузер хранит проекты отдельно для каждого адреса.
    with server(find(folder, log), port) as s:
        url = f"http://127.0.0.1:{s.server_address[1]}/"
        log(f"Редактор открыт: {url}\nФайлы остаются на этом компьютере. Закрыть: Ctrl+C")
        if browser:
            threading.Timer(0.3, webbrowser.open, [url]).start()
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            log("\nРедактор закрыт. Проект сохранён в браузере.")
