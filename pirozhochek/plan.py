# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""План монтажа: какие куски исходников оставить, титры и оформление. Обычный JSON, его можно править."""
import functools
import math
import os
from array import array
from operator import mul

from . import frame, speech
from .media import UserError, assets_dir, ffmpeg, find_videos, free_name, is_photo, probe, read_json, write_json
from .render import CORNERS, TRANSITIONS, cropped, to_frames

WIN = 0.02
FPS_OK = (24, 25, 30, 50, 60)
FORMATS = {"9:16": [1080, 1920], "4:5": [1080, 1350], "1:1": [1080, 1080], "16:9": [1920, 1080]}
MOTIONS = ("in", "left", "out", "right")
SHORT_MIN, SHORT_MAX = 5, 180
DEFAULTS = {
    "transition": "none", "transition_seconds": 0.4, "logo": None, "voiceover": None, "original_volume": 0.15,
    "size": [1080, 1920], "fps": 30, "punch": 1.06, "white": None, "lut": None, "music": None, "music_volume": 0.25,
    "loudness": -14, "credit": True, "title": None, "title_seconds": 3.0, "cta": None, "cta_seconds": 2.5,
    "captions": {"on": True, "font": "Montserrat ExtraBold", "size": 86, "color": "#FFFFFF", "accent": "#FFD60A",
                 "y": 0.76, "words": 3, "upper": True},
}


@functools.lru_cache(maxsize=4)  # Shorts из одного часового видео не измеряют звук заново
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
         captions_style=None, format="9:16", speed=1.0, photos=False, photo_seconds=None, voiceover=None,
         logo=None, logo_position="top-right", name=None, white_balance=False, **style):
    """Создаёт план и сохраняет его в montage/. Возвращает (путь, план)."""
    files = find_videos(paths, photos)
    if format not in FORMATS:
        raise UserError(f"формат может быть {', '.join(FORMATS)}")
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
    if format == "16:9":  # в горизонтальном кадре титры ставим ниже
        plan["captions"]["y"] = 0.84
    plan["captions"].update(captions_style or {})
    plan["captions"]["on"] = bool(captions)
    plan["size"] = list(FORMATS[format])
    if logo:
        plan["logo"] = {"file": os.path.abspath(os.path.expanduser(logo)), "position": logo_position}
    if voiceover:  # титры берём из озвучки, а речь в самих клипах становится тихим фоном
        voiceover = os.path.abspath(os.path.expanduser(voiceover))
        if not probe(voiceover)["audio"]:
            raise UserError(f"в файле озвучки {voiceover} нет звука")
        spoken = replace_words(words_for(voiceover, d, lang, model, engine, log)[0], replace) if captions else []
        plan["voiceover"] = {"file": voiceover, "words": spoken}
    clips = []
    for path in files:
        if is_photo(path):
            clips.append({"file": path, "photo": True, "motion": MOTIONS[sum("photo" in c for c in clips) % len(MOTIONS)],
                          "fit": fit, "focus": focus or [0.5, 0.5], "zoom": zoom, "words": []})
            continue
        info = probe(path)
        if not info["video"]:
            raise UserError(f"в файле {path} нет видео")
        words = []
        if info["audio"] and captions and not voiceover:
            words, _ = words_for(path, d, lang, model, engine, log)
            replace_words(words, replace)
        parts = [[0.0, info["duration"]]]
        if info["audio"] and cut_pauses and not voiceover:
            log(f"Ищу паузы: {os.path.basename(path)}…")
            voice = [list(x) for x in loud_parts(path)] + [[w["a"], w["b"]] for w in words]
            parts = keep_parts(info["duration"], voice, pause)
        if keep:
            wanted = parse_ranges(keep)
            parts = [[max(a, x), min(b, y)] for x, y in wanted for a, b in parts if min(b, y) - max(a, x) > 0.05]
        parts = subtract(parts, parse_ranges(cut))
        if not parts:
            raise UserError(f"в {os.path.basename(path)} после вырезания ничего не осталось")
        clips.append({"file": path, "duration": round(info["duration"], 3),
                      "keep": [[round(a, 3), round(b, 3)] for a, b in parts],
                      "fit": fit, "focus": focus or [0.5, 0.5], "zoom": zoom, "speed": speed, "words": words})
    if fit == "auto" and not focus and zoom == 1:
        log("Выбираю кадр…")
        clips = [x for c in clips for x in framed(c, plan)]
    plan["clips"] = clips
    if white_balance:
        plan["white"] = frame.white([[c["file"], *(c.get("keep") or [[0, 0]])[0], cropped(c.get("crop"))] for c in clips])
        if not plan["white"]:
            log("Баланс белого не изменён: в кадре мало светлых поверхностей")
    time_photos(plan, photo_seconds)
    name = name or os.path.splitext(os.path.basename(files[0]))[0]
    plan["output"] = free_name(os.path.join(d, f"{name}_reels.mp4"))
    path = free_name(os.path.join(d, f"{name}.plan.json"))
    check(plan)
    write_json(path, plan)
    return path, plan


