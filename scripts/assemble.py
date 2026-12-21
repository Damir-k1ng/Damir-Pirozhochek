#!/usr/bin/env python3
"""Сборка вертикального ролика по списку планов (shots.json) одной командой ffmpeg.

Умеет: нарезка дублей, скорость, punch-in (укрупнение), склейка, белая вспышка
на стыке, пословные титры, музыка с приглушением под голос (ducking), общий LUT,
нормализация громкости до -14 LUFS, стоп-кадры на стыках для листа непрерывности.
Для горизонтальных исходников: "crop" [w, h, x, y] вырезает вертикальный кадр
(x может быть выражением ffmpeg от t, чтобы вести камеру за спикером),
"anchor_y" держит лицо при punch-in, "cutaways" кладут перебивку поверх,
не прерывая звук основного плана.

Запуск:
    python3 scripts/assemble.py shots.json            # собрать
    python3 scripts/assemble.py shots.json --dry-run  # только показать команду

Формат shots.json — см. scripts/shots.example.json.
"""
import json
import os
import shlex
import subprocess
import sys


def esc(text):
    """Экранирование текста для drawtext."""
    return (text.replace("\\", "\\\\").replace("'", "\u2019")
            .replace(":", "\\:").replace("%", "\\%").replace(",", "\\,"))


def build(cfg, base):
    W, H = cfg.get("size", [1080, 1920])
    fps = cfg.get("fps", 30)
    repo_font = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fonts", "MontserratExtraBold.ttf")
    font = cfg.get("font", repo_font if os.path.exists(repo_font) else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    shots = cfg["shots"]
    p = lambda f: f if os.path.isabs(f) else os.path.join(base, f)

    inputs, chains, vlabels, alabels = [], [], [], []
    cut_times, t = [], 0.0
    for i, s in enumerate(shots):
        inputs += ["-i", p(s["file"])]
        a, b = s["in"], s["out"]
        speed = s.get("speed", 1.0)
        punch = s.get("punch", 1.0)  # 1.2 = на 20 % крупнее
        v = f"[{i}:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{speed},"
        src_crop = s.get("crop") or cfg.get("crop")  # [w, h, x, y] в пикселях исходника
        if src_crop:
            v += "crop={}:{}:{}:{},".format(*src_crop)
        v += f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        if punch != 1.0:
            ay = s.get("anchor_y", 0.5)  # 0 = держать верх кадра (лицо), 0.5 = центр
            v += f"crop=iw/{punch}:ih/{punch}:(iw-ow)/2:(ih-oh)*{ay},scale={W}:{H},"
        v += f"fps={fps},setsar=1,format=yuv420p[v{i}]"
        chains.append(v)
        if s.get("mute") or not s.get("has_audio", True):
            chains.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{(b - a) / speed}[a{i}]")
        else:
            chains.append(f"[{i}:a]atrim={a}:{b},asetpts=PTS-STARTPTS,atempo={speed},"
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
        inputs += ["-i", p(c["file"])]
        dur = c["out"] - c["in"]
        cv = f"[{idx}:v]trim={c['in']}:{c['out']},setpts=PTS-STARTPTS+{c['at']}/TB,"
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
        chains.append(f"{cur}lut3d={shlex.quote(p(cfg['lut']))}[vl]")
        cur = "[vl]"

    # пословные титры
    cap = cfg.get("caption_style", {})
    size = cap.get("size", 84)
    y = cap.get("y", 0.68)
    color = cap.get("color", "white")
    draws = []
    for c in cfg.get("captions", []):
        # автоподбор: строка не шире 90 % кадра (ширина заглавной ~0,75 кегля)
        fs = min(c.get("size", size), int(W * 0.9 / (max(len(c["text"]), 1) * 0.75)))
        draws.append(
            f"drawtext=fontfile={font}:text='{esc(c['text'])}':fontsize={fs}:"
            f"fontcolor={c.get('color', color)}:borderw=5:bordercolor=black@0.6:"
            f"x=(w-tw)/2:y=h*{c.get('y', y)}:enable='between(t,{c['start']},{c['end']})'")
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
    chains.append(f"{aud}loudnorm=I=-14:TP=-1.5:LRA=11[aout]")

    out = p(cfg.get("output", "out.mp4"))
    cmd = (["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + inputs +
           ["-filter_complex", ";".join(chains), "-map", cur, "-map", "[aout]",
            "-c:v", "libx264", "-preset", cfg.get("preset", "medium"), "-crf", str(cfg.get("crf", 18)),
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", "-t", f"{total:.3f}", out])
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
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    path = sys.argv[1]
    cfg = json.load(open(path, encoding="utf-8"))
    cmd, out, cuts, total = build(cfg, os.path.dirname(os.path.abspath(path)))
    if "--dry-run" in sys.argv:
        print(shlex.join(cmd))
        return
    subprocess.run(cmd, check=True)
    print(f"Готово: {out} ({total:.2f} с), стыки: {cuts}")
    print("Стоп-кадры стыков:", stills(out, cuts))


if __name__ == "__main__":
    main()
