# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Команды в терминале: pirozhochek reel видео.mp4"""
import argparse
import json
import os
import shutil
import sys

from . import __version__, check, editor, media, plan, render, speech, tools


def doctor():
    """Что установлено и чего не хватает."""
    ff = shutil.which("ffmpeg") and shutil.which("ffprobe")
    state = {"version": __version__, "python": sys.version.split()[0], "ffmpeg": bool(ff), "problems": []}
    if not ff:
        state["problems"].append("нет ffmpeg: https://ffmpeg.org/download.html")
    else:
        for name, why in (("ass", "не будет титров"), ("zscale", "не получится обработать HDR-видео с телефона")):
            if not media.has_filter(name):
                state["problems"].append(f"в ffmpeg нет фильтра {name}: {why}. macOS: brew install ffmpeg-full")
    state["speech"] = bool(speech.engine_python())
    if not state["speech"]:
        state["problems"].append("нет распознавания речи: pirozhochek setup")
    state["agents"] = [a for a in tools.AGENTS if shutil.which(a)]
    state["programs"] = {x: bool(shutil.which(x)) for x in ("node", "uv", "git", "auto-editor", "whisperx")}
    state["ready"] = not state["problems"]
    return state


def style_args(p):
    p.add_argument("--title", help="заголовок в первые 3 секунды")
    p.add_argument("--cta", help="призыв в конце, например «Подпишись @ник»")
    p.add_argument("--music", help="файл музыки, под речью она станет тише")
    p.add_argument("--lut", help="цветовой фильтр: reels-clean, teal-orange, warm-film или файл .cube")
    p.add_argument("--white-balance", action="store_true", help="убрать цветной оттенок с белого: сцена, экран, лампы")
    p.add_argument("--fit", default="auto", choices=["auto", "crop", "blur"], help="auto сама находит говорящего, crop обрезает кадр, blur оставляет всё на размытом фоне")
    p.add_argument("--focus", help="где лицо в кадре: 0.5,0.4 (доли ширины и высоты)")
    p.add_argument("--format", default="9:16", choices=list(plan.FORMATS), help="9:16 для Reels и Shorts, 4:5 и 1:1 для ленты, 16:9 для YouTube")
    p.add_argument("--speed", type=float, default=1.0, help="скорость видео от 0.25 до 4")
    p.add_argument("--transition", choices=list(render.TRANSITIONS), help="переход между клипами, по умолчанию встык")
    p.add_argument("--transition-seconds", type=float, help="длина перехода, секунды (0.4)")
    p.add_argument("--logo", help="картинка логотипа, лучше png с прозрачным фоном")
    p.add_argument("--logo-position", default="top-right", choices=list(render.CORNERS))
    p.add_argument("--zoom", type=float, default=1.0, help="укрупнить кадр, например 1.3")
    p.add_argument("--font", help="шрифт титров, по умолчанию Montserrat ExtraBold")
    p.add_argument("--accent", help="цвет активного слова, например #FFD60A")
    p.add_argument("--no-captions", action="store_true", help="без титров и распознавания речи")
    p.add_argument("--no-cut", action="store_true", help="не вырезать паузы")
    p.add_argument("--pause", type=float, default=0.45, help="вырезать паузы длиннее, секунды (0.45)")
    p.add_argument("--fix", action="append", default=[], metavar="БЫЛО=СТАЛО", help="исправить слово в титрах")
    p.add_argument("--no-credit", action="store_true", help="не писать автора программы в свойства файла")
    p.add_argument("--out-dir", help="папка результатов, по умолчанию montage рядом с видео")


def story_args(p):
    p.add_argument("--voiceover", help="файл озвучки: титры берутся из неё, звук видео становится тихим фоном")
    p.add_argument("--original-volume", type=float, help="громкость звука видео под озвучкой, от 0 до 1 (0.15)")
    p.add_argument("--photos", action="store_true", help="брать из папки и фото, если в ней есть видео")
    p.add_argument("--photo-seconds", type=float, help="сколько держать каждое фото: 3 с или поровну на всю озвучку")
    p.add_argument("--cut", action="append", default=[], help="вырезать отрезки: 0-3.5,41-44")
    p.add_argument("--keep", action="append", default=[], help="оставить только отрезки: 10-25,40-52")


def speech_args(p):
    p.add_argument("--lang", default="ru", help="язык речи: ru, kk, en… или auto")
    p.add_argument("--model", help=f"модель распознавания, по умолчанию {speech.DEFAULT_MODEL}; на слабом компьютере small")
    p.add_argument("--engine", default="auto", choices=["auto", "whisperx"])


