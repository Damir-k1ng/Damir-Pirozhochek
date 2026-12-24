# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Общая часть: запуск ffmpeg, сведения о файлах, пути к ресурсам."""
import json
import os
import re
import shutil
import subprocess

PACKAGE = os.path.dirname(os.path.abspath(__file__))
HOME = os.environ.get("PIROZHOCHEK_HOME") or os.path.join(os.path.expanduser("~"), ".pirozhochek")
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mts"}
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp"}
HDR = {"arib-std-b67", "smpte2084"}


class UserError(Exception):
    """Ошибка, которую человек может исправить сам. Показываем без трассировки."""


def assets_dir():
    """Шрифты и фильтры: внутри установленного пакета или в папке скилла репозитория."""
    for path in (os.path.join(PACKAGE, "assets"),
                 os.path.join(PACKAGE, "..", "skills", "ai-film-production", "assets")):
        if os.path.isdir(path):
            return os.path.normpath(path)
    raise UserError("не найдена папка assets, установите Pirozhochek заново")


def need(tool):
    path = shutil.which(tool)
    if not path:
        raise UserError(f"не найден {tool}. Установите ffmpeg: https://ffmpeg.org/download.html "
                        "(macOS: brew install ffmpeg-full, Windows: winget install Gyan.FFmpeg, Ubuntu: apt install ffmpeg)")
    return path


def run(args, cwd=None, env=None):
    """Запускает программу и возвращает (stdout, stderr). При сбое показывает последние строки."""
    r = subprocess.run(args, capture_output=True, cwd=cwd, env=env, stdin=subprocess.DEVNULL)
    err = r.stderr.decode("utf-8", "replace")
    if r.returncode:
        raise UserError(f"{os.path.basename(args[0])} завершился с ошибкой:\n" + "\n".join(err.strip().splitlines()[-8:]))
    return r.stdout, err


def ffmpeg(*args, cwd=None):
    return run([need("ffmpeg"), "-hide_banner", "-nostats", *args], cwd)


_filters = None


def has_filter(name):
    global _filters
    if _filters is None:
        out = run([need("ffmpeg"), "-hide_banner", "-filters"])[0].decode("utf-8", "replace")
        _filters = {line.split()[1] for line in out.splitlines() if "->" in line and len(line.split()) > 2}
    return name in _filters


def matrix(space, w, h):
    """Цветовая матрица исходника. Если не подписана: у маленького видео bt601, у HD bt709, как принято в плеерах."""
    if space in ("smpte170m", "bt470bg", "fcc"):
        return "bt601"
    if space in (None, "unknown", "reserved", "gbr") and max(w, h) < 1200:
        return "bt601"
    return "bt2020" if space in ("bt2020nc", "bt2020_ncl") else "bt709"


def probe(path):
    if not os.path.isfile(path):
        raise UserError(f"нет файла {path}")
    out, _ = run([need("ffprobe"), "-v", "error", "-show_streams", "-show_format", *(["-show_frames"] if is_photo(path) else []),
                  "-of", "json", path])
    d = json.loads(out)
    # поворот фотографии с телефона записан не в потоке, а в самом кадре
    turned = [x for f in d.get("frames", [])[:1] for x in f.get("side_data_list", [])]
    info = {"file": os.path.abspath(path), "duration": float(d.get("format", {}).get("duration") or 0),
            "video": None, "audio": None, "comment": d.get("format", {}).get("tags", {}).get("comment", "")}
    for s in d.get("streams", []):
        if s["codec_type"] == "video" and not info["video"] and not s.get("disposition", {}).get("attached_pic"):
            w, h = s["width"], s["height"]
            turn = next((abs(int(float(x["rotation"]))) for x in s.get("side_data_list", []) + turned if "rotation" in x), 0)
            if turn % 180 == 90:
                w, h = h, w
            num, den = (s.get("avg_frame_rate") or "0/1").split("/")
            info["video"] = {"codec": s.get("codec_name"), "width": w, "height": h,
                             "fps": round(float(num) / float(den), 3) if float(den) else 0,
                             "pix_fmt": s.get("pix_fmt"), "hdr": s.get("color_transfer") in HDR, "matrix": matrix(s.get("color_space"), w, h)}
        elif s["codec_type"] == "audio" and not info["audio"]:
            info["audio"] = {"codec": s.get("codec_name"), "rate": int(s.get("sample_rate") or 0),
                             "channels": s.get("channels")}
    return info


def is_photo(path):
    return os.path.splitext(path)[1].lower() in PHOTO_EXT


def find_videos(paths, photos=False):
    """Файлы и папки превращает в список видео и фото. Папку читает по порядку имён (2 раньше 10).

    Фото из папки берёт, если об этом попросили или видео в ней нет: рядом с роликом часто лежит обложка."""
    def natural(name):
        return [(0, int(x), "") if x.isdigit() else (1, 0, x.lower()) for x in re.split(r"(\d+)", name) if x]
    files = []
    for p in paths:
        p = os.path.abspath(os.path.expanduser(p))
        if os.path.isdir(p):
            names = [n for n in sorted(os.listdir(p), key=natural) if not n.startswith(".")]
            films = [n for n in names if os.path.splitext(n)[1].lower() in VIDEO_EXT]
            files += [os.path.join(p, n) for n in names if n in films or (is_photo(n) and (photos or not films))]
        elif os.path.splitext(p)[1].lower() in (".heic", ".heif"):
            raise UserError(f"формат HEIC не поддерживается: сохраните {os.path.basename(p)} как JPEG")
        elif os.path.isfile(p):
            files.append(p)
        else:
            raise UserError(f"нет файла или папки {p}")
    if not files:
        raise UserError("не нашёл ни видео (mp4, mov, m4v, mkv, webm, avi, mts), ни фото (jpg, png, webp)")
    return files


def free_name(path):
    """Не затираем готовые ролики: ролик.mp4, ролик-2.mp4, ролик-3.mp4…"""
    base, ext = os.path.splitext(path)
    n, out = 1, path
    while os.path.exists(out):
        n += 1
        out = f"{base}-{n}{ext}"
    return out


def esc_path(path):
    """Путь внутри аргумента фильтра ffmpeg."""
    return "'" + path.replace("\\", "/").replace(":", "\\:").replace("'", "'\\\\\\''") + "'"


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except OSError:
        raise UserError(f"не удалось открыть {path}")
    except ValueError as e:
        raise UserError(f"в файле {path} ошибка JSON: {e}")
