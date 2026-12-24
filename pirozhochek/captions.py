# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Титры по словам в формате ASS: активное слово подсвечивается, строка всегда помещается в кадр."""
from .media import UserError

# такие слова не оставляем последними на экране: «агенты у | агента была» → «агенты | у агента была»
HANGING = set("а и но в во на у к ко с со о об от до из за по под над при для не ни the a an to of in on at and or for".split())
CHAR = 0.54  # средняя ширина заглавной буквы в долях кегля libass


def on_timeline(clips, fps):
    """Переносит слова из времени исходника во время готового ролика. Вырезанные слова пропадают."""
    out = []
    for c in clips:
        base, speed = c["at"] / fps, c.get("speed", 1)
        for a, b in c["frames"]:
            a, b = a / fps, b / fps
            for w in c.get("words", []):
                if a <= (w["a"] + w["b"]) / 2 < b:
                    out.append({"t": w["t"], "a": base + (max(w["a"], a) - a) / speed, "b": base + (min(w["b"], b) - a) / speed})
            base += (b - a) / speed
    return sorted(out, key=lambda w: w["a"])


def groups(words, per=3, chars=22):
    """Короткие фразы: до per слов, не разрывая их паузой и концом предложения."""
    out = []
    for w in words:
        g = out[-1] if out else None
        if (g and len(g) < per and len(" ".join(x["t"] for x in g)) + 1 + len(w["t"]) <= chars
                and w["a"] - g[-1]["b"] < 0.6 and g[-1]["t"][-1:] not in ".!?…"
                and not (g[-1]["t"][-1:] in ",;:" and (len(g) > 1 or g[-1]["b"] - g[0]["a"] > 0.5))):
            g.append(w)
        else:
            if g and len(g) > 1 and g[-1]["t"].lower() in HANGING and w["a"] - g[-1]["b"] < 0.6 and len(w["t"]) < chars - 3:
                out.append([g.pop(), w])
            else:
                out.append([w])
    return out


def stamp(t):
    cs = max(0, round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def color(hex_):
    h = hex_.lstrip("#")
    try:
        int(h, 16)
        if len(h) != 6:
            raise ValueError
    except ValueError:
        raise UserError(f"цвет «{hex_}» нужен в виде #FFD60A")
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def clean(text):
    """Фигурные скобки и обратная черта в ASS служебные."""
    return text.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def wrap(text, size, width, lines=3):
    """Делит текст на строки и при необходимости уменьшает кегль."""
    words = clean(text).split()
    while True:
        limit = width / (size * CHAR)
        rows = [""]
        for w in words:
            if rows[-1] and len(rows[-1]) + 1 + len(w) > limit:
                rows.append(w)
            else:
                rows[-1] = (rows[-1] + " " + w).strip()
        if (len(rows) <= lines and max(map(len, rows)) <= limit) or size < 24:
            return rows, int(size)
        size *= 0.94


def build(plan, words, total):
    """Текст ASS-файла или None, если рисовать нечего."""
    W, H = plan["size"]
    k = min(W, H) / 1080
    c = plan["captions"]
    size, width = c["size"] * k, min(W * 0.80, 1100 * k)
    events = []

    def add(layer, a, b, style, text):
        if b - a > 0.02:
            events.append(f"Dialogue: {layer},{stamp(a)},{stamp(b)},{style},,0,0,0,,{text}")

    if c["on"]:
        accent, main = color(c["accent"]), color(c["color"])
        gs = groups(words, c["words"])
        for n, g in enumerate(gs):
            after = gs[n + 1][0]["a"] if n + 1 < len(gs) else total
            end = after if after - g[-1]["b"] < 0.5 else g[-1]["b"] + 0.15
            texts = [clean(w["t"]).rstrip(".,;:") or clean(w["t"]) for w in g]  # точки и запятые в титрах лишние
            if c["upper"]:
                texts = [t.upper() for t in texts]
            rows, fs = wrap(" ".join(texts), size, width, 2)
            breaks, pos = set(), 0
            for r in rows[:-1]:
                pos += len(r.split())
                breaks.add(pos)
            for i in range(len(g)):
                parts, j = [], 0
                for m, t in enumerate(texts):
                    for piece in t.split():  # «в 2 раза» после замены может быть одним словом
                        lead = "" if j == 0 else ("\\N" if j in breaks else " ")
                        parts.append(f"{lead}{{\\1c{accent if m == i else main}&}}{piece}")
                        j += 1
                pop = "{\\fscx92\\fscy92\\t(0,80,\\fscx100\\fscy100)}" if i == 0 else ""
                add(1, g[i]["a"], g[i + 1]["a"] if i + 1 < len(g) else end, "Sub", f"{{\\fs{fs}}}{pop}" + "".join(parts))
    for text, a, b in ((plan["title"], 0, min(plan["title_seconds"], total)),
                       (plan["cta"], max(0, total - plan["cta_seconds"]), total)):
        if text:
            rows, fs = wrap(text, 76 * k, min(W * 0.76, 1100 * k))
            add(2, a, b, "Box", f"{{\\fs{fs}\\fad(120,120)}}" + "\\N".join(rows))
    if not events:
        return None
    font, low = c["font"], round(H * (1 - c["y"]))
    fmt = ("Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,"
           "ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding")
    side = round(W * 0.09)
    return "\n".join([
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 2",
        "ScaledBorderAndShadow: yes", "YCbCr Matrix: TV.709", "", "[V4+ Styles]", f"Format: {fmt}",
        f"Style: Sub,{font},{size:.0f},{color(c['color'])},&H00FFFFFF,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,"
        f"{6 * k:.1f},{2 * k:.1f},2,{side},{side},{low},1",
        f"Style: Box,{font},{76 * k:.0f},&H00101010,&H00FFFFFF,&H00FFFFFF,&H00FFFFFF,0,0,0,0,100,100,0,0,3,"
        f"{16 * k:.1f},0,8,{side},{side},{round(H * 0.14)},1",
        "", "[Events]", "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text", *events, ""])


def srt(words):
    """Обычные субтитры для загрузки на площадку или в монтажную программу."""
    def t(x):
        ms = round(x * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    return "\n".join(f"{n}\n{t(g[0]['a'])} --> {t(g[-1]['b'])}\n{' '.join(w['t'] for w in g)}\n"
                     for n, g in enumerate(groups(words, 7, 42), 1))
