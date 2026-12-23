# Шаблон Remotion: рекламный Reels

Вертикальный ролик 1080×1920, 30 fps по формату UGC «говорящая голова»: говорящие планы и вставки, punch-in, пословные титры, рукописный неоновый CTA, коллаж-стикеры в хуке и финале, белая вспышка на стыке, пэкшот с кольцом-логотипом, музыка с приглушением под голос.

## Запуск
```bash
npm install
npm run demo              # учебные клипы и музыка в public/, чтобы попробовать сразу
# или положите в public/ свои aroll.mp4, broll1.mp4, broll2.mp4, music.mp3
npm run studio            # предпросмотр в браузере
npm run render            # out/reels.mp4 по reels.json
npm run still             # один кадр для проверки
```
Если Chrome уже стоит в системе: `npx remotion render Reels out/reels.mp4 --props=./reels.json --browser-executable=/usr/bin/google-chrome`.

## reels.json
| Поле | Что задаёт |
|---|---|
| `shots[]` | `src` (файл в public/), `from` (секунда исходника), `duration`, `kind` (`a` голос / `b` вставка), `punch` (1.2 = на 20 % крупнее), `speed`, `muted` |
| `captions[]` | `text`, `start`, `end`, `style` (`caps` / `script`), `y` (0..1), `size`, `byWord` |
| `flashes[]` | секунды белых вспышек |
| `music` | `src`, `volume`, `duck` (глушить под говорящими планами) |
| `collage` | `hookEnd`, `outroStart`: где показывать стикеры |
| `accent` | цвет неона |
| `endCard` | `brand`, `line`, `seconds` |

Длительность композиции считается сама: сумма планов + пэкшот. Шрифты берутся из `assets/fonts`: Montserrat ExtraBold для титров, Pacifico для рукописных.

Команда `npm run render` записывает в свойства файла (поле comment), что ролик собран этим скиллом. Чтобы убрать, удалите `--metadata=...` из `package.json`.

**Лицензия Remotion.** Наш шаблон под MIT, но сам Remotion бесплатен для частных лиц, некоммерческих организаций и компаний до 3 сотрудников. Остальным нужна [лицензия Remotion](https://www.remotion.dev/docs/license/pricing).

## Плашка «Подписаться» со своим никнеймом

Композиция `FollowCta` рисует плашку: аватар в градиентном кольце, `@никнейм`, кнопка «Подписаться», по которой кликает курсор, и она меняется на «Вы подписаны». Ширина плашки подстраивается под длину никнейма, длинные ники набираются мельче. Логотипа соцсети нет, потому что это товарный знак.

**Введите свой никнейм** одним из способов:

```bash
bash scripts/make-cta.sh ваш.никнейм            # из папки скилла, спросит ник, если не указан
```

или в `cta.json` замените `your.nickname` на свой и запустите `npm run fonts && npm run cta`.

Поля `cta.json`: `username` (обязательно), `name` (подпись справа от кнопки, по умолчанию «Instagram»), `avatar` (картинка в `public/`), `followText`, `followingText`, `accent` (цвет кнопки), `seconds`, `clickAt`, `scale`.

Результат: `out/follow-cta.mov` с прозрачным фоном 1080×480, кладётся поверх любого ролика. Внутри Remotion-ролика можно добавить в `reels.json` поле `"followCta": {"username": "ваш.никнейм", "start": 20, "y": 0.16}`.
