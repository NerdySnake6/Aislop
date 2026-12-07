#!/usr/bin/env python3
"""
Сборка вертикального ролика для «Кубка нейроконтента» одной командой.

    python3 build_video.py project.json

Делает: 1080x1920, 30 fps, H.264, AAC 320 кбит/с (требования олимпиады),
хук сверху в начале, субтитры под каждую фразу голоса, слоган в финале,
музыку тише под голосом, плавные вход/выход.

Требуется только ffmpeg (4.4+) и Python 3.8+. Описание project.json — в README.md.
"""
import json, os, re, subprocess, sys, tempfile, textwrap

W, H, FPS = 1080, 1920, 30
# Безопасная зона Reels/Shorts: интерфейс закрывает всё выше y=230, ниже y=1440
# и правые 230 px — текст держим внутри, центр по x = (60 + 850) / 2.
SAFE_TOP, SAFE_BOTTOM, SAFE_CX2 = 250, 1420, 910


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("ОШИБКА ffmpeg:\n" + " ".join(cmd) + "\n" + r.stderr[-3000:])
    return r


def duration(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path])
    return float(r.stdout.strip())


def silences(path, noise_db=-35, min_len=0.2):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af",
                        f"silencedetect=n={noise_db}dB:d={min_len}", "-f", "null", "-"],
                       capture_output=True, text=True)
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(st, en))


def split_voice(path, n):
    """Делит один файл озвучки на n фраз по n-1 самым длинным паузам."""
    total = duration(path)
    sil = [s for s in silences(path) if s[0] > 0.3 and s[1] < total - 0.1]
    cuts = sorted(sorted(sil, key=lambda s: s[1] - s[0], reverse=True)[:max(0, n - 1)])
    if len(cuts) < n - 1:
        sys.exit(f"В озвучке найдено только {len(cuts)+1} фраз, а сцен с голосом {n}. "
                 "Добавьте паузы между фразами или уменьшите lines в сценах.")
    bounds, start = [], 0.0
    for a, b in cuts:
        bounds.append((max(0, start - 0.05), a + 0.05))
        start = b
    bounds.append((max(0, start - 0.05), total))
    return bounds


def esc(path):
    return path.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def wrap(text, width):
    lines = []
    for part in text.split("\n"):
        lines += textwrap.wrap(part, width) or [""]
    return lines


