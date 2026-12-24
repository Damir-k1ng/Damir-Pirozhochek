# Pirozhochek 🥟🎬

[![Установок](https://img.shields.io/github/downloads/Damir-k1ng/Pirozhochek/total?label=%D1%83%D1%81%D1%82%D0%B0%D0%BD%D0%BE%D0%B2%D0%BE%D0%BA&color=D53A9D)](#счётчик-установок)
[![Проверка](https://github.com/Damir-k1ng/Pirozhochek/actions/workflows/ci.yml/badge.svg)](https://github.com/Damir-k1ng/Pirozhochek/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**Монтажная программа для Claude Code и Codex: положили видео в папку, написали обычным языком, что собрать, получили готовый Reels.** Автор: Damir Kabdulla.

![Кадры учебного ролика из шаблона: заголовок, рукописный призыв, финальный экран](docs/demo.jpg)

- Вырезает паузы и лишние дубли, звук и картинка не расходятся.
- Ставит титры по словам с подсветкой, понимает русский и другие языки.
- Сама находит говорящего, убирает чёрные поля и показывает человека крупно.
- Нарезает длинное видео на Shorts: моменты выбирает ваш агент, отдельный ключ не нужен.
- Собирает рассказ из фото и видео с озвучкой: фото движутся, титры ставятся по голосу.
- Делает кадр 9:16, 4:5, 1:1 или 16:9, добавляет переходы, логотип, заголовок, призыв, музыку и цвет, выравнивает громкость до −14 LUFS.
- Проверяет готовый файл перед публикацией.
- Работает на вашем компьютере, без ключей и подписок. Видео никуда не отправляется.

## In English

**Pirozhochek is an open-source AI video editor for Claude Code and Codex.** Put raw footage in a folder, tell the agent what you want in plain language, and get a finished Reel, Short or TikTok: silence removed, word-by-word subtitles, 9:16 framing, title, music and loudness set. It also cuts long videos into Shorts and turns photos with a voice-over into a captioned story. It runs on your computer and needs no API keys. It also includes an MCP server and `ai-film-production`, a skill for making realistic AI films.

You need Python 3.9+ and [ffmpeg](https://ffmpeg.org/download.html). In Claude Code:

```
/plugin install pirozhochek --marketplace Damir-k1ng/Pirozhochek
```

In Codex: `codex plugin marketplace add Damir-k1ng/Pirozhochek`, then `codex plugin add pirozhochek@pirozhochek`. Program messages and the skills are in Russian; for speech in another language, name it in your request.

## Как начать

**1. Установите [Claude Code](https://code.claude.com/docs/en/setup) или [Codex](https://developers.openai.com/codex), [ffmpeg](https://ffmpeg.org/download.html) и Python 3.9+.**

**2. Поставьте Pirozhochek.** В Claude Code:

```
/plugin install pirozhochek --marketplace Damir-k1ng/Pirozhochek
```

В Codex:

```bash
codex plugin marketplace add Damir-k1ng/Pirozhochek
codex plugin add pirozhochek@pirozhochek
```

**3. Положите видео в папку, откройте в ней агента и напишите, что нужно:**

> Смонтируй Reels из видео в этой папке: убери паузы и оговорки, поставь титры, в начале заголовок, в конце призыв подписаться на @ник.

Ещё можно так:

> Нарежь этот подкаст на 5 Shorts с самыми сильными мыслями.

> Собери рассказ из фото в этой папке под озвучку voice.m4a, логотип logo.png.

При первом запуске агент предложит установить распознавание речи (около 300 МБ и модель на 1,6 ГБ). Другие агенты, Windows и связка с Higgsfield: [docs/connect.md](docs/connect.md).

## Без агента, из терминала

```bash
git clone https://github.com/Damir-k1ng/Pirozhochek && cd Pirozhochek
bin/pirozhochek setup               # один раз
bin/pirozhochek reel видео.mp4 --title "Заголовок" --cta "Подпишись @ник"
```

На Windows вместо `bin/pirozhochek` пишите `python -m pirozhochek`. Чтобы команда работала из любой папки: `uv tool install git+https://github.com/Damir-k1ng/Pirozhochek`.

Результат появится в папке `montage` рядом с видео: ролик, субтитры `.srt` и план монтажа, который можно поправить и собрать заново командой `render`. Исходники не меняются.

| Команда | Что делает |
|---|---|
| `reel` | Всё сразу: паузы, титры, 9:16, громкость, проверка |
| `shorts` | Несколько роликов из длинного видео |
| `plan`, `render` | То же в два шага, между ними можно править план |
| `transcribe` | Текст речи с секундами |
| `check`, `frames`, `probe` | Проверка ролика, стоп-кадры, сведения о файле |
| `edl` | Склейки для DaVinci Resolve и Premiere |
| `editor` | Видеоредактор с шаблонами в браузере |
| `tools` | Список и установка внешних инструментов |
| `connect` | Подключение к Claude Code, Codex и Higgsfield |
| `doctor` | Что установлено и чего не хватает |

Все настройки: `bin/pirozhochek reel --help`.

## Видеоредактор с шаблонами

![Редактор Pirozhochek: шаблоны слева, ролик в центре, дорожки внизу](docs/editor.jpg)

```bash
bin/pirozhochek editor
```

Откроется редактор в браузере. Выберите шаблон, загрузите сразу все фото и видео: программа найдёт в них лучшие моменты, расставит по ритму и соберёт ролик. Дальше правьте каждый клип, титр, фильтр и эффект на дорожках и сохраняйте MP4. Файлы остаются на вашем компьютере. Подробнее: [docs/editor.md](docs/editor.md).

## Внешние инструменты

Они расширяют Pirozhochek, но для обычного монтажа не нужны. Каждый ставится одной командой из репозитория своего автора: `bin/pirozhochek tools install имя`. Посмотреть команды без установки: добавьте `--dry-run`. Поставить все: `--all`.

| Имя | Проект | Что делает | Что нужно |
|---|---|---|---|
| `hyperframes` | [HyperFrames](https://github.com/heygen-com/hyperframes) | Графика и ролики из HTML | Node.js 22+ |
| `remotion` | [Remotion Skills](https://github.com/remotion-dev/skills) | Ролики на React | Компаниям от 4 человек нужна платная лицензия |
| `video-use` | [video-use](https://github.com/browser-use/video-use) | Монтаж по расшифровке, вырезает оговорки | Платный ключ ElevenLabs |
| `auto-editor` | [auto-editor](https://github.com/WyattBlue/auto-editor) | Вырезает тишину, выгружает проект в монтажные программы | uv |
| `video-shotcraft` | [video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | Промо и раскадровка | Node.js |
| `whisperx` | [WhisperX](https://github.com/m-bain/whisperX) | Точное время каждого слова | uv, около 7 ГБ места |
| `autoclip` | [AutoClip](https://github.com/zhouxiaoka/autoclip) | Нарезает Shorts и держит в кадре лицо идущего человека | Ключ языковой модели |
| `ffmpeg-skill` | [FFmpeg Skill](https://github.com/kajisho5/ffmpeg-skill) | Техническая рутина ffmpeg | ffmpeg |
| `davinci` | [DaVinci Resolve MCP](https://github.com/samuelgursky/davinci-resolve-mcp) | Управляет DaVinci Resolve из агента | Resolve Studio 18.5+, в бесплатной версии возможности ограничены |

Их код в этом репозитории не лежит, права принадлежат авторам. Ещё проекты и выбор под задачу: [docs/video-skills.md](docs/video-skills.md).

## Скиллы

- [`reels-editor`](skills/reels-editor/SKILL.md): как агенту монтировать готовое видео программой Pirozhochek.
- [`ai-film-production`](skills/ai-film-production/SKILL.md): как снимать реалистичные ИИ-фильмы и рекламные Reels, от сценария до экспорта.

Для claude.ai скачайте [ai-film-production-skill.zip](https://github.com/Damir-k1ng/Pirozhochek/releases/latest/download/ai-film-production-skill.zip) и загрузите в разделе Skills. Сама программа работает только на компьютере.

## Методика ai-film-production

| Этап | О чём |
|---|---|
| 1. Замысел и сценарий | Событие одной фразой, сцена из 3 планов на 30 секунд, разбор на людей, места и реквизит, именование элементов |
| 2. Персонажи | Кастинг на сером фоне, лист персонажа из 3 панелей, состояния героя, смена костюма, голос, видеовизитка |
| 3. Локация и свет | Серый макет, причина у каждого пятна света, ориентиры, образцы материалов, локальная правка маской |
| 4. Список планов | Крупности, 4 поля каждого плана, лимит клипа, бриф для видеопромпта |
| 5. Движение | Карта камеры сверху, мизансцена, 2 служебные секунды, превиз в Blender, механика предметов |
| 6. Проверка дубля | Integrity → Logic → Cinema, 6 признаков «нейросетевого» кадра, таблица «симптом → причина → правка», экономия кредитов |
| 7. Монтаж и сдача | Точки склейки, ритм, общий LUT, 6 стадий завершения, чек-лист перед экспортом |
| Формат: рекламный Reels | Структура UGC-рекламы по секундам, монтаж под бит, пословные титры, punch-in, переходы, CTA и пэкшот, рецепты ffmpeg |

Отдельно: [фразы для камеры и готовые цепочки](skills/ai-film-production/references/camera-and-recipes.md) для товара, еды, недвижимости, одежды и рассказа за кадром.

Плюс готовые шаблоны: список планов, лист непрерывности, бриф для промпта и разбор сцены по планам.

## Сборщики по сценарию

Всё лежит в [`skills/ai-film-production`](skills/ai-film-production):

| Папка | Что это |
|---|---|
| [`scripts/assemble.py`](skills/ai-film-production/scripts/assemble.py) | Сборка ролика по [`shots.json`](skills/ai-film-production/scripts/shots.example.json) одной командой ffmpeg: нарезка, скорость, punch-in, вспышки, титры по таймкодам с переносом строк, музыка с ducking, LUT, −14 LUFS, стоп-кадры стыков |
| [`templates/remotion-reels`](skills/ai-film-production/templates/remotion-reels) | Шаблон рекламного Reels на Remotion: анимированные титры, коллаж-стикеры, CTA, пэкшот |
| [`scripts/make-cta.sh`](skills/ai-film-production/scripts/make-cta.sh) | Плашка «Подписаться» → «Вы подписаны» с вашим никнеймом, ширина под длину ника |
| [`assets/fonts`](skills/ai-film-production/assets/fonts) | 11 открытых шрифтов с кириллицей для титров (OFL), по умолчанию Montserrat ExtraBold |
| [`assets/luts`](skills/ai-film-production/assets/luts) | Цветовые фильтры `.cube`: reels-clean, teal-orange, warm-film, и `scripts/adapt-lut.py` для смягчения чужих LUT под обычное видео |
| [`docs/greenscreen-cta.md`](docs/greenscreen-cta.md) | Как наложить анимированную плашку «Подписаться» на хромакее |

## Счётчик установок

Число вверху страницы показывает, сколько раз скачали архивы из релизов. Сюда входят установки плагина в Claude Code, обновления и повторные скачивания. Установки в Codex и клонирование через `git` не входят. Считает сам GitHub: **программа ничего не отправляет с вашего компьютера.**

## Автор и подпись в роликах

**Damir Kabdulla.**

Программа записывает в свойства готового файла (поле comment) строку «Made with Pirozhochek by Damir Kabdulla». На картинке её нет, личных данных в ней тоже нет. Отключить: `--no-credit` в командах `reel` и `plan`, `"credit": false` в плане или `shots.json`; или убрать `--metadata=...` в `package.json` шаблона.

По лицензии MIT при копировании и переделке проекта нужно сохранять файл [LICENSE](LICENSE) с именем автора.

## Благодарности

Основа скилла: материалы открытого мастер-класса Higgsfield по созданию ИИ-фильмов.

Видеоредактор собран на основе [Timeline Studio](https://github.com/MartinDelophy/ai-video-editor) (MIT, © 2026 MartinDelophy).

Идеи нарезки на Shorts, переходов, рассказа под озвучку и цепочек для генерации подсказаны проектом [Open-Higgsfield](https://github.com/synvia-corp/Open-Higgsfield) (MIT, © 2026 Synvia Corp). Код здесь свой.

## Вклад

Issues и pull requests приветствуются: новые приёмы, шаблоны, переводы, примеры сцен. Проверки: `python3 -m unittest discover -s tests` (нужны numpy и pyyaml). Чтобы выпустить новую версию, поднимите версию в `pirozhochek/__init__.py`, `.claude-plugin/plugin.json` и `.codex-plugin/plugin.json`: после слияния в `main` релиз соберётся сам.

Если скилл помог, поставьте ⭐

## Лицензия

Код и тексты: [MIT](LICENSE). Шрифты: SIL OFL, тексты лежат рядом с файлами. Remotion ставится отдельно и имеет [свою лицензию](https://www.remotion.dev/docs/license/pricing): он бесплатен для частных лиц, некоммерческих организаций и компаний до 3 сотрудников, остальным нужна платная.
