# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""MCP-сервер (stdio, JSON-RPC) без зависимостей. Долгие задачи идут в фоне, чтобы клиент не обрывал их по времени."""
import base64
import json
import os
import sys
import threading
import traceback
import uuid

from . import __version__, check, media, plan, render, tools

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
WAIT = 25  # столько секунд ждём результат, прежде чем отдать номер задачи

INSTRUCTIONS = """Pirozhochek монтирует вертикальные ролики из файлов на компьютере пользователя.
Порядок: probe → frames (посмотри картинку) → transcribe (прочитай речь) → plan_reel → render_reel → check_video → frames готового ролика.
Речь сначала прочитай целиком: реши, какие дубли и оговорки вырезать (cut), исправь ошибки распознавания (replace), предложи заголовок из слов автора.
Длинное видео на несколько роликов: transcribe → выбери сильные моменты → plan_shorts → render_reel со списком plans.
Рассказ из фото и видео с озвучкой: plan_reel с voiceover, титры возьмутся из озвучки.
Долгие задачи возвращают job_id: вызывай job_status, пока status не станет done.
Исходники не изменяются. Не выдумывай речь, цифры и отзывы, которых нет в записи."""

S, N, B = {"type": "string"}, {"type": "number"}, {"type": "boolean"}


def schema(required=(), **props):
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


def d(kind, text, **extra):
    return {**kind, "description": text, **extra}


SPEECH = {"lang": d(S, "Язык речи: ru, kk, en… или auto. По умолчанию ru"),
          "engine": d(S, "auto (faster-whisper) или whisperx, если он установлен", enum=["auto", "whisperx"])}
STYLE = {"cta": d(S, "Призыв в конце, например «Подпишись @ник»"),
         "format": d(S, "9:16 (по умолчанию), 4:5, 1:1 или 16:9", enum=list(plan.FORMATS)),
         "fit": d(S, "auto (сама находит говорящего и убирает чёрные поля), crop (обрезать края) или blur (весь кадр, размытый фон)", enum=["auto", "crop", "blur"]),
         "focus": {"type": "array", "items": N, "minItems": 2, "maxItems": 2, "description": "Где лицо в кадре, доли [x, y] от 0 до 1. Для crop"},
         "zoom": d(N, "Укрупнение кадра, от 1"), "speed": d(N, "Скорость видео от 0.25 до 4"),
         "pause": d(N, "Паузы длиннее стольких секунд вырезать. По умолчанию 0.45"),
         "cut_pauses": d(B, "Вырезать паузы. По умолчанию да"), "captions": d(B, "Титры по словам. По умолчанию да"),
         "replace": {"type": "object", "additionalProperties": S, "description": "Исправления распознавания: {\"дисмл\": \"DSML\"}"},
         "music": d(S, "Файл музыки, под речью она станет тише"), "logo": d(S, "Картинка логотипа, лучше png с прозрачным фоном"),
         "logo_position": d(S, "Угол логотипа. По умолчанию top-right", enum=list(render.CORNERS)),
         "white_balance": d(B, "Убрать цветной оттенок с белых поверхностей, кожа почти не меняется. Когда белое в кадре сиреневое, синее или жёлтое"),
         "lut": d(S, "Фильтр: reels-clean, teal-orange, warm-film или путь к .cube")}
OUT_DIR = d(S, "Папка для результатов. По умолчанию montage рядом с исходником")

