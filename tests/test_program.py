"""Проверки программы pirozhochek: монтаж, титры, MCP-сервер. Запуск: python3 -m unittest discover -s tests"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
import zipfile
from unittest import mock

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from pirozhochek import __version__, captions, check, cli, editor, mcp, media, plan, render, speech, tools  # noqa: E402

ENTRY = os.path.join(ROOT, "pirozhochek", "__main__.py")
X264 = ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]


def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def read(args, dtype):
    return np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", *args, "-"], capture_output=True, check=True).stdout, dtype)


def planes(path, w=180, h=320):
    """Средние Y, Cb, Cr каждого кадра прямо из файла, без преобразований цвета в ffmpeg."""
    raw = read(["-i", path, "-f", "rawvideo", "-pix_fmt", "yuv420p"], np.uint8).reshape(-1, w * h * 3 // 2)
    return np.stack([raw[:, :w * h].mean(1), raw[:, w * h:w * h * 5 // 4].mean(1), raw[:, w * h * 5 // 4:].mean(1)], 1)


def quiet(*_):
    pass


class Montage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = os.path.join(cls.tmp.name, "съёмка it's [1], a")  # такие папки бывают у людей
        os.makedirs(cls.d)
        # яркость кадра и громкость звука растут вместе: по ним видно, что звук и картинка взяты из одного места
        cls.talk = os.path.join(cls.d, "видео 1.mp4")
        ff("-f", "lavfi", "-i", "color=black:s=180x320:r=30:d=6,geq=lum='16+30*T':cb=128:cr=128",
           "-f", "lavfi", "-i", "aevalsrc='if(between(t,2,3.5),0,0.5*sin(2*PI*(200+100*floor(t))*t))':s=48000:d=6",
           *X264, "-c:a", "pcm_s16le", "-f", "mov", cls.talk)
        cls.mute = os.path.join(cls.d, "mute.mp4")
        ff("-f", "lavfi", "-i", "color=gray:s=320x180:r=25:d=2", *X264, cls.mute)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def make(self, files=None, words=None, **kw):
        with mock.patch.object(speech, "transcribe", return_value=[dict(w) for w in words or []]):
            out = os.path.join(self.tmp.name, self.id().split(".")[-1])
            return plan.make(files or [self.talk], out, log=quiet, captions=bool(words), **kw)

    def render(self, p, **kw):
        p.update(size=[180, 320], **kw)
        return render.render(plan.check(p), draft=True, log=quiet)

    def test_pause_is_cut_and_sound_matches_picture(self):
        _, p = self.make()
        self.assertEqual(len(p["clips"][0]["keep"]), 2)
        (_, a), (b, _) = p["clips"][0]["keep"]
        self.assertAlmostEqual(a, 2.18, delta=0.06)
        self.assertAlmostEqual(b, 3.38, delta=0.06)
        out = self.render(p, punch=1.0)
        info = media.probe(out)
        self.assertAlmostEqual(info["duration"], 4.8, delta=0.1)
        gray = planes(out)[:, 0]
        sound = read(["-i", out, "-ac", "1", "-ar", "8000", "-f", "f32le"], np.float32)
        for t in (0.5, 1.5, 3.0, 4.2):
            src = t if t < a else t + b - a
            self.assertAlmostEqual((gray[int(t * 30)] - 16) / 30, src, delta=0.08)
            part = sound[int(t * 8000):int(t * 8000) + 800]
            hz = np.abs(np.fft.rfft(part)).argmax() * 10
            self.assertAlmostEqual(hz, 200 + 100 * int(src), delta=10)

    def test_colors_stay_the_same(self):
        """Телесный цвет не меняется, какой бы матрицей и диапазоном ни был подписан исходник."""
        for matrix, tag, rng in (("bt709", "bt709", "tv"), ("bt601", "smpte170m", "tv"), ("bt709", "bt709", "pc")):
            for lut in (None, "same"):
                with self.subTest(matrix=matrix, range=rng, lut=lut):
                    src = os.path.join(self.tmp.name, f"{matrix}{rng}.mp4")
                    ff("-f", "lavfi", "-i", "color=0xC89678:s=180x320:r=30:d=1", "-vf",
                       f"scale=out_color_matrix={matrix}:out_range={rng},format=yuv420p,setparams=colorspace={tag}:range={rng}", *X264, src)
                    if lut:
                        lut = os.path.join(self.tmp.name, "same.cube")
                        with open(lut, "w") as f:
                            f.write("LUT_3D_SIZE 2\n" + "".join(f"{r} {g} {b}\n" for b in (0, 1) for g in (0, 1) for r in (0, 1)))
                    _, p = self.make([src], lut=lut)
                    r, g, b = (x / 255 for x in (0xC8, 0x96, 0x78))
                    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
                    want = [16 + 219 * y, 128 + 224 * (b - y) / 1.8556, 128 + 224 * (r - y) / 1.5748]
                    self.assertLess(np.abs(planes(self.render(p))[10] - want).max(), 3)

    def test_captions_title_and_exact_length(self):
        words = [{"t": "Привет,", "a": 0.2, "b": 0.8}, {"t": "{мир}", "a": 0.9, "b": 1.5}, {"t": "лишнее", "a": 2.5, "b": 3.0}]
        path, p = self.make(words=words, cut="2.2-3.4", title="Заголовок: 50% it's", cta="Подпишись @ник", replace={"привет": "Салем"})
        self.assertTrue(os.path.exists(path))
        out = self.render(p)
        frame = read(["-ss", "0.5", "-i", out, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray"], np.uint8).reshape(320, 180)
        self.assertGreater(frame[200:260].max(), 200)
        self.assertGreater(frame[40:90].max(), 230)
        with open(os.path.splitext(out)[0] + ".srt", encoding="utf-8") as f:
            srt = f.read()
        self.assertIn("Салем,", srt)
        self.assertNotIn("лишнее", srt)
        self.assertIn("Damir Kabdulla", media.probe(out)["comment"])
        self.assertEqual(media.probe(self.render(p, credit=False))["comment"], "")

    def test_several_clips_music_lut_and_clip_without_sound(self):
        music = os.path.join(self.d, "music.wav")
        ff("-f", "lavfi", "-i", "sine=d=1", music)
        _, p = self.make([self.d], music=music, lut="reels-clean")
        self.assertEqual([os.path.basename(c["file"]) for c in p["clips"]], ["mute.mp4", "видео 1.mp4"])
        info = media.probe(self.render(p))
        self.assertAlmostEqual(info["duration"], sum(b - a for c in p["clips"] for a, b in c["keep"]), delta=0.12)
        self.assertTrue(info["audio"])

    def story(self, photos=2):
        """Папка с фото, озвучка и логотип."""
        d = tempfile.mkdtemp(dir=self.tmp.name)
        for i in range(photos):
            ff("-f", "lavfi", "-i", f"color={('red', 'blue')[i % 2]}:s=300x400", "-frames:v", "1", os.path.join(d, f"{i}.png"))
        voice, logo = os.path.join(self.tmp.name, "voice.wav"), os.path.join(self.tmp.name, "logo.png")
        ff("-f", "lavfi", "-i", "sine=f=500:d=4", voice)
        ff("-f", "lavfi", "-i", "color=white:s=100x100", "-frames:v", "1", logo)
        return d, voice, logo

    def test_photos_voiceover_logo_and_transition(self):
        d, voice, logo = self.story()
        words = [{"t": "Привет", "a": 0.5, "b": 1.5}]
        _, p = self.make([d], words=words, voiceover=voice, logo=logo, transition="fade", format="1:1")
        self.assertEqual(p["size"], [1080, 1080])
        self.assertEqual([c["motion"] for c in p["clips"]], ["in", "left"])
        self.assertAlmostEqual(p["clips"][0]["seconds"], 2.4)  # фото делят озвучку поровну
        p["clips"][0]["seconds"], p["clips"][1]["seconds"] = 2.0, 2.8
        out = self.render(p)
        self.assertAlmostEqual(media.probe(out)["duration"], 4.4, delta=0.07)
        rgb = read(["-i", out, "-f", "rawvideo", "-pix_fmt", "rgb24"], np.uint8).reshape(-1, 320, 180, 3)
        self.assertGreater(rgb[15, 100, 40, 0], 180)   # сначала красное фото
        self.assertGreater(rgb[-15, 100, 40, 2], 180)  # потом синее
        middle = rgb[54, 100, 40]                      # на переходе видны оба
        self.assertTrue(middle[0] > 40 and middle[2] > 40, middle)
        self.assertGreater(rgb[15, 25:40, 150:165].min(), 180)  # логотип в правом верхнем углу
        self.assertGreater(rgb[25, 200:260, :, 1].max(), 150)  # жёлтые титры взяты из озвучки
        sound = read(["-i", out, "-ac", "1", "-ar", "8000", "-f", "f32le"], np.float32)
        self.assertEqual(np.abs(np.fft.rfft(sound[8000:16000])).argmax(), 500)

    def test_transition_keeps_sound_in_sync(self):
        """На каждой секунде после переходов частота звука соответствует яркости кадра."""
        _, p = self.make([self.talk], cut_pauses=False)
        one = p["clips"][0]
        p["clips"] = [{**one, "keep": [[0, 1.9]]}, {**one, "keep": [[4, 5.8]]}]
        out = self.render(p, punch=1.0, transition="dissolve", transition_seconds=0.5)
        self.assertAlmostEqual(media.probe(out)["duration"], 3.2, delta=0.07)
        gray = planes(out)[:, 0]
        sound = read(["-i", out, "-ac", "1", "-ar", "8000", "-f", "f32le"], np.float32)
        for t in (0.5, 2.0, 2.8):
            src = t if t < 1.4 else t - 1.4 + 4
            self.assertAlmostEqual((gray[int(t * 30)] - 16) / 30, src, delta=0.08)
            hz = np.abs(np.fft.rfft(sound[int(t * 8000):int(t * 8000) + 800])).argmax() * 10
            self.assertAlmostEqual(hz, 200 + 100 * int(src), delta=10)

    def test_speed_and_volume(self):
        _, p = self.make([self.talk], cut_pauses=False, speed=2.0)
        out = self.render(p, punch=1.0)
        self.assertAlmostEqual(media.probe(out)["duration"], 3.0, delta=0.07)
        self.assertAlmostEqual((planes(out)[60, 0] - 16) / 30, 4.0, delta=0.12)
        p["clips"][0]["volume"] = 0
        sound = read(["-i", self.render(p), "-ac", "1", "-f", "f32le"], np.float32)
        self.assertLess(np.abs(sound).max(), 0.001)
        with open(render.edl(p, os.path.join(self.tmp.name, "s.edl")), encoding="utf-8") as f:
            self.assertIn("M2   AX       060.0", f.read())

    def test_phone_photo_is_not_stretched(self):
        """Вертикальное фото с телефона хранится боком: поворот должен учитываться."""
        path = os.path.join(self.tmp.name, "phone.jpg")
        ff("-f", "lavfi", "-i", "testsrc=s=400x300", "-frames:v", "1", path)
        with open(path, "rb") as f:
            raw = f.read()
        exif = b"Exif\0\0II*\0\x08\0\0\0\x01\0\x12\x01\x03\0\x01\0\0\0\x06\0\0\0\0\0\0\0"
        with open(path, "wb") as f:
            f.write(raw[:2] + b"\xff\xe1" + (len(exif) + 2).to_bytes(2, "big") + exif + raw[2:])
        v = media.probe(path)["video"]
        self.assertEqual((v["width"], v["height"]), (300, 400))

    def test_shorts_snap_to_phrases(self):
        words = [{"t": t, "a": a, "b": b} for t, a, b in
                 (("Раз", 0.1, 0.6), ("два.", 0.7, 1.4), ("Три", 1.6, 2.4), ("четыре.", 2.5, 5.2), ("Пять", 5.4, 5.8))]
        snapped = plan.snap([{"start": 0.5, "end": 4.9, "title": " Счёт "}], words, 6)
        self.assertEqual((snapped[0]["start"], snapped[0]["end"], snapped[0]["title"]), (0.0, 5.45, "Счёт"))
        with mock.patch.object(speech, "transcribe", return_value=words):
            made = plan.shorts(self.talk, [{"start": 0.5, "end": 4.9, "title": "Счёт"}], self.tmp.name, log=quiet, cut_pauses=False)
        _, p, _ = made[0]
        self.assertEqual(p["title"], "Счёт")
        self.assertTrue(p["output"].endswith("видео 1_short-01_reels.mp4"))
        for bad, text in (([{"start": 0, "end": 2}], "от 5 до"), ([{"start": 0}], "нужны start"),
                          ([{"start": 0, "end": 60}, {"start": 30, "end": 90}], "пересекаются")):
            with self.subTest(text), self.assertRaisesRegex(media.UserError, text):
                plan.snap(bad, [], 100)

    def test_skin_is_measured_only_in_used_part(self):
        path = os.path.join(self.tmp.name, "skin.mp4")
        ff("-f", "lavfi", "-i", "color=blue:s=192x108:r=30:d=3", "-f", "lavfi", "-i", "color=0xE0A080:s=192x108:r=30:d=3",
           "-filter_complex", "concat=n=2:v=1:a=0", "-pix_fmt", "yuv420p", path)
        self.assertIsNone(check.skin(path, [[0, 2.5]]))
        self.assertGreater(check.skin(path, [[3.2, 4], [5, 5.8]])[2], 140)

    def stage(self):
        """Сцена 640x360 с чёрными полями: человек машет руками слева, справа неподвижная стена цвета кожи, на 2-й секунде другой план."""
        path = os.path.join(self.tmp.name, "stage.mp4")
        skin = "drawbox=c=0xE0A080:t=fill"
        ff("-f", "lavfi", "-i", "color=0xD0C0F0:s=640x360:r=30:d=4", "-f", "lavfi", "-i", "color=0xE0A080:s=60x90:r=30:d=4", "-filter_complex",
           f"[0]{skin}:x=520:y=0:w=50:h=360[a];[a][1]overlay=x='if(lt(t,2),150,350)+12*sin(12*t)':y=60[b];"
           "[b]drawbox=x=0:y=0:w=60:h=360:c=black:t=fill,drawbox=x=580:y=0:w=60:h=360:c=black:t=fill,"
           "drawbox=x=60:y=200:w=460:h=160:c=0x203040:t=fill:enable='gte(t,2)'",
           "-pix_fmt", "yuv420p", path)
        return path

    def test_auto_frame_finds_speaker(self):
        _, p = self.make([self.stage()], format="9:16")
        self.assertEqual([c["keep"][0] for c in p["clips"]], [[0.0, 2.0], [2.0, 4.0]])
        for c, face in zip(p["clips"], (180, 380)):
            x, _, w, h = c["crop"]
            self.assertAlmostEqual(w * 640, 360, delta=2)  # квадрат
            self.assertGreaterEqual(x * 640, 60)           # без чёрного поля
            self.assertLess(abs((x + w / 2) * 640 - max(face, 60 + 180)), 25)
        out = self.render(p)
        self.assertAlmostEqual(media.probe(out)["duration"], 4.0, delta=0.05)
        self.assertEqual(len(plan.face_source(p)[1]), 2)
        _, p = self.make([self.stage()], fit="blur")       # выбор человека важнее автоматики
        self.assertNotIn("crop", p["clips"][0])

    def test_white_balance(self):
        _, p = self.make([self.stage()], white_balance=True)
        out = self.render(p, punch=1.0)
        rgb = read(["-i", out, "-f", "rawvideo", "-pix_fmt", "rgb24"], np.uint8).reshape(-1, 320, 180, 3)
        wall = rgb[10, 80:90, 150:170].mean(axis=(0, 1))
        self.assertLess(wall.max() - wall.min(), 8, wall)  # сиреневая стена стала серой

    def test_photos_in_folder_with_video(self):
        d, _, _ = self.story(1)
        ff("-i", self.mute, "-c", "copy", os.path.join(d, "1.mp4"))
        self.assertEqual(len(media.find_videos([d])), 1)
        self.assertEqual(len(media.find_videos([d], photos=True)), 2)

    def test_silent_video_and_blur(self):
        _, p = self.make([self.mute], fit="blur", zoom=1.4)
        self.assertEqual(media.probe(self.render(p))["video"]["height"], 320)

    def test_finished_files_are_not_overwritten(self):
        _, first = self.make([self.mute])
        self.render(first)
        path, second = self.make([self.mute])
        self.assertNotEqual(first["output"], second["output"])
        self.assertTrue(path.endswith("-2.json") or "-2" in path)

    def test_check_finds_problems(self):
        r = check.check(self.mute)
        self.assertFalse(r["ok"])
        self.assertIn("1080x1920", " ".join(r["problems"]))

    def test_edl(self):
        _, p = self.make()
        path = render.edl(p, os.path.join(self.tmp.name, "x.edl"))
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("001  AX       AA/V  C        00:00:00:00 00:00:02:", text)
        self.assertIn("* FROM CLIP NAME: видео 1.mp4", text)

    def test_clear_errors(self):
        for kw, words in (({"cut": "0-99"}, "ничего не осталось"), ({"cut": "abc"}, "не понял"), ({"lut": "нет"}, "Встроенные")):
            with self.subTest(words), self.assertRaisesRegex(media.UserError, words):
                self.make(**kw)
        _, p = self.make()
        p["clips"][0]["keep"] = [[3, 4], [0, 1]]
        with self.assertRaisesRegex(media.UserError, "по порядку"):
            self.render(p)
        r = subprocess.run([sys.executable, ENTRY, "probe", "нет.mp4"], capture_output=True)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn(b"Traceback", r.stderr)


class Parts(unittest.TestCase):
    def test_ranges(self):
        self.assertEqual(plan.parse_ranges("0-3.5, 1:05-1:10"), [[0, 3.5], [65, 70]])
        self.assertEqual(plan.subtract([[0, 10]], [[2, 3], [9, 12]]), [[0, 2], [3, 9]])

    def test_phantom_phrases_are_removed(self):
        words = [{"t": "Привет", "a": 0, "b": 1, "s": 0}, {"t": "Продолжение", "a": 5, "b": 6, "s": 1}, {"t": "следует...", "a": 6, "b": 7, "s": 1}]
        self.assertEqual([w["t"] for w in speech.clean(words)], ["Привет"])

    def test_preposition_does_not_hang(self):
        words = [{"t": t, "a": i, "b": i + 0.9} for i, t in enumerate("работали агенты у агента была задачка".split())]
        self.assertEqual([" ".join(w["t"] for w in g) for g in captions.groups(words)],
                         ["работали агенты", "у агента была", "задачка"])

    def test_long_word_fits(self):
        rows, size = captions.wrap("ДОСТОПРИМЕЧАТЕЛЬНОСТЬ", 100, 864, 2)
        self.assertEqual(len(rows), 1)
        self.assertLess(size, 100)

    def test_install_commands(self):
        for name in tools.TOOLS:
            with self.subTest(name):
                text = json.dumps(tools.commands(name, ["claude", "codex"]))
                self.assertTrue(tools.TOOLS[name]["repo"] in text or tools.TOOLS[name]["kind"] == "python")

    def test_versions_match(self):
        for path in (".claude-plugin/plugin.json", ".codex-plugin/plugin.json"):
            with open(os.path.join(ROOT, path), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["version"], __version__)

    def test_help_works(self):
        with self.assertRaises(SystemExit) as e, mock.patch("sys.stdout"):
            cli.main(["reel", "--help"])
        self.assertEqual(e.exception.code, 0)


class Server(unittest.TestCase):
    """Настоящий обмен с сервером через stdin и stdout, как это делают Claude Code и Codex."""

    def talk(self, *messages):
        data = "".join(json.dumps(m) + "\n" for m in messages)
        r = subprocess.run([sys.executable, ENTRY, "mcp"], input=data.encode(), capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return {m.get("id"): m for m in map(json.loads, r.stdout.splitlines())}

    def test_handshake_tools_and_picture(self):
        with tempfile.TemporaryDirectory() as d:
            video = os.path.join(d, "a.mp4")
            ff("-f", "lavfi", "-i", "testsrc=s=180x320:d=2", *X264, video)

            def tool(i, name, **a):
                return {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": a}}
            r = self.talk({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                          {"jsonrpc": "2.0", "method": "notifications/initialized"},
                          {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                          tool(3, "probe", file=video), tool(4, "frames", file=video, count=4),
                          tool(5, "probe", file="нет"), tool(6, "probe", wrong=1), tool(7, "nope"),
                          tool(8, "plan_reel", files=[video], captions=False), {"jsonrpc": "2.0", "id": 9, "method": "x"},
                          tool(10, "render_reel"), tool(11, "plan_shorts", file=video, moments=[{"start": 0, "end": 1}]))
        self.assertEqual(r[1]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual({t["name"] for t in r[2]["result"]["tools"]}, set(mcp.TOOLS))
        self.assertEqual(json.loads(r[3]["result"]["content"][0]["text"])["video"]["width"], 180)
        self.assertEqual(r[4]["result"]["content"][0]["type"], "image")
        self.assertTrue(r[5]["result"]["isError"] and r[6]["result"]["isError"])
        self.assertEqual(r[7]["error"]["code"], -32602)
        self.assertEqual(json.loads(r[8]["result"]["content"][0]["text"])["status"], "done")
        self.assertEqual(r[9]["error"]["code"], -32601)
        self.assertIn("plan или plans", r[10]["result"]["content"][0]["text"])
        self.assertIn("нет звука", r[11]["result"]["content"][0]["text"])


class Editor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = tmp.name

    def build(self, folder):
        os.makedirs(folder)
        for name, text in (("index.html", "<title>Pirozhochek</title>"), (editor.MARK, "{}"), ("a.mjs", "1")):
            with open(os.path.join(folder, name), "w") as f:
                f.write(text)
        return folder

    def test_serves_with_isolation_headers(self):
        s = editor.server(self.build(os.path.join(self.home, "e")), 0)
        self.addCleanup(s.server_close)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.shutdown)
        with urllib.request.urlopen(f"http://127.0.0.1:{s.server_address[1]}/a.mjs") as r:
            self.assertEqual(r.headers["Cross-Origin-Embedder-Policy"], "require-corp")
            self.assertEqual(r.headers["Content-Type"], "text/javascript")
        with self.assertRaises(media.UserError):
            editor.server(self.home, s.server_address[1])

    def test_downloads_once_and_rejects_bad_archive(self):
        archive, target = os.path.join(self.home, "x.zip"), os.path.join(self.home, "h", "2.1.0")
        source = self.build(os.path.join(self.home, "src"))
        with zipfile.ZipFile(archive, "w") as z:
            for name in os.listdir(source):
                z.write(os.path.join(source, name), name)
        with mock.patch.object(editor, "ARCHIVE", pathlib.Path(archive).as_uri()):
            editor.download(target, quiet)
        self.assertTrue(editor.ready(target))
        with open(archive, "w") as f:
            f.write("не архив")
        with mock.patch.object(editor, "ARCHIVE", pathlib.Path(archive).as_uri()), self.assertRaises(media.UserError):
            editor.download(os.path.join(self.home, "h", "other"), quiet)
        self.assertEqual(os.listdir(os.path.join(self.home, "h")), ["2.1.0"])


if __name__ == "__main__":
    unittest.main()
