#!/usr/bin/env python3
# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Damir-Pirozhochek
# SPDX-License-Identifier: MIT
"""Учебные исходники (цветные клипы и музыка), чтобы попробовать сборщики без своих файлов.

  python3 scripts/demo_media.py папка                 # aroll, broll1, broll2, music для Remotion
Существующие файлы не перезаписываются.
"""
import json
import os
import subprocess
import sys

COLORS = [("0x2B1055", "0xD53A9D"), ("0x0F4C5C", "0xE36414"), ("0x1B4332", "0x95D5B2"), ("0x14213D", "0xFCA311")]


def run(*args):
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args], check=True)


def clip(path, n=0, seconds=8, sound=True):
    if os.path.exists(path):
        return
    a, b = COLORS[n % len(COLORS)]
    src = ["-f", "lavfi", "-i", f"gradients=s=720x1280:r=30:d={seconds}:c0={a}:c1={b}:speed=0.03:seed={n + 1}"]
    if sound:
        src += ["-f", "lavfi", "-i", f"sine=f={220 + 60 * n}:d={seconds}", "-af", "volume=0.3", "-c:a", "aac"]
    run(*src, "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", path)


def music(path, seconds=10):
    if os.path.exists(path):
        return
    run("-f", "lavfi", "-i", f"aevalsrc='0.5*sin(2*PI*90*t)*exp(-8*mod(t,0.5))':d={seconds}", path)


def make_demo(folder):
    """Готовит папку с исходниками и shots.json, возвращает путь к shots.json."""
    os.makedirs(folder, exist_ok=True)
    f = lambda name: os.path.join(folder, name)
    clip(f("take1.mp4"), 0)
    clip(f("take2.mp4"), 1, sound=False)
    clip(f("take3.mp4"), 2)
    music(f("music.mp3"))
    path = f("shots.json")
    if not os.path.exists(path):
        cfg = {
            "size": [1080, 1920], "fps": 30, "output": "demo.mp4", "preset": "veryfast",
            "music": "music.mp3", "music_volume": 0.5,
            "lut": "assets/luts/reels-clean.cube",
            "shots": [
                {"file": "take1.mp4", "in": 0, "out": 2},
                {"file": "take2.mp4", "in": 0.5, "out": 2.5, "speed": 1.25},
                {"file": "take3.mp4", "in": 1, "out": 2.5},
                {"file": "take3.mp4", "in": 2.5, "out": 4, "punch": 1.2},
            ],
            "flashes": [2.0],
            "captions": [
                {"text": "МОЙ ПЕРВЫЙ REELS", "start": 0, "end": 2, "size": 120, "y": 0.15},
                {"text": "СКИДКА 50%", "start": 2, "end": 3.6, "color": "#D7FF3A"},
                {"text": "ДЛИННЫЙ ТИТР САМ ПЕРЕНОСИТСЯ", "start": 3.6, "end": 6.6},
            ],
        }
        with open(path, "w", encoding="utf-8") as out:
            json.dump(cfg, out, ensure_ascii=False, indent=1)
    return path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    d = sys.argv[1]
    os.makedirs(d, exist_ok=True)
    clip(os.path.join(d, "aroll.mp4"), 0)
    clip(os.path.join(d, "broll1.mp4"), 1)
    clip(os.path.join(d, "broll2.mp4"), 2)
    music(os.path.join(d, "music.mp3"))
    print("Готово:", d)
