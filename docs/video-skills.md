# Каталог видео-скиллов

Одиннадцать открытых проектов, которые дополняют `ai-film-production`. Мы не копируем их код в репозиторий: у каждого своя лицензия, а OpenMontage распространяется под AGPL-3.0. Здесь ссылки, назначение и маршрутизация. Поставить их локально можно одной командой: `bash scripts/install-video-skills.sh` (клонирует в `vendor/`, папка не коммитится).

Девять инструментов, которые ставятся прямо из программы (`pirozhochek tools install имя`), перечислены в [README](../README.md#внешние-инструменты).

| # | Проект | Что делает | Лицензия | Установка |
|---|---|---|---|---|
| 1 | [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | Монтаж из исходников: HTML-композиции, титры, графика, рендер в MP4 | Apache-2.0 | `npx skills add heygen-com/hyperframes` |
| 2 | [OpenMontageInc/OpenMontage](https://github.com/OpenMontageInc/OpenMontage) | Видео из текстового промпта: сценарий, планы, сборка | AGPL-3.0, только ссылка | `git clone` |
| 3 | [browser-use/video-use](https://github.com/browser-use/video-use) | Вырезает слова-паразиты и паузы по транскрипту | MIT, нужен ключ ElevenLabs | `git clone` + `uv sync` |
| 4 | [lemomo-ai/lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) | 99 киностилей для генерации и грейда | код MIT, тексты CC BY-NC 4.0 (только некоммерческое использование) | `git clone` |
| 5 | [Vincentwei1021/video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | Промо-ролики продукта на Remotion | Apache-2.0 | `git clone` |
| 6 | [latent-spaces/brag](https://github.com/latent-spaces/brag) | Лонч-видео продукта | MIT | `git clone` |
| 7 | [zhouxiaoka/autoclip](https://github.com/zhouxiaoka/autoclip) | Нарезка длинного видео на клипы 9:16, трекинг спикера, субтитры | MIT | `npx skills add zhouxiaoka/autoclip` |
| 8 | [nexu-io/openmotion](https://github.com/nexu-io/openmotion) | Моушн-графика: плашки, счётчики, анимированный текст | Apache-2.0 | `git clone` |
| 9 | [JuneYaooo/rea-video](https://github.com/JuneYaooo/rea-video) | Покадровый разбор референса: планы, монтаж, ритм | Apache-2.0 | `git clone` |
| 10 | [kajisho5/ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) | 41 инструмент FFmpeg: тишина, 9:16, субтитры с караоке, громкость, проверка под платформу | MIT, без ключей | `npx ffmpeg-skill setup` |
| 11 | [synvia-corp/Open-Higgsfield](https://github.com/synvia-corp/Open-Higgsfield) | Веб-студия генерации: больше 240 моделей картинок, видео, голоса и музыки в одном окне | MIT, нужен платный ключ VideoRouter, OpenRouter или Vercel | см. ниже |

## Какой инструмент брать

| Задача | Инструмент |
|---|---|
| Разобрать образец по кадрам | rea-video, затем раздел «Формат: рекламный Reels» в SKILL.md |
| Выступление или подкаст в Reels | autoclip (выбор фрагментов, 9:16 со спикером), затем ffmpeg-skill |
| Убрать паузы, поставить титры, собрать 9:16 | наш `pirozhochek reel` |
| Убрать «эээ» по словам | video-use |
| Плашки, счётчики, моушн | openmotion или hyperframes |
| Финальная сборка по сценарию | наш `assemble.py` или `remotion-reels` из `skills/ai-film-production` |
| Промо или лонч продукта | video-shotcraft, brag |
| Ролик целиком из промпта | OpenMontage + генерации по SKILL.md |
| Генерация разными моделями с оплатой по своему ключу | Open-Higgsfield, затем монтаж в `pirozhochek` |
| Стиль и цвет | lemo-opuscar как библиотека референсов, LUT через assemble.py |
| Проверка под Instagram/TikTok | ffmpeg-skill `check.py --platform` |

## Open-Higgsfield рядом с Pirozhochek

Он создаёт картинки, видео и голос, Pirozhochek монтирует. С компанией Higgsfield проект не связан. Установите и запустите его по [инструкции авторов](https://github.com/synvia-corp/Open-Higgsfield#command-line-and-mcp-for-developers-and-ai-assistants), затем подключите к агенту:

```bash
claude mcp add open-higgsfield -- python3 /полный/путь/Open-Higgsfield/oh.py mcp
```

- Каждая генерация списывает деньги с вашего ключа. Предел одного запуска задаёт переменная `OH_MAX_COST_USD`, по умолчанию 5 долларов.
- Приложение должно быть запущено, пока работает агент. Файлы и промпты уходят в выбранный сервис.
- Замену лица и копию голоса делайте только с согласия человека.

Лицензии проверены 23.12.2026, Open-Higgsfield 24.12.2026. Права на каждый проект принадлежат его авторам.
