# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Рендер плана одной командой ffmpeg. Звук и картинка режутся по одним и тем же кадрам и не расходятся."""
import json
import os
import re
import tempfile

from . import REPO_URL, __author__, captions, frame
from .media import UserError, assets_dir, esc_path, ffmpeg, free_name, has_filter, probe

RATE = 48000


TRANSITIONS = {"none": None, "fade": "fade", "dissolve": "dissolve", "slide-left": "slideleft", "slide-right": "slideright",
               "wipe-left": "wipeleft", "wipe-right": "wiperight", "circle": "circleopen", "black": "fadeblack",
               "flash": "fadewhite", "zoom": "zoomin"}
CORNERS = {"top-left": "{m}:{t}", "top-right": "W-w-{m}:{t}", "bottom-left": "{m}:H-h-{t}", "bottom-right": "W-w-{m}:H-h-{t}"}


def to_frames(plan):
    """Переводит секунды плана в номера кадров. Возвращает длину ролика в кадрах.

    У каждого клипа появляются frames (куски исходника), len (кадров в ролике) и at (с какого кадра ролика он идёт).
    """
    fps, clips = plan["fps"], plan["clips"]
    for c in clips:
        end = round(c["seconds"] * fps) if c.get("photo") else int(probe(c["file"])["duration"] * fps)
        c["frames"] = [[max(0, round(a * fps)), min(end, round(b * fps))] for a, b in c["keep"]]
        c["frames"] = [[a, b] for a, b in c["frames"] if b - a >= 2]
        if not c["frames"]:
            raise UserError(f"в клипе {c['file']} нечего показывать: проверьте keep")
        c["len"] = max(2, round(sum(b - a for a, b in c["frames"]) / c.get("speed", 1)))
    lap = 0
    if TRANSITIONS[plan["transition"]] and len(clips) > 1:  # переход не длиннее половины самого короткого клипа
        lap = max(1, min(round(plan["transition_seconds"] * fps), int(min(c["len"] for c in clips) * 0.45)))
    plan["lap"], pos = lap, 0
    for c in clips:
        c["at"] = pos
        pos += c["len"] - lap
    return pos + lap


def zoom_flags(clips, fps):
    """Чередует крупность на склейках, чтобы скачок выглядел намеренным. Не чаще раза в 1,5 с.

    Возвращает для каждого клипа номера его кадров с укрупнением."""
    out, pos, close, last = [], 0, False, 0
    for c in clips:
        spans, here = [], 0
        for a, b in c["frames"]:
            n = (b - a) / c.get("speed", 1)
            if pos and pos - last >= 1.5 * fps:
                close, last = not close, pos
            if close and not c.get("photo"):
                spans.append([round(here), round(here + n) - 1])
            pos, here = pos + n, here + n
        out.append(spans)
    return out


def photo_move(kind, frames, fps, size):
    """Медленное движение камеры по фотографии. Кадр перед этим вдвое крупнее, поэтому картинка не дрожит."""
    k = f"(on/{max(1, frames - 1)})"
    z, x = {"in": (f"1+0.12*{k}", "(iw-iw/zoom)/2"), "out": (f"1.12-0.12*{k}", "(iw-iw/zoom)/2"),
            "left": ("1.12", f"(iw-iw/zoom)*(1-{k})"), "right": ("1.12", f"(iw-iw/zoom)*{k}"),
            "none": ("1", "0")}[kind]
    return f"zoompan=z='{z}':x='{x}':y='(ih-ih/zoom)/2':d=1:s={size[0]}x{size[1]}:fps={fps}"


def cropped(crop):
    """Фильтр, который оставляет часть исходника: [x, y, ширина, высота] в долях."""
    if not crop:
        return ""
    x, y, w, h = crop
    return f"crop=trunc(iw*{w}/2)*2:trunc(ih*{h}/2)*2:trunc(iw*{x}/2)*2:trunc(ih*{y}/2)*2,"


