# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Проверка готового ролика: формат, громкость, чёрные и застывшие кадры, цвет кожи."""
import json
import math
import os
import re

from .media import UserError, ffmpeg, probe
from .plan import FORMATS
from .render import cropped


def frames(path, count=12, out=None, start=0.0, end=None, cols=4, width=270):
    """Лист стоп-кадров. Возвращает (файл, секунды кадров)."""
    info = probe(path)
    if not info["video"]:
        raise UserError("в файле нет видео")
    end = min(end or info["duration"], info["duration"])
    count = max(1, min(int(count), 40))
    if end <= start:
        raise UserError("конец отрезка раньше начала")
    step = (end - start) / count
    times = [round(start + step * (i + 0.5), 2) for i in range(count)]
    cols = min(cols, count)
    out = out or os.path.splitext(path)[0] + ".frames.jpg"
    ffmpeg("-y", "-ss", str(start), "-t", str(end - start), "-i", path, "-an", "-vf",
           f"fps=1/{step:.6f}:start_time=0:round=near,scale={width}:-2,tile={cols}x{math.ceil(count / cols)}:padding=6",
           "-frames:v", "1", "-q:v", "3", out)
    return out, times


def skin(path, spans=None, count=10):
    """Средний тон кожи (Cb, Cr) и яркость по пикселям телесного цвета. None, если кожи в кадре мало.

    spans: отрезки, которые вошли в ролик. Берём отдельные кадры, чтобы не читать часовой исходник целиком."""
    spans = [[*s, None][:3] for s in spans or [[0, probe(path)["duration"]]]]
    step, raw = sum(b - a for a, b, _ in spans) / count, b""
    for i in range(count):
        at = step * (i + 0.5)
        for a, b, crop in spans:
            if at < b - a:
                break
            at -= b - a
        raw += ffmpeg("-ss", f"{a + at:.3f}", "-i", path, "-an", "-frames:v", "1", "-vf", cropped(crop) + "scale=96:96,format=yuv444p",
                      "-f", "rawvideo", "-")[0]
    n = 96 * 96
    acc, total = [0, 0, 0], 0
    for i in range(0, len(raw) - 3 * n + 1, 3 * n):
        for y, u, v in zip(raw[i:i + n], raw[i + n:i + 2 * n], raw[i + 2 * n:i + 3 * n]):
            if y > 50 and 95 <= u <= 127 and 134 <= v <= 178:
                acc[0] += y
                acc[1] += u
                acc[2] += v
                total += 1
    return [round(x / total, 1) for x in acc] if total > n * count * 0.02 else None


def check(path, source=None, spans=None):
    """Проверяет ролик, цвет кожи сравнивает с исходником (только с отрезками spans, если они заданы). Возвращает {"ok", "problems", "notes", "facts"}."""
    info = probe(path)
    v, a = info["video"], info["audio"]
    if not v:
        raise UserError("в файле нет видео")
    bad, notes = [], []
    facts = {"size": f"{v['width']}x{v['height']}", "fps": v["fps"], "seconds": round(info["duration"], 2),
             "video": v["codec"], "audio": a and a["codec"], "mb": round(os.path.getsize(path) / 1e6, 1)}
    if [v["width"], v["height"]] not in list(FORMATS.values()):
        bad.append(f"размер {facts['size']}, для Reels нужен 1080x1920")
    elif v["height"] < 1920:
        notes.append(f"размер {facts['size']}: подходит для ленты и YouTube, для Reels и Shorts нужен 1080x1920")
    if v["codec"] != "h264" or v["pix_fmt"] != "yuv420p":
        bad.append(f"видео {v['codec']}/{v['pix_fmt']}, надёжнее H.264 yuv420p")
    if not 23 <= v["fps"] <= 61:
        bad.append(f"частота {v['fps']} кадров")
    if v["hdr"]:
        bad.append("HDR: на части телефонов цвета будут блёклыми")
    chain = ["-vf", "blackdetect=d=0.15:pix_th=0.08,freezedetect=n=-60dB:d=2"]
    if a:
        chain += ["-af", "loudnorm=I=-14:TP=-1.5:print_format=json,silencedetect=n=-50dB:d=1.5"]
    _, err = ffmpeg("-i", path, *chain, "-f", "null", "-")
    for s, e in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err):
        bad.append(f"чёрный экран {float(s):.2f}–{float(e):.2f} с")
    for s in re.findall(r"freeze_start: ([\d.]+)", err):
        notes.append(f"картинка застыла с {float(s):.2f} с")
    for s in re.findall(r"silence_start: (-?[\d.]+)", err):
        notes.append(f"тишина с {max(0, float(s)):.2f} с")
    if a:
        m = json.loads(re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", err)[-1])
        loud, peak = float(m["input_i"]), float(m["input_tp"])
        if math.isfinite(loud):
            facts.update(lufs=loud, true_peak=peak)
            if abs(loud + 14) > 1.5:
                bad.append(f"громкость {loud:.1f} LUFS, цель −14")
            if peak > -0.5:
                bad.append(f"пик {peak:.1f} dBTP, возможен хрип")
        else:
            notes.append("звуковая дорожка пустая")
    else:
        notes.append("нет звуковой дорожки")
    if source:
        was, now = skin(source, spans), skin(path)
        if was and now:
            facts["skin_before_after"] = [was, now]
            if now[2] - was[2] > 4:
                bad.append(f"кожа покраснела: Cr {was[2]} → {now[2]}")
            if abs(now[0] - was[0]) > 25:
                notes.append(f"яркость кожи изменилась: {was[0]} → {now[0]}")
        else:
            notes.append("цвет кожи не измерен: лица в кадре мало")
    return {"ok": not bad, "problems": bad, "notes": notes, "facts": facts}
