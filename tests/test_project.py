"""Проверки сборщика и состава скилла. Запуск: python3 -m unittest discover -s tests"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "ai-film-production")
ASSEMBLE = os.path.join(SKILL, "scripts", "assemble.py")
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import assemble  # noqa: E402


def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


class Assemble(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = cls.tmp.name
        v = ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]
        # 0-2 с чёрный, 2-4 с белый: по яркости видно, тот ли кусок взят
        ff("-f", "lavfi", "-i", "color=black:s=320x180:r=30:d=2", "-f", "lavfi", "-i", "color=white:s=320x180:r=30:d=2",
           "-f", "lavfi", "-i", "sine=d=4", "-filter_complex", "[0][1]concat=n=2[v]", "-map", "[v]", "-map", "2:a",
           *v, os.path.join(cls.d, "a.mp4"))
        ff("-f", "lavfi", "-i", "color=black:s=320x180:r=30:d=2", *v, os.path.join(cls.d, "mute.mp4"))
        ff("-f", "lavfi", "-i", "color=black:s=320x180:r=30:d=2", "-f", "lavfi", "-i", "anullsrc", "-shortest", *v,
           os.path.join(cls.d, "silence.mp4"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_cfg(self, shots, ok=True, **extra):
        cfg = {"size": [270, 480], "preset": "ultrafast", "output": self.id() + ".mp4", "shots": shots, **extra}
        path = os.path.join(self.d, self.id() + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        r = subprocess.run([sys.executable, ASSEMBLE, path], capture_output=True, text=True)
        self.assertEqual(r.returncode == 0, ok, r.stderr)
        return r if not ok else os.path.join(self.d, cfg["output"])

    def frame(self, path, t):
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", path, "-frames:v", "1",
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.uint8)

    def shot(self, file="a.mp4", a=0, b=1, **kw):
        return {"file": file, "in": a, "out": b, **kw}

    def test_percent_caption_is_drawn(self):
        out = self.run_cfg([self.shot()], captions=[{"text": "СКИДКА 50% СЕГОДНЯ", "start": 0, "end": 1}])
        self.assertGreater(self.frame(out, 0.5).max(), 200)

    def test_special_characters_in_caption(self):
        out = self.run_cfg([self.shot()], captions=[{"text": "it's [x]; a:b,c \\ %{pts}", "start": 0, "end": 1}])
        self.assertGreater(self.frame(out, 0.5).max(), 200)

    def test_clips_without_sound(self):
        for name in ("mute.mp4", "silence.mp4"):
            with self.subTest(name):
                info = assemble.probe(self.run_cfg([self.shot(name)]))
                self.assertTrue(info["audio"])
        info = assemble.probe(self.run_cfg([self.shot(), self.shot("mute.mp4")]))
        self.assertAlmostEqual(info["duration"], 2, delta=0.1)

    def test_right_part_of_source_is_used(self):
        out = self.run_cfg([self.shot(a=1, b=1.9), self.shot(a=2.1, b=3)])
        self.assertLess(self.frame(out, 0.4).mean(), 30)
        self.assertGreater(self.frame(out, 1.4).mean(), 220)

    def test_slow_speed(self):
        info = assemble.probe(self.run_cfg([self.shot(speed=0.4)]))
        self.assertAlmostEqual(info["duration"], 2.5, delta=0.1)

    def test_clear_errors(self):
        for shot, words in ((self.shot("no.mp4"), "нет файла"), (self.shot(a=2, b=1), "позже начала"),
                            (self.shot(b=99), "длится"), ({"file": "a.mp4"}, "не заполнено")):
            with self.subTest(words):
                r = self.run_cfg([shot], ok=False)
                self.assertIn(words, r.stderr)
                self.assertNotIn("Traceback", r.stderr)

    def test_author_credit_and_switch(self):
        def comment(p):
            return subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=comment", "-of", "csv=p=0", p],
                                  capture_output=True, text=True, check=True).stdout
        self.assertIn("Damir Kabdulla", comment(self.run_cfg([self.shot()])))
        self.assertEqual("", comment(self.run_cfg([self.shot()], credit=False)).strip())

    def test_lut_from_skill_folder(self):
        self.run_cfg([self.shot()], lut="assets/luts/reels-clean.cube")

    def test_wrap(self):
        lines, size = assemble.wrap("ДЛИННЫЙ ТИТР САМ ПЕРЕНОСИТСЯ", 84, 1080)
        self.assertEqual((len(lines), size), (2, 84))
        lines, size = assemble.wrap("СЛОВО " * 20, 84, 1080)
        self.assertEqual(len(lines), 2)
        self.assertLess(size, 84)


class Package(unittest.TestCase):
    def test_frontmatter(self):
        with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
        meta = yaml.safe_load(text.split("---")[1])
        self.assertEqual(meta["name"], os.path.basename(SKILL))
        self.assertLessEqual(len(meta["description"]), 1024)
        self.assertEqual(meta["metadata"]["author"], "Damir Kabdulla")
        for path in set(re.findall(r"`(?:python3 |bash )?((?:scripts|assets|templates)/[\w./-]+)", text)):
            self.assertTrue(os.path.exists(os.path.join(SKILL, path)), path)

    def test_adapt_lut(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "o.cube")
            subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "adapt-lut.py"),
                            os.path.join(SKILL, "assets", "luts", "warm-film.cube"), out], check=True, capture_output=True)
            with open(out) as f:
                rows = [x for x in f if x[0].isdigit()]
        self.assertEqual(len(rows), 33 ** 3)


if __name__ == "__main__":
    unittest.main()
