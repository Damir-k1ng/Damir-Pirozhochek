# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Отдельный процесс для faster-whisper: python speech_worker.py звук.f32 слова.json модель язык"""
import json
import sys

import numpy as np
from faster_whisper import WhisperModel


def main(raw, out, name, lang):
    audio = np.fromfile(raw, np.float32)
    model = WhisperModel(name, device="auto", compute_type="int8")
    segments, _ = model.transcribe(audio, language=None if lang == "auto" else lang, word_timestamps=True,
                                   vad_filter=True, condition_on_previous_text=False)
    words = []
    for n, s in enumerate(segments):
        for w in s.words:
            if words and words[-1]["s"] == n and w.word[:1] == "-":  # «какой» + «-то» это одно слово
                words[-1].update(t=words[-1]["t"] + w.word.strip(), b=float(w.end))
            elif w.word.strip():
                words.append({"t": w.word.strip(), "a": float(w.start), "b": float(w.end), "s": n})
    with open(out, "w", encoding="utf-8") as f:
        json.dump(words, f, ensure_ascii=False)


if __name__ == "__main__":
    main(*sys.argv[1:])
