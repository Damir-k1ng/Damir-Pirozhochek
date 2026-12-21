# Шаблон Remotion: рекламный Reels

Вертикальный ролик 1080×1920, 30 fps по формату UGC «говорящая голова»: говорящие планы и вставки, punch-in, пословные титры, рукописный неоновый CTA, коллаж-стикеры в хуке и финале, белая вспышка на стыке, пэкшот с кольцом-логотипом, музыка с приглушением под голос.

## Запуск
```bash
npm install
# положите исходники и музыку в public/ (aroll.mp4, broll1.mp4, broll2.mp4, music.mp3)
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

Длительность композиции считается сама: сумма планов + пэкшот.
