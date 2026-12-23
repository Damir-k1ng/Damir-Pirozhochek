# Шрифты для Reels

Одиннадцать открытых шрифтов с кириллицей из [google/fonts](https://github.com/google/fonts). Все под SIL Open Font License 1.1, текст лицензии лежит рядом с каждым файлом (`*.OFL.txt`). Здесь статичные начертания ExtraBold (у Oswald Bold, у Pacifico и Russo One единственное), вырезанные из вариативных файлов, потому что libass и drawtext берут вариативный шрифт в начертании Regular.

| Шрифт | Файл | Для чего |
|---|---|---|
| **Montserrat ExtraBold** | `MontserratExtraBold.ttf` | Главный выбор: субтитры и хук, классика Reels |
| TikTok Sans ExtraBold | `TikTokSansExtraBold.ttf` | Нативный вид TikTok и Reels |
| Unbounded ExtraBold | `UnboundedExtraBold.ttf` | Широкие крупные заголовки в 1–3 слова |
| Inter ExtraBold | `InterExtraBold.ttf` | Нейтральные плашки и интерфейсный вид |
| Rubik ExtraBold | `RubikExtraBold.ttf` | Мягкий, дружелюбный UGC |
| Manrope ExtraBold | `ManropeExtraBold.ttf` | Технологичные продукты |
| Oswald Bold | `OswaldBold.ttf` | Узкий: длинные слова, цифры, счётчики |
| Russo One | `RussoOne.ttf` | Спорт, игры, геймерский стиль |
| Golos Text ExtraBold | `GolosTextExtraBold.ttf` | Хорошо читается на кириллице, мелкий текст |
| Pacifico | `Pacifico.ttf` | Рукописный акцент и призыв в конце ролика |
| Onest ExtraBold | `OnestExtraBold.ttf` | Современный гротеск для брендов |

У Bebas Neue и Anton в Google Fonts нет кириллицы, поэтому их здесь нет.

```bash
# ffmpeg-skill
caption.py in.mp4 --srt subs.srt --fonts-dir assets/fonts --font "Montserrat ExtraBold" --font-size 11 --fit-size off ...
graphics.py in.mp4 --template hook --font-file assets/fonts/MontserratExtraBold.ttf ...
# assemble.py
"font": "assets/fonts/MontserratExtraBold.ttf"
```

С Montserrat в ffmpeg-skill ставь `--font-size 11` (около 73 px на высоте 1920): при 11.5 и больше длинные слова вроде «организовываться» разрываются на две реплики. Образцы: `specimen.jpg`.
