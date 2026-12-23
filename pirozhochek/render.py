# Автор: Damir Kabdulla · https://github.com/Damir-k1ng/Pirozhochek
# SPDX-License-Identifier: MIT
"""Рендер плана одной командой ffmpeg. Звук и картинка режутся по одним и тем же кадрам и не расходятся."""
import json
import os
import re
import tempfile

from . import REPO_URL, __author__, captions
from .media import UserError, assets_dir, esc_path, ffmpeg, free_name, has_filter, probe

RATE = 48000


def to_frames(plan):
    """Переводит keep из секунд в номера кадров и убирает куски короче двух кадров."""
    fps = plan["fps"]
    for c in plan["clips"]:
        end = int(probe(c["file"])["duration"] * fps)
        c["frames"] = [[max(0, round(a * fps)), min(end, round(b * fps))] for a, b in c["keep"]]
        c["frames"] = [[a, b] for a, b in c["frames"] if b - a >= 2]
        if not c["frames"]:
            raise UserError(f"в клипе {c['file']} нечего показывать: проверьте keep")
    return sum(b - a for c in plan["clips"] for a, b in c["frames"])


def zoom_flags(clips, fps):
    """Чередует крупность на склейках, чтобы скачок выглядел намеренным. Не чаще раза в 1,5 с."""
    spans, pos, close, last = [], 0, False, 0
    for c in clips:
        for a, b in c["frames"]:
            if pos and pos - last >= 1.5 * fps:
                close, last = not close, pos
            if close:
                if spans and spans[-1][1] == pos - 1:
                    spans[-1][1] = pos + b - a - 1
                else:
                    spans.append([pos, pos + b - a - 1])
            pos += b - a
    return spans


def fit_chain(c, info, size):
    """Приводит кадр к размеру ролика: crop обрезает края, blur оставляет всё и размывает фон."""
    W, H = size
    v = info["video"]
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
        return (f"scale={Z[0]}:{Z[1]}:force_original_aspect_ratio=increase:flags=lanczos{color},"
                f"crop={W}:{H}:x='min(max(iw*{fx}-ow/2,0),iw-ow)':y='min(max(ih*{fy}-oh/2,0),ih-oh)'")
    n = c["n"]
    k = min(W / v["width"], H / v["height"]) * zoom
    fw, fh = (round(v[s] * k / 2) * 2 for s in ("width", "height"))
    sw, sh = W // 8 * 2, H // 8 * 2
    return (f"split[f{n}][g{n}];[g{n}]scale={sw}:{sh}:force_original_aspect_ratio=increase{color},crop={sw}:{sh},"
            f"gblur=sigma=14,eq=brightness=-0.08,scale={W}:{H}[b{n}];"
            f"[f{n}]scale={fw}:{fh}:flags=lanczos{color},crop='min(iw,{W})':'min(ih,{H})':"
            f"x='min(max(iw*{fx}-ow/2,0),iw-ow)':y='min(max(ih*{fy}-oh/2,0),ih-oh)'[t{n}];"
            f"[b{n}][t{n}]overlay=(W-w)/2:(H-h)/2")