def framed(clip, plan):
    """Кроп на говорящего для каждого плана исходника. Планы становятся отдельными клипами одного файла."""
    if clip.get("photo"):
        return [clip]
    fps, keep = plan["fps"], clip["keep"]
    first, last = int(keep[0][0] * fps), math.ceil(keep[-1][1] * fps)
    out = []
    # переход встал бы на каждую склейку исходника, поэтому с переходами клип остаётся одним
    for a, b, crop in frame.analyse(clip["file"], probe(clip["file"]), first, last, fps, plan["size"], plan["transition"] == "none"):
        a, b = a / fps, b / fps
        parts = [[round(max(a, x), 3), round(min(b, y), 3)] for x, y in keep if min(b, y) - max(a, x) >= 0.07]
        if parts:
            words = [w for w in clip["words"] if a <= (w["a"] + w["b"]) / 2 < b]
            out.append({**clip, "keep": parts, "words": words, **({"crop": crop} if crop else {})})
    return out or [clip]


def time_photos(plan, seconds=None):
    """Сколько держать каждое фото. С озвучкой делим её длину поровну, без неё показываем по 3 секунды."""
    photos = [c for c in plan["clips"] if c.get("photo")]
    if not photos:
        return
    if not seconds and plan["voiceover"]:
        lap = plan["transition_seconds"] * (len(plan["clips"]) - 1) if plan["transition"] != "none" else 0
        films = sum((b - a) / c["speed"] for c in plan["clips"] if not c.get("photo") for a, b in c["keep"])
        seconds = (probe(plan["voiceover"]["file"])["duration"] + 0.4 + lap - films) / len(photos)
    seconds = round(max(1.0, seconds or 3.0), 3)
    for c in photos:
        c.update(seconds=seconds, duration=seconds, keep=[[0.0, seconds]])


def phrases(words):
    """Начала и концы фраз: по ним режем, чтобы не обрубить мысль на полуслове."""
    starts, ends = [], []
    for i, w in enumerate(words):
        if i == 0 or words[i - 1]["t"][-1:] in ".!?…" or w["a"] - words[i - 1]["b"] > 0.6:
            starts.append(w["a"])
        if i == len(words) - 1 or w["t"][-1:] in ".!?…" or words[i + 1]["a"] - w["b"] > 0.6:
            ends.append(w["b"])
    return starts, ends


def snap(moments, words, duration):
    """Двигает границы моментов к ближайшим фразам (не дальше 3 с) и проверяет их."""
    starts, ends = phrases(words)
    out = []
    for n, m in enumerate(moments, 1):
        try:
            a, b = float(m["start"]), float(m["end"])
        except (KeyError, TypeError, ValueError):
            raise UserError(f"момент {n}: нужны start и end в секундах")
        a = min((x for x in starts if abs(x - a) <= 3), key=lambda x: abs(x - a), default=a)
        b = min((x for x in ends if abs(x - b) <= 3 and x > a), key=lambda x: abs(x - b), default=b)
        a, b = max(0.0, a - 0.15), min(duration, b + 0.25)
        if not SHORT_MIN <= b - a <= SHORT_MAX:
            raise UserError(f"момент {n} ({a:.1f}–{b:.1f} с): ролик должен быть от {SHORT_MIN} до {SHORT_MAX} с")
        out.append({"start": round(a, 2), "end": round(b, 2), "title": str(m.get("title") or "").strip() or None})
    for x, y in zip(sorted(out, key=lambda m: m["start"]), sorted(out, key=lambda m: m["start"])[1:]):
        if y["start"] < x["end"] - 0.5:
            raise UserError(f"моменты {x['start']}–{x['end']} и {y['start']}–{y['end']} пересекаются")
    return out


