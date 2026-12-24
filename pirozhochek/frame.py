# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Умный кадр: убирает чёрные поля, находит склейки исходника и говорящего человека, выбирает крупный кроп.

Нейросетей нет. Человек находится по коже, которая движется: деревянная стена того же цвета стоит на месте."""
from operator import sub

from .media import ffmpeg

GW, GH = 96, 54
SIZE = GW * GH
SHARP = 1.9   # во столько раз увеличивать исходник ещё можно, дальше лицо становится мыльным


def read(path, start, end, fps):
    """Все кадры отрезка в размере 96x54. Номера совпадают с номерами кадров при сборке."""
    raw, _ = ffmpeg("-ss", f"{start / fps:.6f}", "-t", f"{(end - start) / fps + 0.5:.6f}", "-i", path, "-an", "-vf",
                    f"fps={fps}:start_time=0,scale={GW}:{GH}:flags=area,format=yuv444p", "-f", "rawvideo", "-")
    n = 3 * SIZE
    return [raw[i:i + n] for i in range(0, min(len(raw), (end - start) * n) - n + 1, n)]


def shots(frames, fps):
    """Границы планов внутри исходника: [[0, 120], [120, 300]]."""
    diff = [0] + [sum(map(abs, map(sub, a[:SIZE:3], b[:SIZE:3]))) / (SIZE / 3) for a, b in zip(frames, frames[1:])]
    cuts, short = [0], round(fps / 2)
    for i, x in enumerate(diff):
        near = diff[max(1, i - 6):i] + diff[i + 1:i + 7]
        if x > 14 and x > 4 * sum(near) / max(1, len(near)) and i - cuts[-1] >= short and len(frames) - i >= short:
            cuts.append(i)
    return [[a, b] for a, b in zip(cuts, cuts[1:] + [len(frames)])]


def bars(frames):
    """Картинка без чёрных полей: (x0, y0, x1, y1) в клетках сетки."""
    some = frames[::max(1, len(frames) // 24)]
    top = [max(f[i] for f in some) for i in range(SIZE)]

    def dark(line):  # логотип на поле не мешает: смотрим на 85 % самых тёмных клеток
        return sorted(line)[len(line) * 85 // 100] < 34
    x0, y0, x1, y1 = 0, 0, GW, GH
    while x0 < GW // 3 and dark(top[x0::GW]):
        x0 += 1
    while x1 > GW * 2 // 3 and dark(top[x1 - 1::GW]):
        x1 -= 1
    while y0 < GH // 3 and dark(top[y0 * GW + x0:y0 * GW + x1]):
        y0 += 1
    while y1 > GH * 2 // 3 and dark(top[(y1 - 1) * GW + x0:(y1 - 1) * GW + x1]):
        y1 -= 1
    # край поля попадает в середину клетки, поэтому берём на клетку глубже
    return x0 + (x0 > 0), y0 + (y0 > 0), x1 - (x1 < GW), y1 - (y1 < GH)


def speaker(frames, box, fps):
    """(левый край, середина, правый край) говорящего в клетках или None, если уверенности нет."""
    some = frames[::max(1, round(fps / 5))][:150]
    x0, y0, x1, y1 = box
    points = []
    for y in range(y0, y1):
        for x in range(x0, x1):
            i = y * GW + x
            n = sum(1 for f in some if f[i] > 45 and 95 <= f[SIZE + i] <= 127 and 132 <= f[2 * SIZE + i] <= 178)
            if n < len(some) * 0.1:
                continue
            light = [f[i] for f in some]
            moves = sum(1 for p, q in zip(light, light[1:]) if abs(p - q) > 10)
            if moves > len(some) * 0.06:
                points.append((x, y, n * moves / len(some)))
    # полоса цвета кожи от верха до низа узкая: это стена или дверь, которая дрожит вместе с камерой
    tall = {x for x in range(x0, x1) if sum(1 for p in points if p[0] == x) > (y1 - y0) * 0.8}
    if len(tall) < (x1 - x0) * 0.25:
        points = [p for p in points if not {p[0] - 1, p[0], p[0] + 1} & tall]
    if len(points) < (x1 - x0) * (y1 - y0) * 0.004:
        return None

    def at(items, share):
        need, sum_ = share * sum(n for _, n in items), 0
        for v, n in sorted(items):
            sum_ += n
            if sum_ >= need:
                return v
        return items[-1][0]
    ys = [(y, n) for _, y, n in points]
    high, low = at(ys, 0.05), at(ys, 0.95)
    face = [(x + 0.5, n) for x, y, n in points if y <= high + max(2, (low - high) * 0.4)]
    return at(face, 0.1), at(face, 0.5), at(face, 0.9)


def white(spans, count=8):
    """Цвет светлых поверхностей [r, g, b] от 0 до 1 или None, если их мало. spans: [файл, начало, конец, фильтр кропа]."""
    acc, total = [0, 0, 0], 0
    for i in range(count):
        path, a, b, crop = spans[i * len(spans) // count]
        same = [j for j in range(count) if j * len(spans) // count == i * len(spans) // count]
        at = a + (b - a) * (same.index(i) + 0.5) / len(same)
        raw, _ = ffmpeg("-ss", f"{at:.3f}", "-i", path, "-an", "-frames:v", "1", "-vf",
                        f"{crop}scale={GW}:{GH}:flags=area,format=rgb24", "-f", "rawvideo", "-")
        for r, g, b_ in zip(raw[::3], raw[1::3], raw[2::3]):
            if min(r, g, b_) > 140 and max(r, g, b_) - min(r, g, b_) < 70 and max(r, g, b_) < 254:
                acc[0], acc[1], acc[2], total = acc[0] + r, acc[1] + g, acc[2] + b_, total + 1
    return [round(x / total / 255, 4) for x in acc] if total > SIZE * count * 0.03 else None


def white_cube(color, n=33):
    """LUT, который делает светлые поверхности нейтральными. Средние тона, где лежит кожа, почти не меняются."""
    light = 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]
    gain = [min(1.25, max(0.8, light / x)) for x in color]
    rows = [f"LUT_3D_SIZE {n}"]
    for i in range(n ** 3):
        rgb = [i % n / (n - 1), i // n % n / (n - 1), i // n // n / (n - 1)]
        y = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
        t = min(1.0, max(0.0, (y - 0.3) / 0.4))
        t = t * t * (3 - 2 * t)
        rows.append(" ".join(f"{min(1.0, x * (1 + (g - 1) * t)):.5f}" for x, g in zip(rgb, gain)))
    return "\n".join(rows) + "\n"


def shape(w, h, size):
    """Ширина кропа из картинки w x h: во весь кадр, если хватает чёткости, иначе квадрат на размытом фоне."""
    aspect = size[0] / size[1]
    if w / h <= aspect * 1.05:
        return None
    if size[1] / h <= SHARP or aspect >= 1:
        return h * aspect
    return min(w, h)


def analyse(path, info, start, end, fps, size, split=True):
    """Планы исходника с кропом: [(первый кадр, последний, [x, y, ширина, высота] в долях или None)]."""
    frames = read(path, start, end, fps)
    if len(frames) < 2:
        return [(start, end, None)]
    box = bars(frames)
    x0, y0, x1, y1 = box
    clean = None if box == (0, 0, GW, GH) else [x0 / GW, y0 / GH, (x1 - x0) / GW, (y1 - y0) / GH]
    vw, vh = info["video"]["width"], info["video"]["height"]
    width = shape((x1 - x0) / GW * vw, (y1 - y0) / GH * vh, size)
    out = []
    for a, b in shots(frames, fps) if split else [[0, len(frames)]]:
        crop, who = clean, speaker(frames[a:b], box, fps) if width else None
        if who:
            w = width / vw
            left, middle, right = (x / GW for x in who)
            if right - left < w:  # иначе в кадре несколько людей или человек ходит: показываем всё
                x = min(max(middle - w / 2, x0 / GW), x1 / GW - w)
                crop = [x, y0 / GH, w, (y1 - y0) / GH]
        crop = crop and [round(v, 4) for v in crop]
        if out and out[-1][2] == crop:
            out[-1] = (out[-1][0], start + b, crop)
        else:
            out.append((start + a, start + b, crop))
    out[-1] = (out[-1][0], end, out[-1][2])
    return out