def text_filters(lines, font, size, y0, color, t0, t1, tmp, box=False, border=6, fade=0.0):
    """Каждую строку рисуем отдельно и центрируем (работает в любом ffmpeg)."""
    out, lh = [], int(size * 1.3)
    for i, line in enumerate(lines):
        tf = os.path.join(tmp, f"t{abs(hash((line, t0, i)))}.txt")
        open(tf, "w", encoding="utf-8").write(line)
        f = (f"drawtext=fontfile='{esc(font)}':textfile='{esc(tf)}':fontsize={size}:"
             f"fontcolor={color}:x=({SAFE_CX2}-text_w)/2:y={y0 + i * lh}:enable='between(t,{t0:.2f},{t1:.2f})'")
        if box:
            f += ":box=1:boxcolor=black@0.45:boxborderw=18"
        else:
            f += f":borderw={border}:bordercolor=black@0.8"
        if fade:
            f += f":alpha='min(1,(t-{t0:.2f})/{fade})'"
        out.append(f)
    return out, len(lines) * lh


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cfg_path = os.path.abspath(sys.argv[1])
    base = os.path.dirname(cfg_path)
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    p = lambda x: x if os.path.isabs(x) else os.path.join(base, x)

    here = os.path.dirname(os.path.abspath(__file__))
    font = p(cfg.get("font", os.path.join(here, "Montserrat-ExtraBold.ttf")))
    scenes = cfg["scenes"]
    out = p(cfg.get("output", "final.mp4"))
    tmp = tempfile.mkdtemp(prefix="build_")

    # --- голос: общий файл, делим на фразы; или файл на сцену ---
    phrases = [[] for _ in scenes]          # список (файл, начало, конец) по сценам
    if cfg.get("voice"):
        need = sum(s.get("lines", 1) for s in scenes)
        bounds = iter(split_voice(p(cfg["voice"]), need))
        for i, s in enumerate(scenes):
            for _ in range(s.get("lines", 1)):
                a, b = next(bounds)
                phrases[i].append((p(cfg["voice"]), a, b))
    for i, s in enumerate(scenes):
        if s.get("voice"):
            phrases[i] = [(p(s["voice"]), 0.0, duration(p(s["voice"])))]

    # --- тайминг сцен ---
    lead, gap, tail = 0.25, 0.2, 0.45
    t, plan = 0.0, []
    for i, s in enumerate(scenes):
        clip = p(s["clip"])
        cd = duration(clip)
        speech = sum(b - a for _, a, b in phrases[i]) + gap * max(0, len(phrases[i]) - 1)
        d = s.get("duration") or max(min(cd, cfg.get("max_scene", 6.0)),
                                     lead + speech + tail if phrases[i] else 0)
        d = max(d, 1.0)
        slow = max(1.0, d / cd)
        if slow > 1.6:
            print(f"! Сцена {i+1}: клип {cd:.1f} c растянут в {slow:.1f} раза — лучше сократить фразу")
        plan.append(dict(clip=clip, start=t, dur=d, slow=slow))
        t += d
    total = t
    if total > 60:
        print(f"! ВНИМАНИЕ: ролик {total:.1f} c — больше 60 c, сократите сцены")

    # --- видео: нормализуем и склеиваем ---
    parts = []
    for i, pl in enumerate(plan):
        o = os.path.join(tmp, f"c{i}.mp4")
        run(["ffmpeg", "-y", "-v", "error", "-i", pl["clip"], "-an", "-vf",
             f"setpts={pl['slow']:.4f}*PTS,scale={W}:{H}:force_original_aspect_ratio=increase,"
             f"crop={W}:{H},fps={FPS},format=yuv420p,tpad=stop_mode=clone:stop_duration=2",
             "-t", f"{pl['dur']:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", o])
        parts.append(o)
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w").write("".join(f"file '{x}'\n" for x in parts))
    joined = os.path.join(tmp, "joined.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined])

    # --- текст ---
    vf = []
    sub_size = cfg.get("subtitle_size", 54)
    if cfg.get("hook"):
        f, _ = text_filters(wrap(cfg["hook"], 16), font, cfg.get("hook_size", 68), SAFE_TOP,
                            "white", 0.15, cfg.get("hook_seconds", 3.0), tmp)
        vf += f
    audio_in, delays = [], []
    for i, (s, pl) in enumerate(zip(scenes, plan)):
        tt = pl["start"] + lead
        subs = s.get("subtitle")
        subs = subs if isinstance(subs, list) else ([subs] if subs else [])
        for k, (vfile, a, b) in enumerate(phrases[i]):
            seg = os.path.join(tmp, f"v{i}_{k}.wav")
            run(["ffmpeg", "-y", "-v", "error", "-i", vfile, "-ss", f"{a:.3f}", "-to", f"{b:.3f}",
                 "-af", "afade=t=in:d=0.02", "-ar", "48000", "-ac", "2", seg])
            audio_in.append(seg); delays.append(tt)
            if k < len(subs) and subs[k]:
                lines = wrap(subs[k], 20)
                y = SAFE_BOTTOM - int(sub_size * 1.3) * len(lines)
                f, _ = text_filters(lines, font, sub_size, y, "white", tt, tt + (b - a) + 0.15, tmp, box=True)
                vf += f
            tt += (b - a) + gap
        if not phrases[i] and subs:              # субтитр без голоса — на всю сцену
            lines = wrap(subs[0], 20)
            y = SAFE_BOTTOM - int(sub_size * 1.3) * len(lines)
            f, _ = text_filters(lines, font, sub_size, y, "white", pl["start"] + 0.2,
                                pl["start"] + pl["dur"] - 0.1, tmp, box=True)
            vf += f
    if cfg.get("slogan"):
        last = plan[-1]
        st = last["start"] + cfg.get("slogan_delay", 0.3)
        f, _ = text_filters(wrap(cfg["slogan"], 16), font, cfg.get("slogan_size", 70),
                            H // 2 - 300, "white", st, total + 1, tmp, fade=0.5)
        vf += f
    vf += ["fade=t=in:st=0:d=0.4", f"fade=t=out:st={total-0.8:.2f}:d=0.8"]

    # --- звук ---
    inputs = ["-i", joined]
    fc, mix = [], []
    idx = 1
    if cfg.get("music"):
        inputs += ["-stream_loop", "-1", "-i", p(cfg["music"])]
        mv = cfg.get("music_volume", 0.3)
        fc.append(f"[{idx}:a]atrim=0:{total:.3f},volume={mv},afade=t=in:d=0.6,"
                  f"afade=t=out:st={total-1.5:.2f}:d=1.5,aresample=48000[m]")
        mix.append("[m]"); idx += 1
    for k, (seg, d) in enumerate(zip(audio_in, delays)):
        inputs += ["-i", seg]
        ms = int(d * 1000)
        fc.append(f"[{idx}:a]adelay={ms}|{ms},volume={cfg.get('voice_volume', 1.35)}[a{k}]")
        mix.append(f"[a{k}]"); idx += 1
    vff = os.path.join(tmp, "vf.txt")
    if mix:
        fc.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest,"
                  f"alimiter=limit=0.95,apad,atrim=0:{total:.3f}[a]")
    open(vff, "w", encoding="utf-8").write(
        "[0:v]" + ",".join(vf) + "[v]" + (";" + ";".join(fc) if fc else ""))
    cmd = ["ffmpeg", "-y", "-v", "error"] + inputs + ["-filter_complex_script", vff,
           "-map", "[v]"]
    cmd += ["-map", "[a]"] if mix else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-t", f"{total:.3f}",
            "-movflags", "+faststart", out]
    run(cmd)

    # --- проверка требований ---
    r = run(["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_type,width,height,r_frame_rate,bit_rate:format=duration",
             "-of", "json", out])
    info = json.loads(r.stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), {})
    dur = float(info["format"]["duration"])
    fps = eval(v["r_frame_rate"])
    ab = int(a.get("bit_rate", 0)) // 1000
    ok = lambda c: "OK" if c else "НЕ СООТВЕТСТВУЕТ"
    print(f"\nГотово: {out}")
    print(f"  Разрешение {v['width']}x{v['height']}  {ok(v['width']==1080 and v['height']==1920)}")
    print(f"  Кадров/с   {fps:.0f}            {ok(fps>=24)}")
    print(f"  Длина      {dur:.1f} c         {ok(dur<=60)}")
    print(f"  Аудио      {ab} кбит/с      {ok(ab>=192)}")
    if ab < 192:
        # тихий/простой звук сжимается сильнее заданного битрейта — делаем MOV с несжатым звуком
        mov = os.path.splitext(out)[0] + ".mov"
        run(["ffmpeg", "-y", "-v", "error", "-i", out, "-c:v", "copy", "-c:a", "pcm_s16le", mov])
        print(f"  → Аудио ниже 192 кбит/с, поэтому сделан запасной файл {mov}\n"
              f"    (несжатый звук 1536 кбит/с, формат MOV разрешён правилами) — сдавайте его.")


if __name__ == "__main__":
    main()
