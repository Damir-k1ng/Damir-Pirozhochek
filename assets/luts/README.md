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

## Чужой LUT слишком жёсткий

Многие LUT сделаны под Log-съёмку: на обычном видео кожа краснеет, а тени уходят в чёрное. `scripts/adapt-lut.py` смягчает такой LUT и сохраняет его характер:

```bash
python3 scripts/adapt-lut.py their.cube their-rec709.cube                     # тёплые LUT
python3 scripts/adapt-lut.py their.cube their-rec709.cube --skin 1 --skin-width 55 --skin-shift 0.12 --chroma 0.8   # если кожа всё ещё красная
```