def fit_chain(c, info, size):
    """Приводит кадр к размеру ролика: crop обрезает края, blur оставляет всё и размывает фон."""
    W, H = size
    v, cut = info["video"], cropped(c.get("crop"))
    if cut:
        v = {**v, "width": int(v["width"] * c["crop"][2] / 2) * 2, "height": int(v["height"] * c["crop"][3] / 2) * 2}
    # растянутую картинку слегка подчёркиваем, иначе лицо выглядит мыльным
    sharp = ",unsharp=5:5:0.6:5:5:0" if min(W / v["width"], H / v["height"]) > 1.3 else ""
    mode = c.get("fit", "auto")
    if mode == "auto":
        a, b = v["width"] / v["height"], W / H
        mode = "crop" if min(a, b) / max(a, b) > 0.6 else "blur"
    # матрицу и диапазон приводим к bt709 явно: разные версии ffmpeg угадывают их по-разному и меняют тон кожи
    color = f":in_color_matrix={'bt709' if v['hdr'] else v['matrix']}:out_color_matrix=bt709:out_range=tv"
    fx, fy = c.get("focus") or [0.5, 0.5]
    zoom = max(1.0, float(c.get("zoom") or 1))
    if mode == "crop":
        Z = [round(x * zoom / 2) * 2 for x in (W, H)]
        return (f"{cut}scale={Z[0]}:{Z[1]}:force_original_aspect_ratio=increase:flags=lanczos{color},"
                f"crop={W}:{H}:x='min(max(iw*{fx}-ow/2,0),iw-ow)':y='min(max(ih*{fy}-oh/2,0),ih-oh)'{sharp}")
    n = c["n"]
    k = min(W / v["width"], H / v["height"]) * zoom
    fw, fh = (round(v[s] * k / 2) * 2 for s in ("width", "height"))
    sw, sh = W // 8 * 2, H // 8 * 2
    return (f"{cut}split[f{n}][g{n}];[g{n}]scale={sw}:{sh}:force_original_aspect_ratio=increase{color},crop={sw}:{sh},"
            f"format=yuv420p10le,gblur=sigma=14,lutyuv=y='clip(val-70,64,940)',scale={W}:{H}:flags=bicubic,format=yuv420p[b{n}];"  # 10 бит: без ступенек на размытии
            f"[f{n}]scale={fw}:{fh}:flags=lanczos{color},crop='min(iw,{W})':'min(ih,{H})':"
            f"x='min(max(iw*{fx}-ow/2,0),iw-ow)':y='min(max(ih*{fy}-oh/2,0),ih-oh)'{sharp}[t{n}];"
            f"[b{n}][t{n}]overlay=(W-w)/2:(H-h)/2")


def tempo(speed):
    """atempo принимает от 0.5 до 2, большие изменения делаем в несколько шагов."""
    out = []
    while speed > 2 or speed < 0.5:
        step = 2 if speed > 2 else 0.5
        out.append(f"atempo={step}")
        speed /= step
    return ",".join(out + [f"atempo={speed:.6f}"])


def picture(c, info, plan, spans):
    """Цепочка фильтров одного клипа: нужные кадры, цвет, 9:16, скорость, укрупнение на склейках."""
    fps, size, n, speed = plan["fps"], plan["size"], c["n"], c.get("speed", 1)
    first = c["frames"][0][0]
    if c.get("photo"):
        big = [x * 2 for x in size]
        return (f"[{n}:v:0]{fit_chain(c, info, big)},setsar=1,{photo_move(c.get('motion', 'in'), c['len'], fps, size)},"
                f"setpts=N/{fps}/TB,settb=1/{fps},format=yuv420p[v{n}]")
    pick = "+".join(f"between(n,{a - first},{b - first - 1})" for a, b in c["frames"])
    v = f"[{n}:v:0]fps={fps}:start_time=0,select='{pick}',setpts=N/{fps}/TB,"
    if info["video"]["hdr"]:
        if has_filter("zscale") and has_filter("tonemap"):
            v += ("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:desat=0,"
                  "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,")
        else:
            raise UserError("видео снято в HDR, а в вашем ffmpeg нет фильтра zscale: цвета будут блёклыми. "
                            "Поставьте полную сборку ffmpeg или снимайте с выключенным HDR")
    v += fit_chain(c, info, size) + ",setsar=1,format=yuv420p"
    if speed != 1:
        v += f",setpts=N/{fps}/TB/{speed},fps={fps}:start_time=0,tpad=stop=3:stop_mode=clone,trim=end_frame={c['len']}"
    if spans and plan["punch"] > 1:
        flag = "+".join(f"between(on,{a},{b})" for a, b in spans)
        v += (f",zoompan=z='1+{plan['punch'] - 1:.3f}*({flag})':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)*0.35':d=1:"
              f"s={size[0]}x{size[1]}:fps={fps}")
    return f"{v},setpts=N/{fps}/TB,settb=1/{fps}[v{n}]"