def graph(plan, total):
    """Возвращает (входы, цепочки видео, цепочки звука)."""
    fps, (W, H) = plan["fps"], plan["size"]
    inputs, video, audio = [], [], []
    for n, c in enumerate(plan["clips"]):
        c["n"] = n
        info = probe(c["file"])
        first = c["frames"][0][0] if c["frames"] == sorted(c["frames"]) else 0
        last = max(b for _, b in c["frames"])
        inputs += ["-ss", f"{first / fps:.6f}", "-t", f"{(last - first) / fps + 0.5:.6f}", "-i", c["file"]]
        pieces = c["frames"]
        count = sum(b - a for a, b in pieces)
        ordered = pieces == sorted(pieces) and all(x[1] <= y[0] for x, y in zip(pieces, pieces[1:]))
        if not ordered:
            raise UserError("куски keep должны идти по порядку и не перекрываться. "
                            "Чтобы поменять порядок, добавьте тот же файл ещё одним клипом")
        pick = "+".join(f"between(n,{a - first},{b - first - 1})" for a, b in pieces)
        v = f"[{n}:v:0]fps={fps}:start_time=0,select='{pick}',setpts=N/{fps}/TB,"
        if info["video"]["hdr"]:
            if has_filter("zscale") and has_filter("tonemap"):
                v += ("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:desat=0,"
                      "zscale=t=bt709:m=bt709:r=tv,format=yuv420p,")
            else:
                raise UserError("видео снято в HDR, а в вашем ffmpeg нет фильтра zscale: цвета будут блёклыми. "
                                "Поставьте полную сборку ffmpeg или снимайте с выключенным HDR")
        v += fit_chain(c, info, plan["size"])
        video.append(f"{v},setsar=1,format=yuv420p[v{n}]")
        length = count / fps
        if info["audio"]:
            # режем по отсчётам, а не через aselect: в ffmpeg 8.0 он пропускает весь звук
            one, k = RATE // fps, len(pieces)
            audio.append(f"[{n}:a:0]aresample={RATE}:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                         f"apad=whole_dur={(last - first) / fps:.6f},asplit={k}" + "".join(f"[s{n}_{i}]" for i in range(k)))
            for i, (x, y) in enumerate(pieces):  # 5 мс плавного входа и выхода убирают щелчки на склейках
                audio.append(f"[s{n}_{i}]atrim=start_sample={(x - first) * one}:end_sample={(y - first) * one},asetpts=PTS-STARTPTS,"
                             f"afade=t=in:d=0.005,afade=t=out:st={(y - x) / fps - 0.005:.6f}:d=0.005[p{n}_{i}]")
            audio.append("".join(f"[p{n}_{i}]" for i in range(k)) + f"concat=n={k}:v=0:a=1[a{n}]")
        else:
            audio.append(f"anullsrc=r={RATE}:cl=stereo,aformat=sample_fmts=fltp,atrim=duration={length:.6f}[a{n}]")
    m = len(plan["clips"])
    tail = ["".join(f"[v{i}]" for i in range(m)) + f"concat=n={m}:v=1:a=0"]
    spans = zoom_flags(plan["clips"], fps)
    if spans and plan["punch"] > 1:
        flag = "+".join(f"between(on,{a},{b})" for a, b in spans)
        tail.append(f"zoompan=z='1+{plan['punch'] - 1:.3f}*({flag})':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)*0.35':d=1:s={W}x{H}:fps={fps}")
    if plan["lut"]:
        # 10 бит: точнее, и обычный gbrp в ffmpeg 8.0 портит полосу у правого края
        tail.append(f"scale=in_color_matrix=bt709:in_range=tv,format=gbrp10le,lut3d=file={esc_path(plan['lut'])},"
                    "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p")
    video.append(",".join(tail) + "[vc]")
    voice = "".join(f"[a{i}]" for i in range(m)) + f"concat=n={m}:v=0:a=1,highpass=f=70"
    if plan["music"]:
        inputs += ["-stream_loop", "-1", "-i", plan["music"]]
        dur = total / fps
        audio.append(voice + ",asplit[vo][key]")
        audio.append(f"[{m}:a:0]aresample={RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=duration={dur:.6f},"
                     f"volume={plan['music_volume']},afade=t=out:st={max(0, dur - 1.5):.3f}:d=1.5[mu]")
        audio.append("[mu][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=350[duck]")
        audio.append("[vo][duck]amix=inputs=2:duration=first:normalize=0[am]")
    else:
        audio.append(voice + "[am]")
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
    inputs, video, audio = graph(plan, total)
    words = captions.on_timeline(plan["clips"], fps)
    text = captions.build(plan, words, seconds)
    if text and not has_filter("ass"):
        raise UserError("в вашем ffmpeg нет фильтра ass (libass), титры не нарисовать. "
                        "macOS: brew install ffmpeg-full. Или соберите без титров, заголовка и призыва")
    log("Измеряю громкость…")
    norm = loudness(inputs, audio, plan["loudness"])
    out = os.path.abspath(plan["output"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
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
        track = "AA/V" if probe(c["file"])["audio"] else "V   "
        for a, b in c["frames"]:
            n += 1
            lines += [f"{n:03d}  AX       {track}  C        {tc(a)} {tc(b)} {tc(pos)} {tc(pos + b - a)}",
                      f"* FROM CLIP NAME: {os.path.basename(c['file'])}", ""]
            pos += b - a
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path
