# Выступление в Reels, версия 2

Конвейер: наш `assemble.py` + [ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill).

1. `cut.py src.mp4 --start 0 --end 31.79 -o talk.mp4`: отрезать мусор в конце.
2. `python3 scripts/assemble.py examples/talk-to-reels-v2.square.json`: квадрат 592×592 вокруг спикера (в 1,8 раза резче, чем узкий кроп 9:16), паузы вырезаны, punch-in 1.18 на каждом втором плане.
3. `fit.py square.mp4 --aspect 9:16 --width 1080 --fit blur`: вертикаль с размытым фоном.
4. `graphics.py --template hook --title "..." --duration 2.5`, затем `--template progress`.
5. `caption.py --transcribe --animate pop --karaoke` (нужен Whisper).
6. `loudness.py -I -14`, `check.py --platform instagram`, `look.py --tiles 3x2`.
