# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Распознавание речи по словам: faster-whisper или WhisperX. Всё считается на вашем компьютере."""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from .media import HOME, UserError, ffmpeg, run

DEFAULT_MODEL = "large-v3-turbo"
VENV = os.path.join(HOME, "venv")
WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "speech_worker.py")
# Эти фразы Whisper дописывает на тишине и музыке, в речи автора их нет.
PHANTOM = re.compile(r"субтитры (сделал|создавал|подогнал|делал)|редактор субтитров|продолжение следует"
                     r"|dimatorzok|amara\.org|спасибо за просмотр", re.I)


def model_env():
    """Модели качаем обычным способом, без отправки статистики использования."""
    return {**os.environ, "HF_HUB_DISABLE_XET": os.environ.get("HF_HUB_DISABLE_XET", "1"),
            "HF_HUB_DISABLE_TELEMETRY": "1", "PYANNOTE_METRICS_ENABLED": "0"}


def venv_python():
    path = os.path.join(VENV, "Scripts", "python.exe") if os.name == "nt" else os.path.join(VENV, "bin", "python")
    return path if os.path.exists(path) else None


def engine_python():
    """Python, в котором есть faster-whisper: текущий или из ~/.pirozhochek/venv."""
    if importlib.util.find_spec("faster_whisper"):
        return sys.executable
    py = venv_python()
    if py and subprocess.run([py, "-c", "import faster_whisper"], capture_output=True).returncode == 0:
        return py
    return None


def setup(log=print):
    """Ставит faster-whisper в отдельную папку ~/.pirozhochek/venv, системный Python не трогает."""
    if engine_python():
        log("Распознавание речи уже установлено.")
        return
    log(f"Ставлю faster-whisper в {VENV} (около 300 МБ)…")
    uv = shutil.which("uv")
    if uv:
        run([uv, "venv", "--python", "3.12", "--allow-existing", VENV])
        run([uv, "pip", "install", "--python", venv_python(), "faster-whisper>=1.2,<2"])
    else:
        run([sys.executable, "-m", "venv", VENV])
        run([venv_python(), "-m", "pip", "install", "-q", "faster-whisper>=1.2,<2"])
    if not engine_python():
        raise UserError("faster-whisper поставился, но не запускается. Попробуйте Python 3.10–3.13.")
    log("Готово. Модель скачается при первом распознавании (около 1,6 ГБ).")


def clean(words):
    """Убирает фразы, которые Whisper придумывает на тишине. words размечены номером сегмента s."""
    segments = {}
    for w in words:
        segments.setdefault(w.get("s", 0), []).append(w)
    out = []
    for part in segments.values():
        if not PHANTOM.search(" ".join(w["t"] for w in part)):
            out += [{"t": w["t"], "a": round(w["a"], 3), "b": round(w["b"], 3)} for w in part]
    return out


def transcribe(path, lang="ru", model=None, engine="auto"):
    """Возвращает [{"t": слово, "a": начало, "b": конец}] в секундах исходника."""
    model = model or DEFAULT_MODEL
    if engine == "whisperx":
        return _whisperx(path, lang, model)
    py = engine_python()
    if not py:
        raise UserError("распознавание речи не установлено. Выполните один раз: pirozhochek setup")
    with tempfile.TemporaryDirectory() as d:
        raw, out = os.path.join(d, "a.f32"), os.path.join(d, "w.json")
        ffmpeg("-y", "-i", path, "-map", "0:a:0", "-af", "aresample=16000:async=1:first_pts=0", "-ac", "1", "-f", "f32le", raw)
        r = subprocess.run([py, WORKER, raw, out, model, lang], capture_output=True, stdin=subprocess.DEVNULL,
                           env=model_env())
        if r.returncode:
            tail = r.stderr.decode("utf-8", "replace").strip().splitlines()[-3:]
            raise UserError("распознавание не удалось: " + " ".join(tail))
        with open(out, encoding="utf-8") as f:
            return clean(json.load(f))


def _whisperx(path, lang, model):
    exe = shutil.which("whisperx")
    if not exe:
        raise UserError("WhisperX не установлен. Выполните: pirozhochek tools install whisperx")
    with tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, "a.wav")
        ffmpeg("-y", "-i", path, "-map", "0:a:0", "-af", "aresample=16000:async=1:first_pts=0", "-ac", "1", wav)
        args = [exe, wav, "--model", model, "--output_format", "json", "--output_dir", d,
                "--compute_type", "int8", "--device", "cuda" if shutil.which("nvidia-smi") else "cpu"]
        run(args + (["--language", lang] if lang != "auto" else []), env=model_env())
        with open(os.path.join(d, "a.json"), encoding="utf-8") as f:
            segments = json.load(f)["segments"]
    words = []
    for n, s in enumerate(segments):
        prev = s["start"]
        for w in s.get("words", []):  # у чисел WhisperX не ставит время, берём от соседнего слова
            a = w.get("start", prev)
            b = w.get("end", a + 0.3)
            words.append({"t": w["word"], "a": a, "b": b, "s": n})
            prev = b
    return clean(words)