TOOLS = {
    "doctor": ("Проверить, что установлено: ffmpeg, распознавание речи, внешние инструменты", schema(), True),
    "probe": ("Размер, длительность, частота кадров, звук и HDR одного файла", schema(["file"], file=d(S, "Путь к видео")), True),
    "frames": ("Показать лист стоп-кадров видео, чтобы оценить композицию, лицо, титры и склейки",
               schema(["file"], file=d(S, "Путь к видео"), count=d(N, "Сколько кадров, до 40. По умолчанию 12"),
                      start=d(N, "С какой секунды"), end=d(N, "До какой секунды")), True),
    "transcribe": ("Распознать речь с временем каждого слова. Возвращает текст с секундами",
                   schema(["file"], file=d(S, "Путь к видео или звуку"), out_dir=OUT_DIR, **SPEECH), False),
    "plan_reel": ("Составить план монтажа: паузы вырезаны, титры готовы. Файл плана JSON можно править перед render_reel",
                  schema(["files"], files={"type": "array", "items": S, "minItems": 1, "description": "Видео и фото по порядку или одна папка"},
                         out_dir=OUT_DIR, title=d(S, "Заголовок в первые 3 секунды"),
                         cut=d(S, "Что вырезать, секунды исходника: «0-3.5, 41-44». Только для одного файла"),
                         keep=d(S, "Оставить только эти отрезки. Только для одного файла"),
                         transition=d(S, "Переход между клипами. По умолчанию none, встык", enum=list(render.TRANSITIONS)),
                         transition_seconds=d(N, "Длина перехода. По умолчанию 0.4"),
                         voiceover=d(S, "Файл озвучки: титры берутся из неё, звук видео становится тихим фоном"),
                         original_volume=d(N, "Громкость звука видео под озвучкой, от 0 до 1. По умолчанию 0.15"),
                         photos=d(B, "Брать из папки и фото, если в ней есть видео"),
                         photo_seconds=d(N, "Сколько держать каждое фото. По умолчанию 3 с или поровну на всю озвучку"), **STYLE, **SPEECH), False),
    "plan_shorts": ("Нарезать длинное видео с речью на несколько роликов. Моменты выбираешь ты по тексту transcribe, границы сами встают на начало и конец фразы",
                    schema(["file", "moments"], file=d(S, "Путь к длинному видео"),
                           moments={"type": "array", "minItems": 1, "maxItems": 20, "description": "Моменты от 5 до 180 секунд, без пересечений",
                                    "items": schema(["start", "end"], start=d(N, "Начало, секунды исходника"), end=d(N, "Конец"),
                                                    title=d(S, "Заголовок ролика из слов автора"))},
                           out_dir=OUT_DIR, **STYLE, **SPEECH), False),
    "render_reel": ("Собрать ролик по плану: титры, цвет, музыка, громкость −14 LUFS. Для нескольких роликов передай plans",
                    schema([], plan=d(S, "Путь к файлу плана"), plans={"type": "array", "items": S, "minItems": 1, "description": "Несколько планов подряд"},
                           draft=d(B, "Быстрый черновик")), False),
    "check_video": ("Проверить готовый ролик: формат, громкость, чёрные кадры, цвет кожи относительно исходника",
                    schema(["file"], file=d(S, "Готовый ролик"), source=d(S, "Исходник для сравнения цвета кожи")), True),
    "export_edl": ("Сохранить склейки плана в EDL, чтобы продолжить в DaVinci Resolve или Premiere",
                   schema(["plan"], plan=d(S, "Путь к файлу плана")), False),
    "external_tools": ("Список внешних инструментов (HyperFrames, Remotion, auto-editor, WhisperX, DaVinci…) с командами установки. Ничего не ставит",
                       schema(), True),
    "job_status": ("Узнать, готова ли долгая задача. Ждёт до 25 секунд", schema(["job_id"], job_id=d(S, "Номер задачи")), True),
}

jobs = {}


def in_background(work):
    """Запускает работу в потоке, быстрый результат отдаёт сразу."""
    job = {"log": [], "done": threading.Event(), "result": None, "error": None}
    key = uuid.uuid4().hex[:8]
    jobs[key] = job

    def body():
        try:
            job["result"] = work(job["log"].append)
        except media.UserError as e:
            job["error"] = str(e)
        except Exception as e:  # noqa: BLE001 — сервер не должен падать из-за одной задачи
            traceback.print_exc()
            job["error"] = f"{type(e).__name__}: {e}"
        job["done"].set()
    threading.Thread(target=body, daemon=True).start()
    return status(key)


def status(key):
    job = jobs.get(key)
    if not job:
        raise media.UserError(f"нет задачи {key}")
    if not job["done"].wait(WAIT):
        return {"status": "running", "job_id": key, "now": job["log"][-1] if job["log"] else ""}
    if job["error"]:
        raise media.UserError(job["error"])
    return {"status": "done", **job["result"]}


def call(name, a):
    if name == "doctor":
        from .cli import doctor
        return doctor()
    if name == "probe":
        return media.probe(full(a["file"]))
    if name == "check_video":
        return check.check(full(a["file"]), full(a["source"]) if a.get("source") else None)
    if name == "external_tools":
        return {"install": "pirozhochek tools install <имя>",
                "tools": {k: {x: t[x] for x in ("title", "does", "license", "needs", "repo")} for k, t in tools.TOOLS.items()}}
    if name == "job_status":
        return status(a["job_id"])
    if name == "transcribe":
        def work(log):
            path = full(a["file"])
            words, store = plan.words_for(path, plan.workdir([path], a.get("out_dir")), a.get("lang", "ru"), None,
                                          a.get("engine", "auto"), log)
            return {"text": plan.text_of(words), "words_file": store}
        return in_background(work)
    if name == "plan_reel":
        def work(log):
            opts = {k: v for k, v in a.items() if k != "files"}
            if opts.get("music"):
                opts["music"] = full(opts["music"])
            path, p = plan.make(a["files"], log=log, **opts)
            return {"plan": path, **plan.summary(p), "text": "\n".join(plan.text_of(x["words"]) for x in ([p["voiceover"]] if p["voiceover"] else p["clips"]) if x["words"])}
        return in_background(work)
    if name == "plan_shorts":
        def work(log):
            opts = {k: v for k, v in a.items() if k not in ("file", "moments")}
            if opts.get("music"):
                opts["music"] = full(opts["music"])
            return {"shorts": [{"plan": path, **m, **plan.summary(p)}
                               for path, p, m in plan.shorts(a["file"], a["moments"], log=log, **opts)]}
        return in_background(work)
    if name == "render_reel":
        paths = a.get("plans") or ([a["plan"]] if "plan" in a else [])
        if not paths or ("plan" in a and "plans" in a):
            raise media.UserError("укажите plan или plans")

        def work(log):
            done = []
            for n, path in enumerate(paths, 1):
                p = plan.check(media.read_json(full(path)))
                out = render.render(p, a.get("draft", False), lambda text, n=n: log(f"Ролик {n} из {len(paths)}. {text}"))
                done.append({"file": out, "check": check.check(out, *plan.face_source(p))})
            return done[0] if "plan" in a else {"files": done}
        return in_background(work)
    if name == "export_edl":
        path = full(a["plan"])
        return {"edl": render.edl(plan.check(media.read_json(path)), render.edl_name(path))}
    raise media.UserError(f"нет инструмента {name}")


