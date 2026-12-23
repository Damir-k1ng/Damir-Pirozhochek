# Выступление в Reels, версия 2

Конвейер: наш `assemble.py` + [ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill).

1. `cut.py src.mp4 --start 0 --end 31.79 -o talk.mp4`: отрезать мусор в конце.
2. `python3 skills/ai-film-production/scripts/assemble.py examples/talk-to-reels-v2.square.json`: квадрат 592×592 вокруг спикера (в 1,8 раза резче, чем узкий кроп 9:16), паузы вырезаны, punch-in 1.18 на каждом втором плане.
3. `fit.py square.mp4 --aspect 9:16 --width 1080 --fit blur`: вертикаль с размытым фоном.
3а. `color.py vert.mp4 --lut skills/ai-film-production/assets/luts/reels-clean.cube`: убрать фиолетовый отлив сцены.
4. `graphics.py --template hook --title "..." --duration 2.5`, затем `--template progress`.
5. Распознать речь: `pip install faster-whisper`, модель `medium`, `language="ru"`, `word_timestamps=True` (звук подать массивом 16 кГц через ffmpeg). Нужны хосты huggingface.co, us.aws.cdn.hf.co, cdn-lfs.hf.co и `HF_HUB_DISABLE_XET=1`. Из слов собрать SRT по 3 слова (`talk-to-reels-v3.subs.srt`), явные ошибки распознавания поправить вручную.
   `caption.py h2.mp4 --srt subs.srt --platform reels --bold --animate pop --karaoke --karaoke-style word --highlight-color FFE14D --upcoming-color FFFFFF --max-lines 2 --karaoke-scale 106 --font-size 11 --fit-size off --fonts-dir skills/ai-film-production/assets/fonts --font "Montserrat ExtraBold"`; хук: `graphics.py --font-file skills/ai-film-production/assets/fonts/MontserratExtraBold.ttf`. `--font-size` задаётся в пунктах для высоты 288p: 11 даёт около 73 px на 1920, а 64 уже ломает слова по буквам.
6. `loudness.py -I -14`, `check.py --platform instagram`, `look.py --tiles 3x2`.