def look(a):
    """Общие настройки ролика из аргументов."""
    fixes = {}
    for f in a.fix:
        old, eq, new = f.partition("=")
        if not eq:
            raise media.UserError(f"--fix «{f}»: нужен вид БЫЛО=СТАЛО")
        fixes[old.strip()] = new.strip()
    focus = None
    if a.focus:
        try:
            x, y = (float(v) for v in a.focus.split(","))
        except ValueError:
            raise media.UserError("--focus нужен в виде 0.5,0.4")
        focus = [x, y]
    text = {k: v for k, v in (("font", a.font), ("accent", a.accent)) if v}
    return {"out_dir": a.out_dir, "pause": a.pause, "cut_pauses": not a.no_cut, "captions": not a.no_captions, "lang": a.lang,
            "model": a.model, "engine": a.engine, "replace": fixes, "fit": a.fit, "focus": focus, "zoom": a.zoom,
            "white_balance": a.white_balance, "format": a.format, "speed": a.speed, "logo": a.logo, "logo_position": a.logo_position,
            "transition": a.transition, "transition_seconds": a.transition_seconds, "title": a.title, "cta": a.cta,
            "music": os.path.abspath(os.path.expanduser(a.music)) if a.music else None, "lut": a.lut,
            "captions_style": text or None, "credit": False if a.no_credit else None}


def moments_of(items):
    """«1:05-1:40=Заголовок» → {"start": 65, "end": 100, "title": "Заголовок"}"""
    out = []
    for item in items:
        span, _, title = item.partition("=")
        ranges = plan.parse_ranges(span)
        if len(ranges) != 1:
            raise media.UserError(f"момент «{item}» нужен в виде 1:05-1:40=Заголовок")
        out.append({"start": ranges[0][0], "end": ranges[0][1], "title": title})
    return out


def parser():
    p = argparse.ArgumentParser(prog="pirozhochek", description="Pirozhochek: сырое видео → готовый Reels. Автор: Damir Kabdulla")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True, metavar="команда")

    def add(name, text):
        return sub.add_parser(name, help=text, description=text)
    add("doctor", "проверить, что установлено")
    add("setup", "установить распознавание речи (один раз)")
    for name, text in (("reel", "собрать ролик: паузы, титры, 9:16, громкость, проверка"), ("plan", "только план монтажа, без рендера")):
        q = add(name, text)
        q.add_argument("files", nargs="+", help="видео по порядку или папка с видео")
        style_args(q)
        story_args(q)
        speech_args(q)
        if name == "reel":
            q.add_argument("--draft", action="store_true", help="быстрый черновик")
    q = add("shorts", "нарезать длинное видео на несколько роликов")
    q.add_argument("file")
    q.add_argument("--moment", action="append", default=[], metavar="ОТРЕЗОК=ЗАГОЛОВОК",
                   help="момент вида 1:05-1:40=Заголовок, можно несколько. Без него покажу текст речи с секундами")
    style_args(q)
    speech_args(q)
    q.add_argument("--draft", action="store_true", help="быстрый черновик")
    q = add("render", "собрать ролик по готовому плану")
    q.add_argument("plan")
    q.add_argument("--draft", action="store_true")
    q = add("transcribe", "распознать речь и показать текст с секундами")
    q.add_argument("file")
    q.add_argument("--out-dir")
    speech_args(q)
    q = add("check", "проверить готовый ролик")
    q.add_argument("file")
    q.add_argument("--source", help="исходник, чтобы сравнить цвет кожи")
    q = add("frames", "сохранить лист стоп-кадров")
    q.add_argument("file")
    q.add_argument("--count", type=int, default=12)
    q.add_argument("--start", type=float, default=0.0)
    q.add_argument("--end", type=float)
    q = add("probe", "сведения о файле")
    q.add_argument("file")
    q = add("edl", "склейки плана для DaVinci Resolve и Premiere")
    q.add_argument("plan")
    q = add("tools", "внешние инструменты: list или install")
    q.add_argument("action", choices=["list", "install"])
    q.add_argument("names", nargs="*", metavar="имя")
    q.add_argument("--all", action="store_true", help="поставить все")
    q.add_argument("--for", dest="who", default="auto", choices=["auto", "claude", "codex", "both"])
    q.add_argument("--dry-run", action="store_true", help="только показать команды")
    q = add("connect", "подключить MCP к Claude Code и Codex: self или higgsfield")
    q.add_argument("target", nargs="?", default="self", choices=["self", "higgsfield"])
    q.add_argument("--for", dest="who", default="auto", choices=["auto", "claude", "codex", "both"])
    q.add_argument("--dry-run", action="store_true", help="только показать команды")
    q = add("editor", "открыть видеоредактор с шаблонами в браузере")
    q.add_argument("--port", type=int, default=8321)
    q.add_argument("--dir", help="папка с собранным редактором, если вы собрали его сами")
    q.add_argument("--no-browser", action="store_true", help="не открывать браузер, только показать адрес")
    add("mcp", "запустить MCP-сервер (его вызывает агент)")
    return p