def sound(c, info, plan):
    """Звук клипа той же длины, что и картинка. У фото и немого видео тишина."""
    fps, n, one = plan["fps"], c["n"], RATE // plan["fps"]
    volume = c.get("volume", 1)
    if c.get("photo") or not info["audio"] or not volume:
        return [f"anullsrc=r={RATE}:cl=stereo,aformat=sample_fmts=fltp,atrim=end_sample={c['len'] * one}[a{n}]"]
    pieces, first, last = c["frames"], c["frames"][0][0], c["frames"][-1][1]
    k = len(pieces)
    # режем по отсчётам, а не через aselect: в ffmpeg 8.0 он пропускает весь звук
    out = [f"[{n}:a:0]aresample={RATE}:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo,"
           f"apad=whole_dur={(last - first) / fps:.6f},asplit={k}" + "".join(f"[s{n}_{i}]" for i in range(k))]
    for i, (x, y) in enumerate(pieces):  # 5 мс плавного входа и выхода убирают щелчки на склейках
        out.append(f"[s{n}_{i}]atrim=start_sample={(x - first) * one}:end_sample={(y - first) * one},asetpts=PTS-STARTPTS,"
                   f"afade=t=in:d=0.005,afade=t=out:st={(y - x) / fps - 0.005:.6f}:d=0.005[p{n}_{i}]")
    end = f"concat=n={k}:v=0:a=1"
    if c.get("speed", 1) != 1:
        end += f",{tempo(c['speed'])},apad,atrim=end_sample={c['len'] * one}"
    if volume != 1:
        end += f",volume={volume}"
    return out + ["".join(f"[p{n}_{i}]" for i in range(k)) + f"{end}[a{n}]"]


def join(plan, m):
    """Соединяет клипы встык или переходом. Возвращает (цепочки видео до [vj], цепочки звука до [aj])."""
    lap, fps = plan["lap"], plan["fps"]
    if not lap or m == 1:
        return (["".join(f"[v{i}]" for i in range(m)) + f"concat=n={m}:v=1:a=0[vj]"],
                ["".join(f"[a{i}]" for i in range(m)) + f"concat=n={m}:v=0:a=1[aj]"])
    video, audio = [], []
    for i in range(1, m):
        v0, a0 = (f"[x{i - 1}]", f"[y{i - 1}]") if i > 1 else ("[v0]", "[a0]")
        v1, a1 = ("[vj]", "[aj]") if i == m - 1 else (f"[x{i}]", f"[y{i}]")
        video.append(f"{v0}[v{i}]xfade=transition={TRANSITIONS[plan['transition']]}:duration={lap / fps:.6f}:"
                     f"offset={plan['clips'][i]['at'] / fps:.6f}{v1}")
        audio.append(f"{a0}[a{i}]acrossfade=ns={lap * RATE // fps}:c1=tri:c2=tri{a1}")
    return video, audio


