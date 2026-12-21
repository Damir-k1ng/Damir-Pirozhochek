# Фильтры (LUT .cube, 33³)

Собраны нами, лицензия MIT, как у всего репозитория. Сравнение на кадре: `compare.jpg`.

| Фильтр | Что делает |
|---|---|
| `reels-clean.cube` | Убирает фиолетовый и синий отлив сцены, кожа теплее, лёгкий контраст и насыщенность. По умолчанию для выступлений и UGC |
| `teal-orange.cube` | Тени уходят в бирюзу, света в тёплый, контраст сильнее. Кинематографичный вид |
| `warm-film.cube` | Приподнятые тени, тёплый тон, мягкий контраст, приглушённый цвет. Плёночный вид |

```bash
color.py in.mp4 --lut assets/luts/reels-clean.cube --lut-strength 0.8   # ffmpeg-skill
ffmpeg -i in.mp4 -vf lut3d=assets/luts/reels-clean.cube out.mp4          # чистый ffmpeg
"lut": "assets/luts/reels-clean.cube"                                    # assemble.py
```
