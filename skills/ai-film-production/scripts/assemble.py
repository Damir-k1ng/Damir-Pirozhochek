#!/usr/bin/env python3
# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Damir-Pirozhochek
# SPDX-License-Identifier: MIT
"""Сборка вертикального ролика по списку планов (shots.json) одной командой ffmpeg.

Умеет: нарезка дублей, скорость, punch-in (укрупнение), склейка, белая вспышка
на стыке, пословные титры, музыка с приглушением под голос (ducking), общий LUT,
нормализация громкости до -14 LUFS, стоп-кадры на стыках для листа непрерывности.
Для горизонтальных исходников: "crop" [w, h, x, y] вырезает вертикальный кадр
(x может быть выражением ffmpeg от t, чтобы вести камеру за спикером),
"anchor_y" держит лицо при punch-in, "cutaways" кладут перебивку поверх,
не прерывая звук основного плана. Дубли без звуковой дорожки получают тишину,
длинный титр переносится на вторую строку.

Запуск:
    python3 scripts/assemble.py shots.json            # собрать
    python3 scripts/assemble.py shots.json --dry-run  # только показать команду
    python3 scripts/assemble.py --demo [папка]        # пример без своих файлов

В свойства готового файла (поле comment) пишется, что он собран этим скиллом.
Отключить: "credit": false в shots.json.

Формат shots.json — см. scripts/shots.example.json.
"""
import json
import os
import shlex
import subprocess
import sys

__author__ = "Damir Kabdulla"
__license__ = "MIT"
REPO_URL = "https://github.com/Damir-k1ng/Damir-Pirozhochek"
CREDIT = f"Made with ai-film-production by {__author__} · {REPO_URL}"
HERE = os.path.dirname(os.path.abspath(__file__))
CHAR_W = 0.75  # примерная ширина заглавной буквы в долях кегля
MAX_LINES = 2


class ConfigError(Exception):
    """Ошибка в shots.json, которую может исправить пользователь."""


def esc(text):
    """Экранирование значения внутри одинарных кавычек фильтра ffmpeg."""
    return (text.replace("\\", "\\\\").replace("'", "\u2019")
            .replace(":", "\\:").replace(",", "\\,"))


def esc_path(path):
    """Путь к файлу для аргумента фильтра (пробелы, двоеточия, кавычки)."""
    return "'" + path.replace("\\", "/").replace(":", "\\:").replace("'", "'\\\\\\''") + "'"


def asset(name, base):
    """LUT или шрифт: сначала рядом с shots.json, потом в папке скилла."""
    local = os.path.join(base, name)
    bundled = os.path.normpath(os.path.join(HERE, "..", name))
    return bundled if not os.path.exists(local) and os.path.exists(bundled) else local