def full(path):
    return os.path.abspath(os.path.expanduser(path))


def content(name, a):
    if name == "frames":
        path = full(a["file"])
        out = media.free_name(os.path.join(plan.workdir([path]) if os.path.basename(os.path.dirname(path)) != "montage"
                                           else os.path.dirname(path), os.path.basename(path) + ".frames.jpg"))
        out, times = check.frames(path, a.get("count", 12), out, a.get("start", 0.0), a.get("end"))
        with open(out, "rb") as f:
            image = base64.b64encode(f.read()).decode()
        return [{"type": "image", "data": image, "mimeType": "image/jpeg"},
                {"type": "text", "text": json.dumps({"seconds": times, "file": out}, ensure_ascii=False)}]
    return [{"type": "text", "text": json.dumps(call(name, a), ensure_ascii=False, indent=1)}]


def validate(name, a):
    s = TOOLS[name][1]
    if not isinstance(a, dict):
        raise media.UserError("arguments должны быть объектом")
    kinds = {"string": str, "number": (int, float), "boolean": bool, "array": list, "object": dict}
    for k in s["required"]:
        if k not in a:
            raise media.UserError(f"не заполнено: {k}")
    for k, v in a.items():
        p = s["properties"].get(k)
        if not p:
            raise media.UserError(f"лишний параметр {k}")
        if not isinstance(v, kinds[p["type"]]) or (p["type"] == "number" and isinstance(v, bool)):
            raise media.UserError(f"{k}: нужен тип {p['type']}")
        if "enum" in p and v not in p["enum"]:
            raise media.UserError(f"{k}: можно {', '.join(p['enum'])}")


def handle(msg):
    """Ответ на один запрос или None для уведомлений."""
    method, mid = msg.get("method"), msg.get("id")
    if mid is None or not method:
        return None
    p = msg.get("params") or {}

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}
    if method == "initialize":
        asked = p.get("protocolVersion")
        return ok({"protocolVersion": asked if asked in VERSIONS else VERSIONS[0], "capabilities": {"tools": {}},
                   "serverInfo": {"name": "pirozhochek", "title": "Pirozhochek", "version": __version__},
                   "instructions": INSTRUCTIONS})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [{"name": n, "description": t, "inputSchema": s, "annotations": {
            "readOnlyHint": ro, "destructiveHint": False, "openWorldHint": False}} for n, (t, s, ro) in TOOLS.items()]})
    if method == "tools/call":
        name, a = p.get("name"), p.get("arguments") or {}
        if name not in TOOLS:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"нет инструмента {name}"}}
        try:
            validate(name, a)
            return ok({"content": content(name, a), "isError": False})
        except media.UserError as e:
            return ok({"content": [{"type": "text", "text": str(e)}], "isError": True})
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            return ok({"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True})
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"неизвестный метод {method}"}}


def serve():
    """Читает запросы построчно. stdout занят протоколом, поэтому всё остальное идёт в stderr."""
    out, sys.stdout = sys.stdout.buffer, sys.stderr
    lock = threading.Lock()

    def reply(msg):
        res = handle(msg)
        if res:
            with lock:
                out.write(json.dumps(res, ensure_ascii=False).encode() + b"\n")
                out.flush()
    threads = []
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
            if not isinstance(msg, dict):
                raise ValueError
        except ValueError:
            with lock:
                out.write(b'{"jsonrpc":"2.0","id":null,"error":{"code":-32700,"message":"bad JSON"}}\n')
                out.flush()
            continue
        if msg.get("method") == "tools/call":  # не держим ping и другие запросы, пока считается видео
            t = threading.Thread(target=reply, args=(msg,))
            t.start()
            threads = [x for x in threads if x.is_alive()] + [t]
        else:
            reply(msg)
    for t in threads:
        t.join()
