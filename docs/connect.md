# Подключение к Claude Code, Codex и Higgsfield

Перед началом нужны [ffmpeg](https://ffmpeg.org/download.html) и Python 3.9+. После установки один раз выполните `pirozhochek setup`: она поставит распознавание речи в отдельную папку `~/.pirozhochek`.

## Claude Code

Плагин ставит два скилла и MCP-сервер вместе:

```
/plugin install pirozhochek --marketplace Damir-k1ng/Pirozhochek
```

## Codex

```bash
codex plugin marketplace add Damir-k1ng/Pirozhochek
codex plugin add pirozhochek@pirozhochek
```

## Любой другой агент с поддержкой MCP

Склонируйте репозиторий и укажите в настройках агента:

```json
{
  "mcpServers": {
    "pirozhochek": {
      "command": "python3",
      "args": ["/полный/путь/Pirozhochek/pirozhochek/__main__.py", "mcp"]
    }
  }
}
```

На Windows вместо `python3` обычно нужен `python`. Из клона то же самое для Claude Code и Codex сделает команда `bin/pirozhochek connect` (на Windows `python -m pirozhochek connect`).

## Higgsfield

MCP-серверы не соединяются друг с другом. Оба подключаются к одному агенту, и он передаёт файлы между ними: просит Higgsfield создать клип, скачивает его и отдаёт Pirozhochek на монтаж.

```bash
pirozhochek connect higgsfield
```

Команда добавит официальный сервер `https://mcp.higgsfield.ai/mcp`. Потом войдите в свой аккаунт: в Claude Code команда `/mcp`, в Codex `codex mcp login higgsfield`. Генерация расходует ваши кредиты Higgsfield.

Пример запроса: «Сгенерируй в Higgsfield перебивку с ночным городом на 5 секунд, покажи цену до запуска, потом вставь её в ролик после фразы про переезд».

## Что умеет сервер

| Инструмент | Что делает |
|---|---|
| `doctor` | Проверяет, что всё установлено |
| `probe`, `frames` | Сведения о файле и лист стоп-кадров |
| `transcribe` | Речь с временем каждого слова |
| `plan_reel` | План монтажа: без пауз, с титрами, из видео и фото, с озвучкой и логотипом |
| `plan_shorts` | Планы нескольких роликов из одного длинного видео |
| `render_reel` | Готовый ролик или несколько роликов: 9:16, 4:5, 1:1, 16:9 |
| `check_video` | Проверка формата, громкости, чёрных кадров и цвета кожи |
| `export_edl` | Склейки для DaVinci Resolve и Premiere |
| `external_tools` | Внешние инструменты и команды их установки |
| `job_status` | Готовность долгой задачи |

Сервер работает на вашем компьютере, видео и речь никуда не отправляет. Интернет нужен для установки и загрузки модели распознавания. Внешние инструменты работают по своим правилам: например, video-use отправляет звук в ElevenLabs.