def probe(path):
    """Длительность файла и наличие видео и звука."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration",
                        "-of", "json", path], capture_output=True, text=True)
    if r.returncode:
        raise ConfigError(f"не удалось прочитать файл {path}: {r.stderr.strip()}")
    d = json.loads(r.stdout)
    kinds = {s.get("codec_type") for s in d.get("streams", [])}
    dur = d.get("format", {}).get("duration")
    return {"video": "video" in kinds, "audio": "audio" in kinds, "duration": float(dur) if dur else None}


def check(cfg, base):
    """Проверяет shots.json до запуска ffmpeg. Возвращает сведения о файлах."""
    if not cfg.get("shots"):
        raise ConfigError("в списке shots нет ни одного плана")
    problems, info = [], {}

    def look(name, where):
        path = name if os.path.isabs(name) else os.path.join(base, name)
        if path not in info:
            if not os.path.exists(path):
                problems.append(f"{where}: нет файла {path}")
                return None
            info[path] = probe(path)
        return info[path]

    clips = [(f"план {i}", s) for i, s in enumerate(cfg["shots"], 1)]
    clips += [(f"перебивка {i}", c) for i, c in enumerate(cfg.get("cutaways", []), 1)]
    for where, s in clips:
        missing = [k for k in ("file", "in", "out") if k not in s]
        if missing:
            problems.append(f"{where}: не заполнено {', '.join(missing)}")
            continue
        if s["in"] < 0 or s["out"] <= s["in"]:
            problems.append(f"{where}: конец ({s['out']} с) должен быть позже начала ({s['in']} с)")
        if s.get("speed", 1.0) <= 0:
            problems.append(f"{where}: speed должен быть больше нуля")
        if s.get("punch", 1.0) < 1:
            problems.append(f"{where}: punch должен быть не меньше 1")
        d = look(s["file"], where)
        if d and not d["video"]:
            problems.append(f"{where}: в файле {s['file']} нет видео")
        if d and d["duration"] and s["out"] > d["duration"] + 0.25:
            problems.append(f"{where}: конец {s['out']} с, а файл {s['file']} длится {d['duration']:.2f} с")
    if cfg.get("music"):
        d = look(cfg["music"], "музыка")
        if d and not d["audio"]:
            problems.append("музыка: в файле нет звука")
    for key, name in (("lut", "фильтр"), ("font", "шрифт")):
        if cfg.get(key) and not os.path.exists(asset(cfg[key], base)):
            problems.append(f"{name}: нет файла {asset(cfg[key], base)}")
    for i, c in enumerate(cfg.get("captions", []), 1):
        missing = [k for k in ("text", "start", "end") if k not in c]
        if missing:
            problems.append(f"титр {i}: не заполнено {', '.join(missing)}")
    if problems:
        raise ConfigError("\n  - ".join(["исправьте shots.json:"] + problems))
    return info


def tempo(speed):
    """Скорость звука: один atempo принимает не меньше 0.5."""
    steps = []
    while speed < 0.5:
        steps.append("atempo=0.5")
        speed /= 0.5
    return ",".join(steps + [f"atempo={speed:.6g}"])


def wrap(text, size, width):
    """Делит титр на строки и подбирает кегль, чтобы каждая влезла в 90 % кадра."""
    limit = max(1, int(width * 0.9 / (size * CHAR_W)))
    lines = []
    for part in text.split("\n"):
        cur = ""
        for word in part.split():
            if cur and len(cur) + 1 + len(word) > limit:
                lines.append(cur)
                cur = word
            else:
                cur = f"{cur} {word}".strip()
        lines.append(cur)
    if "\n" not in text and len(lines) > MAX_LINES:
        # не влезло в две строки: делим поровну и уменьшаем кегль
        words = text.split()
        cut = min(range(1, len(words)), key=lambda i: max(len(" ".join(words[:i])), len(" ".join(words[i:]))))
        lines = [" ".join(words[:cut]), " ".join(words[cut:])]
    longest = max(len(x) for x in lines) or 1
    return lines, min(size, int(width * 0.9 / (longest * CHAR_W)))


def build(cfg, base, info):
    W, H = cfg.get("size", [1080, 1920])
    fps = cfg.get("fps", 30)
    repo_font = os.path.normpath(os.path.join(HERE, "..", "assets", "fonts", "MontserratExtraBold.ttf"))
    shots = cfg["shots"]
    p = lambda f: f if os.path.isabs(f) else os.path.join(base, f)
    font = asset(cfg["font"], base) if cfg.get("font") else repo_font

    inputs, chains, vlabels, alabels = [], [], [], []
    cut_times, t = [], 0.0
    for i, s in enumerate(shots):
        a, b = s["in"], s["out"]
        # -ss до -i: файл перематывается к плану, а не читается с начала
        inputs += ["-ss", str(a), "-t", f"{b - a:.6f}", "-i", p(s["file"])]
        speed = s.get("speed", 1.0)
        punch = s.get("punch", 1.0)  # 1.2 = на 20 % крупнее
        v = f"[{i}:v]setpts=(PTS-STARTPTS)/{speed},"
        src_crop = s.get("crop") or cfg.get("crop")  # [w, h, x, y] в пикселях исходника
        if src_crop:
            v += "crop={}:{}:{}:{},".format(*src_crop)
        v += f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        if punch != 1.0:
            ay = s.get("anchor_y", 0.5)  # 0 = держать верх кадра (лицо), 0.5 = центр
            v += f"crop=iw/{punch}:ih/{punch}:(iw-ow)/2:(ih-oh)*{ay},scale={W}:{H},"
        v += f"fps={fps},setsar=1,format=yuv420p[v{i}]"
        chains.append(v)
        if s.get("mute") or not s.get("has_audio", info[p(s["file"])]["audio"]):
            chains.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{(b - a) / speed}[a{i}]")
        else:
            chains.append(f"[{i}:a]asetpts=PTS-STARTPTS,{tempo(speed)},"
                          f"aresample=48000,aformat=channel_layouts=stereo[a{i}]")
        vlabels.append(f"[v{i}]")
        alabels.append(f"[a{i}]")
        t += (b - a) / speed
        cut_times.append(round(t, 3))
    total = t
    n = len(shots)
    chains.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[vc][ac]")

    # перебивки (cutaways): картинка поверх, звук основного плана продолжается
    cur = "[vc]"
    for j, c in enumerate(cfg.get("cutaways", [])):
        idx = sum(1 for x in inputs if x == "-i")
        dur = c["out"] - c["in"]
        inputs += ["-ss", str(c["in"]), "-t", f"{dur:.6f}", "-i", p(c["file"])]
        cv = f"[{idx}:v]setpts=PTS-STARTPTS+{c['at']}/TB,"
        if c.get("crop"):
            cv += "crop={}:{}:{}:{},".format(*c["crop"])
        cv += f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},setsar=1,format=yuv420p[cw{j}]"
        chains.append(cv)
        chains.append(f"{cur}[cw{j}]overlay=enable='between(t,{c['at']},{c['at'] + dur})':eof_action=pass[co{j}]")
        cur = f"[co{j}]"

    # белые вспышки на стыках
    k = 0
    for ft in cfg.get("flashes", []):
        chains.append(f"color=white:s={W}x{H}:r={fps}:d=0.3,format=rgba,"
                      f"fade=in:st=0:d=0.08:alpha=1,fade=out:st=0.08:d=0.22:alpha=1,"
                      f"setpts=PTS+{max(ft - 0.08, 0)}/TB[fl{k}]")
        chains.append(f"{cur}[fl{k}]overlay=eof_action=pass[vf{k}]")
        cur, k = f"[vf{k}]", k + 1

    # общий LUT
    if cfg.get("lut"):
        chains.append(f"{cur}lut3d={esc_path(asset(cfg['lut'], base))}[vl]")
        cur = "[vl]"

    # пословные титры
    cap = cfg.get("caption_style", {})
    size = cap.get("size", 84)
    y = cap.get("y", 0.68)
    color = cap.get("color", "white")
    draws = []
    for c in cfg.get("captions", []):
        lines, fs = wrap(c["text"], c.get("size", size), W)
        for n_line, line in enumerate(lines):
            draws.append(
                f"drawtext=fontfile={esc_path(font)}:expansion=none:text='{esc(line)}':fontsize={fs}:"
                f"fontcolor={c.get('color', color)}:borderw=5:bordercolor=black@0.6:"
                f"x=(w-tw)/2:y=h*{c.get('y', y)}+{int(n_line * fs * 1.15)}:"
                f"enable='between(t,{c['start']},{c['end']})'")
    if draws:
        chains.append(f"{cur}{','.join(draws)}[vt]")
        cur = "[vt]"

    # музыка + ducking под голос, нормализация
    aud = "[ac]"
    if cfg.get("music"):
        mi = sum(1 for x in inputs if x == "-i")
        inputs += ["-stream_loop", "-1", "-i", p(cfg["music"])]
        mv = cfg.get("music_volume", 0.6)
        chains.append(f"[{mi}:a]atrim=0:{total},volume={mv},aresample=48000,"
                      f"aformat=channel_layouts=stereo[mus]")
        if cfg.get("duck", True):
            chains.append("[ac]asplit[ac1][ac2]")
            chains.append("[mus][ac2]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=300[mduck]")
            chains.append("[ac1][mduck]amix=inputs=2:normalize=0[am]")
        else:
            chains.append("[ac][mus]amix=inputs=2:normalize=0[am]")
        aud = "[am]"
    # на полной тишине loudnorm выдаёт NaN, и кодек падает: заменяем их нулями
    zero = "if(isnan(val({0}))+isinf(val({0})),0,val({0}))"
    chains.append(f"{aud}loudnorm=I=-14:TP=-1.5:LRA=11,"
                  f"aeval='{zero.format(0)}|{zero.format(1)}':c=same[aout]")

    out = p(cfg.get("output", "out.mp4"))
    credit = ["-metadata", f"comment={CREDIT}"] if cfg.get("credit", True) else []
    cmd = (["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + inputs +
           ["-filter_complex", ";".join(chains), "-map", cur, "-map", "[aout]",
            "-c:v", "libx264", "-preset", cfg.get("preset", "medium"), "-crf", str(cfg.get("crf", 18)),
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", *credit, "-t", f"{total:.3f}", out])
    return cmd, out, cut_times[:-1], total


def stills(out, cuts):
    """Стоп-кадры за 0,05 с до и после каждого стыка."""
    d = os.path.splitext(out)[0] + "_cuts"
    os.makedirs(d, exist_ok=True)
    for i, c in enumerate(cuts, 1):
        for tag, tt in (("a_before", c - 0.05), ("b_after", c + 0.05)):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{max(tt, 0):.3f}", "-i", out,
                            "-frames:v", "1", "-vf", "scale=360:-1",
                            os.path.join(d, f"cut{i:02d}_{tag}.jpg")], check=True)
    return d


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--demo" in sys.argv:
        from demo_media import make_demo
        path = make_demo(args[0] if args else "demo")
    elif args:
        path = args[0]
    else:
        print(__doc__)
        return 1
    try:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        base = os.path.dirname(os.path.abspath(path))
        cmd, out, cuts, total = build(cfg, base, check(cfg, base))
        if "--dry-run" in sys.argv:
            print(shlex.join(cmd))
            return 0
        subprocess.run(cmd, check=True)
        print(f"Готово: {out} ({total:.2f} с), стыки: {cuts}")
        print("Стоп-кадры стыков:", stills(out, cuts))
        print(f"Скилл ai-film-production, автор {__author__}: {REPO_URL}")
        return 0
    except json.JSONDecodeError as e:
        print(f"Ошибка: {path} не похож на правильный JSON, строка {e.lineno}: {e.msg}", file=sys.stderr)
    except FileNotFoundError as e:
        if e.filename in ("ffmpeg", "ffprobe"):
            print(f"Ошибка: не найден {e.filename}. Установите ffmpeg: https://ffmpeg.org/download.html", file=sys.stderr)
        else:
            print(f"Ошибка: нет файла {e.filename}", file=sys.stderr)
    except ConfigError as e:
        print(f"Ошибка: {e}", file=sys.stderr)
    except subprocess.CalledProcessError:
        print("Ошибка: ffmpeg не собрал ролик, причина выше. Команда целиком: --dry-run", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
