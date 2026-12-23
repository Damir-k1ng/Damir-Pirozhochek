# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""План монтажа: какие куски исходников оставить, титры и оформление. Обычный JSON, его можно править."""
import math
import os
from array import array
from operator import mul

from . import speech
from .media import UserError, assets_dir, ffmpeg, find_videos, free_name, probe, read_json, write_json

WIN = 0.02
FPS_OK = (24, 25, 30, 50, 60)
DEFAULTS = {
    "size": [1080, 1920], "fps": 30, "punch": 1.06, "lut": None, "music": None, "music_volume": 0.25,
    "loudness": -14, "credit": True, "title": None, "title_seconds": 3.0, "cta": None, "cta_seconds": 2.5,
    "captions": {"on": True, "font": "Montserrat ExtraBold", "size": 100, "color": "#FFFFFF", "accent": "#FFD60A",
                 "y": 0.70, "words": 3, "upper": True},
}


def loud_parts(path):
    """Куски с голосом по громкости. Порог подстраивается под запись."""
    raw, _ = ffmpeg("-i", path, "-map", "0:a:0", "-af", "aresample=8000:async=1:first_pts=0,highpass=f=100", "-ac", "1", "-f", "s16le", "-")
    s = array("h")
    s.frombytes(raw[:len(raw) // 2 * 2])
    n = int(8000 * WIN)
    db = []
    for i in range(0, len(s) - n + 1, n):
        part = s[i:i + n]
        db.append(10 * math.log10(sum(map(mul, part, part)) / n / 32768 ** 2 + 1e-9))
    if not db:
        return []
    order = sorted(db)
    floor, voice = order[len(order) // 10], order[len(order) * 9 // 10]
    if voice < -60:
        return []
    if voice - floor < 12:  # ровный шум или музыка: пауз не видно, ничего не режем
        return [[0.0, len(db) * WIN]]
    limit = max(floor + 6, voice - 26)
    parts = []
    for i, x in enumerate(db):
        if x > limit:
            if parts and i * WIN - parts[-1][1] < 0.1:
                parts[-1][1] = (i + 1) * WIN
            else:
                parts.append([i * WIN, (i + 1) * WIN])
    return [p for p in parts if p[1] - p[0] >= 0.08]


def join(parts, gap=0.0):
    out = []
    for a, b in sorted(parts):
        if out and a - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def subtract(parts, cuts):
    for x, y in cuts:
        parts = [q for a, b in parts for q in ([a, min(b, x)], [max(a, y), b]) if q[1] - q[0] > 0.05]
    return parts


def keep_parts(duration, voice, pause=0.45, before=0.12, after=0.18):
    """Оставляет речь с небольшим запасом и вырезает паузы длиннее pause секунд."""
    if not voice:
        return [[0.0, round(duration, 3)]]
    parts = join(voice, max(pause, before + after))
    return [[round(max(0, a - before), 3), round(min(duration, b + after), 3)] for a, b in parts]


def parse_ranges(text):
    """«0-3.5, 12-14» → [[0, 3.5], [12, 14]]. Понимает и 1:05."""
    def sec(x):
        total = 0.0
        for part in x.strip().split(":"):
            total = total * 60 + float(part)
        return total
    out = []
    for piece in filter(None, (p.strip() for p in (text or "").split(","))):
        try:
            a, b = (sec(x) for x in piece.split("-"))
        except ValueError:
            raise UserError(f"не понял отрезок «{piece}», нужен вид 0-3.5 или 1:05-1:10")
        if b <= a:
            raise UserError(f"в отрезке «{piece}» конец раньше начала")
        out.append([a, b])
    return out


def replace_words(words, pairs):
    """Правит ошибки распознавания: {"дисмл": "DSML"}. Знаки препинания сохраняются."""
    table = {k.lower(): v for k, v in (pairs or {}).items()}
    marks = ".,!?…:;«»\"()"
    for w in words:
        core = w["t"].strip(marks)
        if core.lower() in table:
            w["t"] = w["t"].replace(core, table[core.lower()], 1)
    return words


def workdir(files, out_dir=None):
    d = os.path.abspath(os.path.expanduser(out_dir)) if out_dir else os.path.join(os.path.dirname(files[0]), "montage")
    os.makedirs(d, exist_ok=True)
    return d


def words_for(path, d, lang, model, engine, log):
    """Распознаёт речь один раз и хранит результат рядом. Файл можно поправить руками."""
    st = os.stat(path)
    key = f"{os.path.basename(path)}|{st.st_size}|{int(st.st_mtime)}|{lang}|{model or speech.DEFAULT_MODEL}|{engine}"
    store = os.path.join(d, os.path.basename(path) + ".words.json")
    if os.path.exists(store):
        saved = read_json(store)
        if saved.get("key") == key:
            return saved["words"], store
    log(f"Распознаю речь: {os.path.basename(path)}…")
    words = speech.transcribe(path, lang, model, engine)
    write_json(store, {"key": key, "words": words})
    return words, store


def make(paths, out_dir=None, cut="", keep="", pause=0.45, cut_pauses=True, captions=True, lang="ru", model=None,
         engine="auto", replace=None, fit="auto", focus=None, zoom=1.0, log=print,
         captions_style=None, **style):
    """Создаёт план и сохраняет его в montage/. Возвращает (путь, план)."""
    files = find_videos(paths)
    if (cut or keep) and len(files) > 1:
        raise UserError("cut и keep работают с одним файлом. Для нескольких поправьте keep в плане")
    unknown = set(style) - set(DEFAULTS)
    if unknown:
        raise UserError("неизвестные настройки: " + ", ".join(sorted(unknown)))
    d = workdir(files, out_dir)
    plan = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
    for k, v in style.items():
        if v is not None:
            plan[k] = v
    plan["captions"].update(captions_style or {})
    plan["captions"]["on"] = bool(captions)
    clips = []
    for path in files:
        info = probe(path)
        if not info["video"]:
            raise UserError(f"в файле {path} нет видео")
        words = []
        if info["audio"] and captions:
            words, _ = words_for(path, d, lang, model, engine, log)
            replace_words(words, replace)
        parts = [[0.0, info["duration"]]]
        if info["audio"] and cut_pauses:
            log(f"Ищу паузы: {os.path.basename(path)}…")
            voice = loud_parts(path) + [[w["a"], w["b"]] for w in words]
            parts = keep_parts(info["duration"], voice, pause)
        if keep:
            wanted = parse_ranges(keep)
            parts = [[max(a, x), min(b, y)] for x, y in wanted for a, b in parts if min(b, y) - max(a, x) > 0.05]
        parts = subtract(parts, parse_ranges(cut))
        if not parts:
            raise UserError(f"в {os.path.basename(path)} после вырезания ничего не осталось")
        clips.append({"file": path, "duration": round(info["duration"], 3),
                      "keep": [[round(a, 3), round(b, 3)] for a, b in parts],
                      "fit": fit, "focus": focus or [0.5, 0.5], "zoom": zoom, "words": words})
    plan["clips"] = clips
    name = os.path.splitext(os.path.basename(files[0]))[0]
    plan["output"] = free_name(os.path.join(d, f"{name}_reels.mp4"))
    path = free_name(os.path.join(d, f"{name}.plan.json"))
    check(plan)
    write_json(path, plan)
    return path, plan


def check(plan):
    """Проверяет план до рендера и дополняет значениями по умолчанию."""
    for k, v in DEFAULTS.items():
        plan[k] = {**v, **plan.get(k, {})} if isinstance(v, dict) else plan.get(k, v)
    bad = []
    if plan["fps"] not in FPS_OK:
        bad.append(f"fps может быть {', '.join(map(str, FPS_OK))}")
    if any(int(x) % 2 or x < 64 for x in plan["size"]):
        bad.append("size: стороны кадра должны быть чётными")
    if not plan.get("clips"):
        bad.append("в плане нет clips")
    if not plan.get("output"):
        bad.append("не указан output")
    if not 1 <= plan["punch"] <= 1.5:
        bad.append("punch: от 1 до 1.5")
    for n, c in enumerate(plan.get("clips", []), 1):
        if not os.path.isfile(c.get("file", "")):
            bad.append(f"клип {n}: нет файла {c.get('file')}")
        elif os.path.abspath(c["file"]) == os.path.abspath(plan.get("output") or ""):
            bad.append(f"клип {n}: output совпадает с исходником")
        if not c.get("keep"):
            bad.append(f"клип {n}: пустой keep")
        for a, b in c.get("keep", []):
            if a < 0 or b <= a:
                bad.append(f"клип {n}: неверный отрезок {a}–{b}")
        if c.get("fit", "auto") not in ("auto", "crop", "blur"):
            bad.append(f"клип {n}: fit может быть auto, crop или blur")
    if plan["music"] and not os.path.isfile(plan["music"]):
        bad.append(f"нет файла музыки {plan['music']}")
    if plan["lut"]:
        plan["lut"] = find_lut(plan["lut"])
    if bad:
        raise UserError("план с ошибками:\n- " + "\n- ".join(bad))
    return plan


def find_lut(name):
    bundled = os.path.join(assets_dir(), "luts", name if name.endswith(".cube") else name + ".cube")
    if os.path.isfile(name):
        return os.path.abspath(name)
    if os.path.isfile(bundled):
        return bundled
    have = ", ".join(sorted(os.path.splitext(x)[0] for x in os.listdir(os.path.dirname(bundled)) if x.endswith(".cube")))
    raise UserError(f"нет фильтра {name}. Встроенные: {have}")


def summary(plan):
    src = sum(c.get("duration", 0) for c in plan["clips"])
    out = sum(b - a for c in plan["clips"] for a, b in c["keep"])
    return {"source_seconds": round(src, 1), "result_seconds": round(out, 1),
            "pieces": sum(len(c["keep"]) for c in plan["clips"]), "words": sum(len(c.get("words", [])) for c in plan["clips"]),
            "output": plan["output"]}


def text_of(words):
    """Текст с отметками времени: по нему удобно решать, что вырезать."""
    lines, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        last = i == len(words) - 1
        if last or w["t"][-1:] in ".!?…" or words[i + 1]["a"] - w["b"] > 0.8 or len(cur) >= 14:
            lines.append(f"[{cur[0]['a']:.2f}-{cur[-1]['b']:.2f}] " + " ".join(x["t"] for x in cur))
            cur = []
    return "\n".join(lines)