def graph(plan, total, white=None):
    """Возвращает (входы, цепочки видео, цепочки звука). Видео заканчивается на [vc], звук на [am]."""
    fps, (W, H), clips = plan["fps"], plan["size"], plan["clips"]
    inputs, video, audio = [], [], []
    zooms = zoom_flags(clips, fps)
    for n, c in enumerate(clips):
        c["n"] = n
        info, pieces = probe(c["file"]), c["frames"]
        if any(x[1] > y[0] for x, y in zip(pieces, pieces[1:])):
            raise UserError("куски keep должны идти по порядку и не перекрываться. "
                            "Чтобы поменять порядок, добавьте тот же файл ещё одним клипом")
        if c.get("photo"):
            inputs += ["-loop", "1", "-framerate", str(fps), "-t", f"{c['len'] / fps:.6f}", "-i", c["file"]]
        else:
            first, last = pieces[0][0], pieces[-1][1]
            inputs += ["-ss", f"{first / fps:.6f}", "-t", f"{(last - first) / fps + 0.5:.6f}", "-i", c["file"]]
        video.append(picture(c, info, plan, zooms[n]))
        audio += sound(c, info, plan)
    count = len(clips)

    def extra(*args):
        """Подключает ещё один файл и возвращает его номер."""
        nonlocal count
        inputs.extend(args)
        count += 1
        return count - 1
    v, a = join(plan, len(clips))
    video += v
    audio += a
    last = "[vj]"
    luts = "".join(f"lut3d=file={esc_path(x)}," for x in (white, plan["lut"]) if x)
    if luts:
        # 10 бит: точнее, и обычный gbrp в ffmpeg 8.0 портит полосу у правого края
        video.append(f"{last}scale=in_color_matrix=bt709:in_range=tv,format=gbrp10le,{luts}"
                     "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[vl]")
        last = "[vl]"
    logo = plan["logo"]
    if logo:
        i = extra("-loop", "1", "-framerate", str(fps), "-t", f"{total / fps:.6f}", "-i", logo["file"])
        place = CORNERS[logo["position"]].format(m=round(W * 0.05), t=round(H * 0.06))
        video.append(f"[{i}:v:0]scale={round(W * logo['width'] / 2) * 2}:-2:out_color_matrix=bt709:out_range=tv,format=yuva420p,"
                     f"colorchannelmixer=aa={logo['opacity']}[lg]")
        video.append(f"{last}[lg]overlay={place}:format=yuv420[vg]")
        last = "[vg]"
    video.append(f"{last}null[vc]")
    audio.append("[aj]highpass=f=70[clean]")
    main = "[clean]"
    if plan["voiceover"]:
        i = extra("-i", plan["voiceover"]["file"])
        audio.append(f"[{i}:a:0]aresample={RATE}:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo,highpass=f=70,"
                     f"apad,atrim=end_sample={total * RATE // fps}[vo]")
        audio.append(f"{main}volume={plan['original_volume']}[under]")
        audio.append("[vo][under]amix=inputs=2:duration=first:normalize=0[talk]")
        main = "[talk]"
    if plan["music"]:
        i, dur = extra("-stream_loop", "-1", "-i", plan["music"]), total / fps
        audio.append(f"{main}asplit[main][key]")
        audio.append(f"[{i}:a:0]aresample={RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=duration={dur:.6f},"
                     f"volume={plan['music_volume']},afade=t=out:st={max(0, dur - 1.5):.3f}:d=1.5[mu]")
        audio.append("[mu][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=350[duck]")
        audio.append("[main][duck]amix=inputs=2:duration=first:normalize=0[am]")
    else:
        audio.append(f"{main}anull[am]")
    return inputs, video, audio