def show(data):
    print(json.dumps(data, ensure_ascii=False, indent=1))


def report(r):
    f = r["facts"]
    print(f"{f['size']}, {f['fps']:g} кадров/с, {f['seconds']} с, {f['mb']} МБ" + (f", {f['lufs']} LUFS" if "lufs" in f else ""))
    for x in r["problems"]:
        print("  ✗ " + x)
    for x in r["notes"]:
        print("  · " + x)
    if r["ok"]:
        print("  ✓ проверка пройдена")


def finish(path, draft, log):
    p = plan.check(media.read_json(path))
    out = render.render(p, draft, log)
    print(f"\nГотово: {out}")
    r = check.check(out, *plan.face_source(p))
    report(r)
    return 0 if r["ok"] else 2


def run(a):
    def log(text):
        print(text, file=sys.stderr)
    if a.cmd == "mcp":
        from .mcp import serve
        serve()
    elif a.cmd == "editor":
        editor.serve(a.dir, a.port, not a.no_browser, log)
    elif a.cmd == "doctor":
        d = doctor()
        print(f"Pirozhochek {d['version']} · Python {d['python']}")
        for x in d["problems"]:
            print("  ✗ " + x)
        print("  Агенты: " + (", ".join(d["agents"]) or "не найдены"))
        print("  " + ", ".join(f"{k} {'есть' if v else 'нет'}" for k, v in d["programs"].items()))
        if d["ready"]:
            print("  ✓ всё готово к работе")
        return 0 if d["ready"] else 1
    elif a.cmd == "setup":
        speech.setup(log)
    elif a.cmd in ("reel", "plan"):
        path, p = plan.make(a.files, cut=",".join(a.cut), keep=",".join(a.keep), photos=a.photos, photo_seconds=a.photo_seconds, log=log,
                            voiceover=a.voiceover, original_volume=a.original_volume, **look(a))
        s = plan.summary(p)
        if "warning" in s:
            log("Внимание: " + s["warning"])
        print(f"План: {path}\n{s['source_seconds']} с → {s['result_seconds']} с, кусков: {s['pieces']}, слов в титрах: {s['words']}")
        if a.cmd == "reel":
            return finish(path, a.draft, log)
    elif a.cmd == "shorts":
        if not a.moment:
            path = os.path.abspath(a.file)
            words, _ = plan.words_for(path, plan.workdir([path], a.out_dir), a.lang, a.model, a.engine, log)
            print(plan.text_of(words) + "\n\nВыберите моменты и запустите ещё раз: --moment \"1:05-1:40=Заголовок\" --moment …")
            return 0
        made = plan.shorts(a.file, moments_of(a.moment), log=log, **look(a))
        return max([finish(path, a.draft, log) for path, _, _ in made])
    elif a.cmd == "render":
        return finish(a.plan, a.draft, log)
    elif a.cmd == "transcribe":
        path = os.path.abspath(a.file)
        words, store = plan.words_for(path, plan.workdir([path], a.out_dir), a.lang, a.model, a.engine, log)
        print(plan.text_of(words) + f"\n\nСлова: {store}")
    elif a.cmd == "check":
        r = check.check(a.file, a.source)
        report(r)
        return 0 if r["ok"] else 2
    elif a.cmd == "frames":
        out, times = check.frames(a.file, a.count, None, a.start, a.end)
        print(f"{out}\nСекунды: {', '.join(map(str, times))}")
    elif a.cmd == "probe":
        show(media.probe(a.file))
    elif a.cmd == "edl":
        print(render.edl(plan.check(media.read_json(a.plan)), render.edl_name(a.plan)))
    elif a.cmd == "tools":
        if a.action == "list":
            for k, t in tools.TOOLS.items():
                print(f"{k:16} {t['does']}\n{'':16} github.com/{t['repo']} · {t['license']} · нужно: {t['needs']}")
            return 0
        names = list(tools.TOOLS) if a.all else a.names
        if not names:
            raise media.UserError("укажите имя инструмента или --all. Список: pirozhochek tools list")
        failed = tools.install(names, a.who, a.dry_run)
        for x in failed:
            print("✗ " + x, file=sys.stderr)
        return 1 if failed else 0
    elif a.cmd == "connect":
        for c in tools.connect_commands(a.target, tools.agents(a.who)):
            print(" ".join(c))
            if not a.dry_run:
                tools.execute(c)
        if a.target == "higgsfield":
            print("Теперь войдите в Higgsfield: в Claude Code команда /mcp, для Codex codex mcp login higgsfield")
    return 0


def main(argv=None):
    for s in (sys.stdout, sys.stderr):  # Windows по умолчанию не умеет печатать кириллицу и галочки
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    a = parser().parse_args(argv)
    try:
        return run(a) or 0
    except media.UserError as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
