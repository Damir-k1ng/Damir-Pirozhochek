# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Внешние проекты, с которыми дружит Pirozhochek. Их код мы не копируем: ставим из репозиториев авторов."""
import os
import shutil
import subprocess
import sys

from .media import HOME, UserError

HIGGSFIELD_URL = "https://mcp.higgsfield.ai/mcp"
ENTRY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "__main__.py")
AGENTS = {"claude": "claude-code", "codex": "codex"}

# kind: skills — через npx skills, clone — git + uv, python — отдельная программа, plugin — плагин агента
TOOLS = {
    "hyperframes": {"title": "HyperFrames", "repo": "heygen-com/hyperframes", "license": "Apache-2.0", "kind": "skills",
                    "does": "графика и ролики из HTML", "needs": "Node.js 22+"},
    "remotion": {"title": "Remotion Skills", "repo": "remotion-dev/skills", "license": "лицензия Remotion", "kind": "skills",
                 "does": "ролики на React", "needs": "Node.js; компаниям от 4 человек нужна платная лицензия Remotion"},
    "video-use": {"title": "video-use", "repo": "browser-use/video-use", "license": "MIT", "kind": "clone",
                  "does": "монтаж по расшифровке, вырезает оговорки", "needs": "uv и платный ключ ElevenLabs"},
    "auto-editor": {"title": "auto-editor", "repo": "WyattBlue/auto-editor", "license": "Unlicense", "kind": "python",
                    "does": "вырезает тишину и неподвижные места, экспорт в монтажные программы", "needs": "uv"},
    "video-shotcraft": {"title": "video-shotcraft", "repo": "Vincentwei1021/video-shotcraft", "license": "Apache-2.0",
                        "kind": "skills", "does": "промо и раскадровка", "needs": "Node.js"},
    "whisperx": {"title": "WhisperX", "repo": "m-bain/whisperX", "license": "BSD-2-Clause", "kind": "python",
                 "does": "субтитры с точным временем каждого слова", "needs": "uv и несколько гигабайт места"},
    "autoclip": {"title": "AutoClip", "repo": "zhouxiaoka/autoclip", "license": "MIT", "kind": "skills",
                 "does": "нарезает Shorts из длинных роликов", "needs": "uv и ключ языковой модели"},
    "ffmpeg-skill": {"title": "FFmpeg Skill", "repo": "kajisho5/ffmpeg-skill", "license": "MIT", "kind": "skills",
                     "does": "техническая рутина ffmpeg", "needs": "ffmpeg", "skill": "ffmpeg-skill"},
    "davinci": {"title": "DaVinci Resolve MCP", "repo": "samuelgursky/davinci-resolve-mcp", "license": "MIT", "kind": "plugin",
                "plugin": "davinci-resolve-mcp@davinci-resolve-mcp", "does": "управляет DaVinci Resolve",
                "needs": "DaVinci Resolve Studio 18.5+ (платная), в бесплатной версии возможности ограничены"},
}


def agents(which="auto"):
    """Для кого ставим: claude, codex, both или те, что найдены на компьютере."""
    if which in AGENTS:
        return [which]
    if which == "both":
        return list(AGENTS)
    found = [a for a in AGENTS if shutil.which(a)]
    if not found:
        raise UserError("не нашёл ни Claude Code, ни Codex. Установите один из них или укажите --for claude / --for codex")
    return found


def commands(name, who):
    """Команды установки. Их видно до запуска: pirozhochek tools install имя --dry-run"""
    t = TOOLS.get(name)
    if not t:
        raise UserError(f"не знаю инструмент «{name}». Есть: {', '.join(TOOLS)}")
    url = f"https://github.com/{t['repo']}"
    if t["kind"] == "skills":
        return [["npx", "-y", "skills", "add", t["repo"], "--global", "--yes", "--skill", t.get("skill", "*"),
                 *[x for a in who for x in ("--agent", AGENTS[a])]]]
    if t["kind"] == "python":
        extra = ["--python", "3.12"] if name == "whisperx" else []
        return [["uv", "tool", "install", "--upgrade", *extra, name]]
    if t["kind"] == "clone":
        d = os.path.join(HOME, "tools", name)
        first = ["git", "-C", d, "pull", "--ff-only"] if os.path.isdir(d) else ["git", "clone", "--depth", "1", url, d]
        return [first, ["uv", "sync", "--directory", d]]
    return [c for a in who for c in ([a, "plugin", "marketplace", "add", t["repo"]],
                                     [a, "plugin", "install" if a == "claude" else "add", t["plugin"]])]


def execute(args):
    exe = shutil.which(args[0])
    if not exe:
        hint = {"npx": "Node.js: https://nodejs.org", "uv": "uv: https://docs.astral.sh/uv/", "git": "git: https://git-scm.com"}
        raise UserError(f"не найдена программа {args[0]}. Установите {hint.get(args[0], args[0])}")
    if subprocess.run([exe, *args[1:]], stdin=subprocess.DEVNULL).returncode:
        raise UserError("команда не удалась: " + " ".join(args))


def link_skill(name, who):
    src = os.path.join(HOME, "tools", name)
    for a in who:
        dst = os.path.join(os.path.expanduser("~"), "." + a, "skills", name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.lexists(dst):
            continue
        try:
            os.symlink(src, dst, target_is_directory=True)
        except OSError:  # Windows без прав на ссылки
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", ".venv"))


def install(names, which="auto", dry=False, log=print):
    """Ставит инструменты по очереди. Сбой одного не мешает остальным. Возвращает список ошибок."""
    failed = []
    for name in names:
        t = TOOLS.get(name) or commands(name, [])
        who = agents(which) if t["kind"] != "python" else []
        steps = commands(name, who)
        log(f"\n{t['title']} · {t['license']} · нужно: {t['needs']}")
        for c in steps:
            log("  " + " ".join(c))
        if dry:
            continue
        try:
            for c in steps:
                execute(c)
            if t["kind"] == "clone":
                link_skill(name, who)
        except UserError as e:
            failed.append(f"{t['title']}: {e}")
    return failed


def connect_commands(target, who):
    """Команды, которые подключают MCP-сервер к Claude Code и Codex."""
    if target == "higgsfield":
        return [["claude", "mcp", "add", "--scope", "user", "--transport", "http", "higgsfield", HIGGSFIELD_URL] if a == "claude"
                else ["codex", "mcp", "add", "higgsfield", "--url", HIGGSFIELD_URL] for a in who]
    server = [sys.executable, ENTRY, "mcp"]
    return [["claude", "mcp", "add", "--scope", "user", "pirozhochek", "--", *server] if a == "claude"
            else ["codex", "mcp", "add", "pirozhochek", "--", *server] for a in who]