def loudness(inputs, audio, target):
    """Первый проход: измеряет громкость. Возвращает фильтр для второго прохода."""
    base = f"loudnorm=I={target}:TP=-1.5:LRA=11"
    _, err = ffmpeg(*inputs, "-filter_complex", ";".join(audio) + f";[am]{base}:print_format=json[ln]",
                    "-map", "[ln]", "-f", "null", "-")
    m = json.loads(re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", err)[-1])
    if not -70 < float(m["input_i"]) < 0:
        return None  # тишина: усиливать нечего
    return (f"{base}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
            f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample={RATE}")


def render(plan, draft=False, log=print):
    """Собирает ролик. Возвращает путь к файлу."""
    total = to_frames(plan)
    fps, seconds = plan["fps"], total / plan["fps"]
    if plan["voiceover"]:
        words = [w for w in plan["voiceover"].get("words", []) if w["b"] <= seconds + 0.2]
    else:
        words = captions.on_timeline(plan["clips"], fps)
    text = captions.build(plan, words, seconds)
    if text and not has_filter("ass"):
        raise UserError("в вашем ffmpeg нет фильтра ass (libass), титры не нарисовать. "
                        "macOS: brew install ffmpeg-full. Или соберите без титров, заголовка и призыва")
    out = os.path.abspath(plan["output"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        white = None
        if plan["white"]:
            white = os.path.join(d, "white.cube")
            with open(white, "w", encoding="utf-8") as f:
                f.write(frame.white_cube(plan["white"]))
        inputs, video, audio = graph(plan, total, white)
        log("Измеряю громкость…")
        norm = loudness(inputs, audio, plan["loudness"])
        if text:
            subs = os.path.join(d, "t.ass")
            with open(subs, "w", encoding="utf-8") as f:
                f.write(text)
            video.append(f"[vc]ass=filename={esc_path(subs)}:fontsdir={esc_path(os.path.join(assets_dir(), 'fonts'))}[vo_]")
        else:
            video.append("[vc]null[vo_]")
        audio.append(f"[am]{norm or 'anull'}[ao]")
        meta = ["-metadata", f"comment=Made with Pirozhochek by {__author__} · {REPO_URL}"] if plan["credit"] else ["-map_metadata", "-1"]
        part = out + ".part.mp4"
        log(f"Собираю ролик: {seconds:.1f} с…")
        try:
            ffmpeg("-y", *inputs, "-filter_complex", ";".join(video + audio), "-map", "[vo_]", "-map", "[ao]",
                   "-c:v", "libx264", "-preset", "veryfast" if draft else "medium", "-crf", "26" if draft else "18",
                   "-profile:v", "high", "-pix_fmt", "yuv420p", "-bsf:v",
                   "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0", "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ar", str(RATE),
                   "-frames:v", str(total), "-t", f"{seconds:.6f}", "-movflags", "+faststart", *meta, part)
            os.replace(part, out)
        finally:
            if os.path.exists(part):
                os.remove(part)
    if words:
        with open(os.path.splitext(out)[0] + ".srt", "w", encoding="utf-8") as f:
            f.write(captions.srt(words))
    return out


def edl_name(plan_path):
    return free_name(re.sub(r"\.plan(-\d+)?\.json$|\.json$", r"\1", plan_path) + ".edl")


def edl(plan, path):
    """Список склеек CMX3600: DaVinci Resolve, Premiere и Avid открывают его и находят исходники по имени."""
    fps = plan["fps"]
    to_frames(plan)

    def tc(f):
        return f"{f // fps // 3600:02d}:{f // fps // 60 % 60:02d}:{f // fps % 60:02d}:{f % fps:02d}"
    lines, pos, n = ["TITLE: Pirozhochek", "FCM: NON-DROP FRAME", ""], 3600 * fps, 0
    for c in plan["clips"]:
        track = "V   " if c.get("photo") or not probe(c["file"])["audio"] else "AA/V"
        speed = c.get("speed", 1)
        for a, b in c["frames"]:
            n += 1
            long = round((b - a) / speed)
            lines += [f"{n:03d}  AX       {track}  C        {tc(a)} {tc(b)} {tc(pos)} {tc(pos + long)}"]
            if speed != 1:
                lines += [f"M2   AX       {fps * speed:05.1f}                {tc(a)}"]
            lines += [f"* FROM CLIP NAME: {os.path.basename(c['file'])}", ""]
            pos += long
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path
