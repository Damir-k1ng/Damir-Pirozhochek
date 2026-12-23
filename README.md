# Damir & Pirozhochek 🥟🎬

[![Установок](https://img.shields.io/github/downloads/Damir-k1ng/Damir-Pirozhochek/total?label=%D1%83%D1%81%D1%82%D0%B0%D0%BD%D0%BE%D0%B2%D0%BE%D0%BA&color=D53A9D)](#счётчик-установок)
[![Проверка](https://github.com/Damir-k1ng/Damir-Pirozhochek/actions/workflows/ci.yml/badge.svg)](https://github.com/Damir-k1ng/Damir-Pirozhochek/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**Open-source скилл для Claude: как создавать и монтировать реалистичные фильмы и Reels с помощью нейросетей.** Автор: Damir Kabdulla.

Скилл `ai-film-production` превращает Claude в ассистента-режиссёра и монтажёра. Он ведёт проект по семи этапам: от идеи сцены до финального экспорта, и следит, чтобы герои, локации и свет не «плыли» между дублями.

![Кадры учебного ролика из шаблона: заголовок, рукописный призыв, финальный экран](docs/demo.jpg)

## Установка

**Claude Code**, одной командой в сессии:

```
/plugin install ai-film-production --marketplace Damir-k1ng/Damir-Pirozhochek
```

**claude.ai:** скачайте [ai-film-production-skill.zip](https://github.com/Damir-k1ng/Damir-Pirozhochek/releases/latest/download/ai-film-production-skill.zip) и загрузите его в разделе Skills.

Вместе со скиллом ставятся скрипты, шаблон, шрифты и фильтры. Для монтажа нужны Python 3 и [ffmpeg](https://ffmpeg.org/download.html), для анимированного шаблона ещё Node.js, для `adapt-lut.py` нужен numpy.

После этого просто попросите: «Давай снимем сцену…» или «Смонтируй эти дубли по скиллу».

## Попробовать за минуту

```bash
git clone https://github.com/Damir-k1ng/Damir-Pirozhochek && cd Damir-Pirozhochek
python3 skills/ai-film-production/scripts/assemble.py --demo
```

Команда сама создаст учебные клипы и соберёт `demo/demo.mp4`. Свои файлы не нужны. Анимированный вариант:

```bash
cd skills/ai-film-production/templates/remotion-reels
npm install && npm run demo && npm run render
```

## Что внутри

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

Плюс готовые шаблоны: список планов, лист непрерывности, бриф для промпта и разбор сцены по планам.

## Готовые сборщики

Всё лежит в [`skills/ai-film-production`](skills/ai-film-production):

| Папка | Что это |
|---|---|
| [`scripts/assemble.py`](skills/ai-film-production/scripts/assemble.py) | Сборка ролика по [`shots.json`](skills/ai-film-production/scripts/shots.example.json) одной командой ffmpeg: нарезка, скорость, punch-in, вспышки, титры по таймкодам с переносом строк, музыка с ducking, LUT, −14 LUFS, стоп-кадры стыков |
| [`templates/remotion-reels`](skills/ai-film-production/templates/remotion-reels) | Шаблон рекламного Reels на Remotion: анимированные титры, коллаж-стикеры, CTA, пэкшот |
| [`scripts/make-cta.sh`](skills/ai-film-production/scripts/make-cta.sh) | Плашка «Подписаться» → «Вы подписаны» с вашим никнеймом, ширина под длину ника |
| [`assets/fonts`](skills/ai-film-production/assets/fonts) | 11 открытых шрифтов с кириллицей для титров (OFL), по умолчанию Montserrat ExtraBold |
| [`assets/luts`](skills/ai-film-production/assets/luts) | Цветовые фильтры `.cube`: reels-clean, teal-orange, warm-film, и `scripts/adapt-lut.py` для смягчения чужих LUT под обычное видео |
| [`docs/greenscreen-cta.md`](docs/greenscreen-cta.md) | Как наложить анимированную плашку «Подписаться» на хромакее |

## Каталог видео-скиллов

Десять открытых проектов, с которыми работает скилл: HyperFrames, OpenMontage, Video Use, Lemo-Opuscar, Video Shotcraft, Brag, AutoClip, OpenMotion, Rea Video и FFmpeg Skill. Что каждый делает, лицензии и какой брать под задачу: [`docs/video-skills.md`](docs/video-skills.md). Поставить все сразу: `bash scripts/install-video-skills.sh`.

## Инструменты

- Генерация изображений и видео: Higgsfield (Soul Cinema, Seedream, Seedance и др.). Модели и цены меняются, скилл просит проверять их перед работой.
- Монтаж: ffmpeg, любой NLE.
- Превиз: Blender.

## Счётчик установок

Число вверху страницы показывает, сколько раз скачали архивы скилла из релизов. Сюда входят установки, обновления и повторные скачивания, а клонирование через `git` не входит. Считает сам GitHub: **скилл ничего не отправляет с вашего компьютера.**

## Автор и подпись в роликах

**Damir Kabdulla** и Pirozhochek.

Сборщики записывают в свойства готового файла (поле comment) строку «Made with ai-film-production by Damir Kabdulla». На картинке её нет, личных данных в ней тоже нет. Отключить: `"credit": false` в `shots.json` или убрать `--metadata=...` в `package.json` шаблона.

По лицензии MIT при копировании и переделке проекта нужно сохранять файл [LICENSE](LICENSE) с именем автора.

## Благодарности

Основа скилла: материалы открытого мастер-класса Higgsfield по созданию ИИ-фильмов.

## Вклад

Issues и pull requests приветствуются: новые приёмы, шаблоны, переводы, примеры сцен. Проверки: `python3 -m unittest discover -s tests` (нужны numpy и pyyaml). Чтобы выпустить новую версию, поднимите `version` в `.claude-plugin/plugin.json`: после слияния в `main` релиз соберётся сам.

Если скилл помог, поставьте ⭐

## Лицензия

Код и тексты: [MIT](LICENSE). Шрифты: SIL OFL, тексты лежат рядом с файлами. Remotion ставится отдельно и имеет [свою лицензию](https://www.remotion.dev/docs/license/pricing): он бесплатен для частных лиц, некоммерческих организаций и компаний до 3 сотрудников, остальным нужна платная.