def shorts(path, moments, out_dir=None, lang="ru", model=None, engine="auto", log=print, **style):
    """Нарезает длинное видео: отдельный план на каждый момент. Возвращает [(путь, план, момент)]."""
    path = find_videos([path])[0]
    info = probe(path)
    if not info["audio"]:
        raise UserError("в видео нет звука, моменты выбирают по речи")
    if not moments:
        raise UserError("не указан ни один момент")
    words, _ = words_for(path, workdir([path], out_dir), lang, model, engine, log)
    base = os.path.splitext(os.path.basename(path))[0]
    style.pop("title", None)
    return [(*make([path], out_dir, keep=f"{m['start']}-{m['end']}", lang=lang, model=model, engine=engine, log=quiet,
                   title=m["title"], name=f"{base}_short-{n:02d}", **style), m)
            for n, m in enumerate(snap(moments, words, info["duration"]), 1)]


def quiet(*_):
    pass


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
        if c.get("photo"):  # длину фото задаёт seconds
            c["keep"] = [[0.0, c.get("seconds", 0)]]
        if not c.get("keep"):
            bad.append(f"клип {n}: пустой keep")
        for a, b in c.get("keep", []):
            if a < 0 or b <= a:
                bad.append(f"клип {n}: неверный отрезок {a}–{b}")
        if c.get("fit", "auto") not in ("auto", "crop", "blur"):
            bad.append(f"клип {n}: fit может быть auto, crop или blur")
        if c.get("crop"):
            x, y, w, h = c["crop"] if len(c["crop"]) == 4 else (-1, 0, 0, 0)
            if min(x, y) < 0 or min(w, h) < 0.05 or max(x + w, y + h) > 1.001:
                bad.append(f"клип {n}: crop это [x, y, ширина, высота] в долях от 0 до 1")
        if not 0.25 <= c.get("speed", 1) <= 4:
            bad.append(f"клип {n}: speed от 0.25 до 4")
        if not 0 <= c.get("volume", 1) <= 3:
            bad.append(f"клип {n}: volume от 0 до 3")
        if c.get("photo") and (c.get("motion", "in") not in (*MOTIONS, "none") or not 0.5 <= c.get("seconds", 0) <= 60):
            bad.append(f"клип {n}: у фото motion {', '.join(MOTIONS)} или none, seconds от 0.5 до 60")
    if plan["transition"] not in TRANSITIONS:
        bad.append(f"transition может быть {', '.join(TRANSITIONS)}")
    if not 0.1 <= plan["transition_seconds"] <= 2:
        bad.append("transition_seconds: от 0.1 до 2")
    if plan["logo"]:
        plan["logo"] = logo = {"position": "top-right", "width": 0.16, "opacity": 0.9, **plan["logo"]}
        if not os.path.isfile(logo.get("file", "")) or not is_photo(logo["file"]):
            bad.append(f"логотип: нет картинки {logo.get('file')} (png, jpg, webp)")
        if logo["position"] not in CORNERS:
            bad.append(f"логотип: position может быть {', '.join(CORNERS)}")
        if not 0.03 <= logo["width"] <= 0.6 or not 0 < logo["opacity"] <= 1:
            bad.append("логотип: width от 0.03 до 0.6, opacity от 0 до 1")
    if plan["voiceover"] and not os.path.isfile(plan["voiceover"].get("file", "")):
        bad.append(f"нет файла озвучки {plan['voiceover'].get('file')}")
    if plan["music"] and not os.path.isfile(plan["music"]):
        bad.append(f"нет файла музыки {plan['music']}")
    if plan["white"] and not (len(plan["white"]) == 3 and all(0.2 < x <= 1 for x in plan["white"])):
        bad.append("white: цвет светлой поверхности [r, g, b] от 0.2 до 1 или null")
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
    src = sum({(c["file"], n if c.get("photo") else 0): c.get("duration", 0) for n, c in enumerate(plan["clips"])}.values())
    out = to_frames(plan) / plan["fps"]
    voice = plan["voiceover"]
    r = {"source_seconds": round(src, 1), "result_seconds": round(out, 1),
         "pieces": sum(len(c["keep"]) for c in plan["clips"]),
         "words": len(voice["words"]) if voice else sum(len(c.get("words", [])) for c in plan["clips"]), "output": plan["output"]}
    if voice and probe(voice["file"])["duration"] > out + 0.3:
        r["warning"] = f"озвучка длиннее видео на {probe(voice['file'])['duration'] - out:.1f} с и будет обрезана: добавьте кадры"
    return r


def face_source(plan):
    """Исходник и его отрезки с кропом, с которыми честно сравнивать цвет кожи: если ролик собран из одного видео."""
    clips = plan["clips"]
    if len({c["file"] for c in clips}) > 1 or clips[0].get("photo"):
        return ()
    return clips[0]["file"], [[a, b, c.get("crop")] for c in clips for a, b in c["keep"]]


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
