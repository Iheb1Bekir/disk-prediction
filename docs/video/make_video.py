#!/usr/bin/env python3
"""Render the P01 LinkedIn video: 1080x1350 (4:5), 30 fps, ~70 s, H.264 + AAC, natural voice-over and .srt captions.

Every screen is a real screenshot of the project and every number is a measured result of
results/runs/full-20261202T202443Z. The music is synthesised here; the voice is a Microsoft neural voice
fetched through edge-tts (online, cached in build/voice).
Usage: python -I docs/video/make_video.py      (needs ffmpeg on PATH and Windows fonts)
"""
import os
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
IMG = os.path.join(ROOT, "docs", "report", "img")
BUILD = os.path.join(HERE, "build")
W, H, FPS, T_END = 1080, 1350, 30, 58.0
CYAN, VIOLET, WHITE, MUTED, GREEN, RED = (34, 211, 238), (167, 139, 250), (241, 245, 249), (148, 163, 184), (52, 211, 153), (251, 113, 133)
FONTS = "C:/Windows/Fonts/"
BOLD, SEMI, MONO, MONOB = "segoeuib.ttf", "seguisb.ttf", "consola.ttf", "consolab.ttf"
_fonts, _text, _src, _masks = {}, {}, {}, {}


def font(name, size):
    if (name, size) not in _fonts:
        _fonts[(name, size)] = ImageFont.truetype(FONTS + name, size)
    return _fonts[(name, size)]


def text(segs, size, fname=BOLD, color=WHITE, cache=True):
    if isinstance(segs, str):
        segs = [(segs, color)]
    key = (tuple(segs), size, fname)
    if cache and key in _text:
        return _text[key]
    f = font(fname, size)
    widths = [f.getlength(s) for s, _ in segs]
    asc, desc = f.getmetrics()
    im = Image.new("RGBA", (int(sum(widths)) + 6, asc + desc + 6), (0, 0, 0, 0))
    d, x = ImageDraw.Draw(im), 3
    for (s, c), sw in zip(segs, widths):
        d.text((x, 3), s, font=f, fill=c + (255,))
        x += sw
    if cache:
        _text[key] = im
    return im


def kicker(s):
    return text(s, 27, MONOB, CYAN)


def ease(k):
    k = min(1.0, max(0.0, k))
    return 1 - (1 - k) ** 3


def fade(layer, k):
    if k >= 1:
        return layer
    out = layer.copy()
    out.putalpha(layer.getchannel("A").point(lambda v: int(v * k)))
    return out


def put(lay, layer, x, y, lt, t0, dur=0.45, dy=34, out_at=None):
    k = ease((lt - t0) / dur)
    if out_at is not None and lt > out_at:
        k *= max(0.0, 1 - (lt - out_at) / 0.3)
    if k <= 0:
        return
    if x == "c":
        x = (W - layer.width) // 2
    lay.alpha_composite(fade(layer, k), (int(x), int(y + (1 - k) * dy)))


def chip(label, color=CYAN, size=30):
    f = font(SEMI, size)
    w, h = int(f.getlength(label)) + 44, size + 28
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=(15, 23, 42, 235), outline=color + (210,), width=2)
    d.text((22, (h - size) // 2 - size // 6), label, font=f, fill=WHITE + (255,))
    return im


def chips(lay, labels, y, lt, t0, step=0.22, size=30, color=CYAN, maxw=980, times=None):
    ims = [chip(s, color, size) for s in labels]
    rows, row, wsum = [], [], 0
    for im in ims:
        if row and wsum + im.width + 14 > maxw:
            rows.append(row)
            row, wsum = [], 0
        row.append(im)
        wsum += im.width + 14
    rows.append(row)
    i = 0
    for r, row in enumerate(rows):
        x = (W - (sum(im.width for im in row) + 14 * (len(row) - 1))) // 2
        for im in row:
            put(lay, im, x, y + r * (im.height + 14), lt, times[i] if times else t0 + step * i)
            x += im.width + 14
            i += 1


def check_icon(size=42):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, size - 3, size - 3], outline=GREEN + (255,), width=3)
    d.line([(size * .28, size * .52), (size * .44, size * .68), (size * .74, size * .34)], fill=GREEN + (255,), width=4, joint="curve")
    return im


CHECK = None


def bullet(lay, segs, y, lt, t0, size=36, x=90, icon=True):
    if icon:
        put(lay, CHECK, x, y + size * 0.18, lt, t0)
    put(lay, text(segs, size, SEMI), x + (62 if icon else 0), y, lt, t0)


def source(path, w, h, mode="cover", crop=None):
    key = (path, w, h, mode, crop)
    if key not in _src:
        im = Image.open(path).convert("RGB")
        if crop:
            im = im.crop(crop)
        tw, th = int(w * 1.15), int(h * 1.15)
        if mode == "cover":
            s = max(tw / im.width, th / im.height)
            im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
        else:
            s = min(tw / im.width, th / im.height) * 0.94
            im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
            bg = Image.new("RGB", (tw, th), (255, 255, 255))
            bg.paste(im, ((tw - im.width) // 2, (th - im.height) // 2))
            im = bg
        _src[key] = im
    return _src[key]


def masks(w, h):
    if (w, h) not in _masks:
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], 24, fill=255)
        g = Image.new("RGBA", (w + 120, h + 120), (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle([60, 60, w + 59, h + 59], 30, fill=CYAN + (90,))
        _masks[(w, h)] = (m, g.filter(ImageFilter.GaussianBlur(28)))
    return _masks[(w, h)]


def card(lay, path, box, lt, t0, dur_scene, mode="cover", crop=None, pan=(0.5, 0.0, 0.5, 0.25), out_at=None):
    x, y, w, h = box
    k = ease((lt - t0) / 0.55)
    if out_at is not None and lt > out_at:
        k *= max(0.0, 1 - (lt - out_at) / 0.35)
    if k <= 0:
        return
    src = source(path, w, h, mode, crop)
    p = min(1.0, max(0.0, (lt - t0) / max(0.1, dur_scene - t0)))
    sc = 1.12 - 0.08 * p
    cw, ch = w * sc, h * sc
    fx, fy = pan[0] + (pan[2] - pan[0]) * p, pan[1] + (pan[3] - pan[1]) * p
    left, top = (src.width - cw) * fx, (src.height - ch) * fy
    view = src.resize((w, h), Image.BILINEAR, box=(left, top, left + cw, top + ch)).convert("RGBA")
    m, glow = masks(w, h)
    view.putalpha(m if k >= 1 else m.point(lambda v: int(v * k)))
    yy = int(y + (1 - k) * 40)
    lay.alpha_composite(fade(glow, k), (x - 60, yy - 60))
    lay.alpha_composite(view, (x, yy))


# ------------------------------------------------------------------ voice-over (Microsoft neural voice via edge-tts)
SR = 44100
VOICE_NAME = "en-US-AndrewMultilingualNeural"
# (scene, text, rate, pitch, volume, pause before in s): prosody changes line by line make the voice rise and fall
VO_LINES = [
    (0, "Hard drives fail. Every single day.", "-6%", "-2Hz", "+0%", 0.0),
    (0, "So... what if we could see it coming, a whole week before it happens?", "+0%", "+3Hz", "+0%", 0.35),
    (1, "Three point seven million daily health records. Forty-one thousand drives. Ninety days. "
        "And only two hundred and sixty-four failures.", "+4%", "+0Hz", "+0%", 0.0),
    (1, "A needle... in a haystack.", "-8%", "-3Hz", "+0%", 0.3),
    (2, "So we built the whole pipeline, end to end, and it runs with one single command.", "+6%", "+3Hz", "+0%", 0.0),
    (2, "HDFS. MapReduce. Iceberg. Machine learning.", "+8%", "+1Hz", "+0%", 0.25),
    (3, "Two MapReduce jobs in Java, on YARN. Every record checked, zero rejected. "
        "And seven-day failure labels, with zero leakage.", "+3%", "+0Hz", "+0%", 0.0),
    (4, "Everything lands in an Apache Iceberg lakehouse, with snapshots, so we can literally travel back in time.",
     "+0%", "+2Hz", "+0%", 0.0),
    (5, "Then comes the real test.", "-5%", "-2Hz", "+0%", 0.0),
    (5, "A random forest, on weeks it has never seen before.", "+0%", "+0Hz", "+0%", 0.2),
    (5, "Two hundred and six times better than the baseline.", "-6%", "+5Hz", "+10%", 0.45),
    (6, "And no, we didn't cheat.", "+2%", "+2Hz", "+0%", 0.0),
    (6, "Chronological split. Drives the model never saw. Two full runs, and exactly zero differences.",
     "+4%", "+0Hz", "+0%", 0.2),
    (7, "Then we turned it into a tool you can actually use: a risk console that shows which drives to check first.",
     "+4%", "+2Hz", "+0%", 0.0),
    (7, "Portfolio, report, slides: all public on GitHub.", "+4%", "+1Hz", "+0%", 0.25),
    (8, "Link in the comments.", "+0%", "+1Hz", "+0%", 0.3),
    (8, "So tell me... what would you predict next?", "-4%", "+4Hz", "+0%", 0.4),
]
VOICE = WAVE = None
CUES, SUBS = {}, []


def cue(scene, key, default):
    return CUES.get((scene, key), default)


def synth(i, text, rate, pitch, volume):
    """Synthesise one line (cached in build/voice); return mono audio and [(seconds, word)]."""
    import asyncio
    import hashlib
    import json
    vdir = os.path.join(BUILD, "voice")
    os.makedirs(vdir, exist_ok=True)
    key = hashlib.sha1(f"{VOICE_NAME}|{text}|{rate}|{pitch}|{volume}".encode()).hexdigest()[:10]
    mp3, js = os.path.join(vdir, f"{i:02d}_{key}.mp3"), os.path.join(vdir, f"{i:02d}_{key}.json")
    if not (os.path.exists(mp3) and os.path.exists(js)):
        import edge_tts

        async def run():
            com = edge_tts.Communicate(text, VOICE_NAME, rate=rate, pitch=pitch, volume=volume, boundary="WordBoundary")
            words = []
            with open(mp3, "wb") as f:
                async for ch in com.stream():
                    if ch["type"] == "audio":
                        f.write(ch["data"])
                    elif ch["type"] == "WordBoundary":
                        words.append((ch["offset"] / 1e7, ch["text"]))
            return words

        import time
        for attempt in range(5):  # the free service sometimes closes the connection: retry with back-off
            try:
                words = asyncio.run(run())
                break
            except Exception as exc:
                if attempt == 4:
                    raise
                print(f"line {i}: {type(exc).__name__}, retry in {3 * 2 ** attempt} s", flush=True)
                time.sleep(3 * 2 ** attempt)
        with open(js, "w", encoding="utf-8") as f:
            json.dump(words, f)
    with open(js, encoding="utf-8") as f:
        words = json.load(f)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32).astype(np.float64)
    loud = np.nonzero(np.abs(a) > 0.02 * np.abs(a).max())[0]
    s0, s1 = max(0, loud[0] - int(0.03 * SR)), min(len(a), loud[-1] + int(0.15 * SR))
    return a[s0:s1], [(w - s0 / SR, t) for w, t in words]


def movavg(x, k):
    c = np.cumsum(np.insert(x, 0, 0.0))
    y = (c[k:] - c[:-k]) / k
    return np.pad(y, (k // 2, len(x) - len(y) - k // 2), mode="edge")


RATE_BOOST = 10  # every line a little faster: tighter pacing for social video


def plan_voice(min_durs, lead=0.25, tail=0.45):
    """Time every scene to its spoken lines; build the voice track, the word cues and the subtitles."""
    global VOICE
    clips = [(sc, gap, text) + synth(i, text, f"{int(r.rstrip('%')) + RATE_BOOST:+d}%", p, v) for i, (sc, text, r, p, v, gap) in enumerate(VO_LINES)]
    bounds, placed, t = [], [], 0.0
    for s, mind in enumerate(min_durs):
        cur, n = lead, 0
        for sc, gap, text, audio, words in clips:
            if sc != s:
                continue
            cur += gap
            CUES[(s, f"line{n}")] = cur
            for off, w in words:
                CUES.setdefault((s, w.lower().strip(".,?!:;…")), cur + off)
            placed.append((t + cur, audio))
            SUBS.append((t + cur, t + cur + len(audio) / SR, text))
            cur += len(audio) / SR
            n += 1
        dur = max(mind, cur + (tail if s < len(min_durs) - 1 else 2.4))
        bounds.append((t, t + dur))
        t += dur
    VOICE = np.zeros(int(t * SR))
    for st, audio in placed:
        a = int(st * SR)
        VOICE[a:a + len(audio)] += audio[:len(VOICE) - a]
    dry = VOICE.copy()  # a little room (three early reflections) so the voice does not sound boxed in
    for dl, g in [(0.023, 0.10), (0.041, 0.07), (0.067, 0.045)]:
        k = int(dl * SR)
        VOICE[k:] += g * dry[:-k]
    VOICE /= np.abs(VOICE).max() + 1e-9
    return bounds, t


BARS = 31
SHAPE = np.exp(-np.linspace(-1.7, 1.7, BARS) ** 2)
_bars = np.zeros(BARS)
_brng = np.random.default_rng(3)


def wave_levels():
    hop = SR // FPS
    n = len(VOICE) // hop
    rms = np.sqrt(np.mean(VOICE[:n * hop].reshape(n, hop) ** 2, axis=1))
    ref = np.percentile(rms[rms > 1e-3], 90) if (rms > 1e-3).any() else 1.0
    return np.clip(rms / ref, 0, 1.15)


def draw_wave(fr, i):
    """Equaliser bars that move with the voice."""
    global _bars
    lv = WAVE[i] if i < len(WAVE) else 0.0
    _bars = np.maximum(lv * SHAPE * (0.5 + 0.5 * _brng.random(BARS)), _bars * 0.7)
    d = ImageDraw.Draw(fr)
    bw, gap, cy, hmax = 8, 7, 1262, 36
    x0 = (W - (BARS * bw + (BARS - 1) * gap)) // 2
    for b in range(BARS):
        h = max(2, int(_bars[b] * hmax))
        f = b / (BARS - 1)
        col = tuple(int(CYAN[c] * (1 - f) + VIOLET[c] * f) for c in range(3)) + (255,)
        x = x0 + b * (bw + gap)
        d.rounded_rectangle([x, cy - h, x + bw, cy + h], 4, fill=col)


# ------------------------------------------------------------------ scenes (lay, local time, duration)
def s_hook(lay, lt, d):
    put(lay, text("Hard drives fail.", 100), "c", 360, lt, 0.2)
    put(lay, text("Every day, in every data centre.", 58, SEMI, MUTED), "c", 490, lt, cue(0, "every", 1.0))
    q = cue(0, "line1", 2.0)
    put(lay, text("Can we see it coming", 84), "c", 690, lt, q)
    put(lay, text([("7 days", CYAN), (" before?", WHITE)], 116), "c", 790, lt, cue(0, "week", q + 0.6) - 0.1)


def s_data(lay, lt, d):
    put(lay, kicker("THE DATA · BACKBLAZE DRIVE STATS · Q1 2025"), "c", 250, lt, 0.0)
    c3 = cue(1, "three", 0.3)
    v = int(round(3741472 * ease((lt - c3) / 1.8)))
    put(lay, text(f"{v:,}", 150, MONOB, CYAN, cache=False), "c", 320, lt, 0.1, dy=0)
    put(lay, text("daily SMART records", 56, SEMI, MUTED), "c", 520, lt, c3 + 0.4)
    times = [cue(1, "forty-one", cue(1, "forty", 1.9)), cue(1, "ninety", 2.2), cue(1, "two", 2.5)]
    chips(lay, ["41,756 drives", "90 days", "264 failures"], 650, lt, 0, size=40, times=times)
    n = cue(1, "line1", 3.2)
    put(lay, text([("Only ", WHITE), ("0.05%", RED), (" of disk-days come", WHITE)], 54), "c", 850, lt, n)
    put(lay, text("right before a failure.", 54), "c", 930, lt, n + 0.2)


def s_arch(lay, lt, d):
    put(lay, kicker("THE PIPELINE"), "c", 165, lt, 0.0)
    put(lay, text("One command.", 82), "c", 205, lt, 0.1)
    put(lay, text([("Full ", WHITE), ("Big Data", CYAN), (" stack.", WHITE)], 82), "c", 300, lt, 0.3)
    card(lay, os.path.join(IMG, "01_workflow.png"), (60, 450, 960, 560), lt, 0.5, d, mode="contain", pan=(0.5, 0.5, 0.5, 0.5))
    chips(lay, ["HDFS", "MapReduce · Java", "YARN", "Apache Iceberg", "Spark SQL", "scikit-learn", "Docker"], 1060, lt,
          cue(2, "line1", 1.3), step=0.28)


def s_mr(lay, lt, d):
    put(lay, kicker("HADOOP MAPREDUCE · JAVA"), "c", 165, lt, 0.0)
    put(lay, text("2 MapReduce jobs", 80), "c", 205, lt, 0.1)
    put(lay, text([("running on ", WHITE), ("YARN", CYAN)], 80), "c", 298, lt, min(1.2, cue(3, "yarn", 0.3)))
    card(lay, os.path.join(IMG, "ui_08_yarn_app_mr1.png"), (60, 440, 960, 520), lt, 0.5, d, pan=(0.0, 0.0, 0.6, 0.3))
    bullet(lay, [("MR1  ", CYAN), ("3,741,472 records validated · 0 rejected", WHITE)], 1005, lt, cue(3, "every", 1.6), icon=False)
    bullet(lay, [("MR2  ", VIOLET), ("secondary sort → 7-day features", WHITE)], 1070, lt,
           cue(3, "seven-day", cue(3, "seven", 2.2)), icon=False)
    bullet(lay, "leakage-free labels · 12 JUnit tests", 1135, lt, cue(3, "leakage", 2.8))


def s_ice(lay, lt, d):
    put(lay, kicker("LAKEHOUSE"), "c", 165, lt, 0.0)
    put(lay, text([("Apache ", WHITE), ("Iceberg", CYAN)], 84), "c", 205, lt, 0.1)
    put(lay, text("snapshots · time travel · checks", 52, SEMI, MUTED), "c", 310, lt, 0.3)
    card(lay, os.path.join(IMG, "ui_09_iceberg_hdfs.png"), (60, 430, 960, 520), lt, 0.5, d, pan=(0.0, 0.0, 0.4, 0.4))
    bullet(lay, "2 batches → 2 snapshots of the silver table", 1000, lt, cue(4, "snapshots", 1.5))
    bullet(lay, "VERSION AS OF → 2,454,982 rows back in time", 1068, lt, cue(4, "travel", 2.0))
    bullet(lay, "3,741,472 rows, checked against MapReduce", 1136, lt, cue(4, "time", 2.5) + 0.3)


def s_ml(lay, lt, d):
    put(lay, kicker("MACHINE LEARNING · RANDOM FOREST"), "c", 190, lt, 0.0)
    put(lay, text([("PR-AUC on ", WHITE), ("unseen weeks", CYAN)], 70), "c", 235, lt, 0.1)
    x0, bw, bh = 90, 900, 46
    for i, (label, val, col, t0) in enumerate([("Majority baseline", 0.0005, (100, 116, 139), 0.5),
                                               ("Random forest", 0.108, None, cue(5, "random", 1.2))]):
        y = 410 + i * 170
        put(lay, text(label, 40, SEMI, MUTED), x0, y, lt, t0, dy=0)
        g = ease((lt - t0 - 0.2) / 1.4)
        if g > 0:
            cur = val * g
            put(lay, text(f"{cur:.4f}" if val < 0.01 else f"{cur:.3f}", 40, MONOB, WHITE, cache=False),
                x0 + bw - 150, y, lt, t0, dy=0)
            wbar = max(14, int(bw * cur / 0.108))
            bar = Image.new("RGBA", (wbar, bh), (0, 0, 0, 0))
            if col:
                ImageDraw.Draw(bar).rounded_rectangle([0, 0, wbar - 1, bh - 1], bh // 2, fill=col + (255,))
            else:
                grad = np.linspace(0, 1, wbar)[None, :, None]
                arr = (np.array(CYAN) * (1 - grad) + np.array(VIOLET) * grad).repeat(bh, 0)
                bar = Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
                m = Image.new("L", (wbar, bh), 0)
                ImageDraw.Draw(m).rounded_rectangle([0, 0, wbar - 1, bh - 1], bh // 2, fill=255)
                bar.putalpha(m)
            lay.alpha_composite(bar, (x0, y + 62))
    pop = cue(5, "two", 3.2) - 0.05
    put(lay, text("206×", 230, MONOB, CYAN), "c", 760, lt, pop, dur=0.35, dy=60)
    b = cue(5, "baseline", pop + 0.4)
    put(lay, text("the baseline PR-AUC", 52, SEMI), "c", 1010, lt, b)
    put(lay, text("ROC-AUC 0.90 · top-100 alerts: 30 % precision", 36, SEMI, MUTED), "c", 1100, lt, b + 0.6)


def s_honest(lay, lt, d):
    put(lay, kicker("HONEST EVALUATION"), "c", 230, lt, 0.0)
    put(lay, text("Measured,", 96), "c", 275, lt, 0.1)
    put(lay, text("not marketed.", 96, BOLD, CYAN), "c", 385, lt, cue(6, "cheat", 0.35))
    lines = ["Chronological split + 7-day purge", "Disk-disjoint check: PR-AUC 0.080",
             "19 of 59 failures flagged ≤ 7 days ahead", "2 full runs · 50 checks · 0 differences"]
    a, b, c4 = cue(6, "chronological", 1.0), cue(6, "drives", 1.6), cue(6, "two", 2.8)
    for i, (s, t0) in enumerate(zip(lines, [a, b, (b + c4) / 2, c4])):
        bullet(lay, s, 590 + i * 118, lt, t0, size=40, x=120)


def s_product(lay, lt, d):
    put(lay, kicker("BUILT TO BE USED"), "c", 165, lt, 0.0)
    put(lay, text([("SMART ", WHITE), ("Risk Console", CYAN)], 82), "c", 205, lt, 0.1)
    con, port = os.path.join(BUILD, "console_full.png"), os.path.join(BUILD, "portfolio_full.png")
    sw = cue(7, "line1", 3.4)
    card(lay, con, (60, 370, 960, 600), lt, 0.3, sw + 0.3, crop=(0, 0, 1500, 940), pan=(0.0, 0.0, 0.3, 0.2), out_at=sw - 0.25)
    r = cue(7, "risk", 0.8)
    put(lay, text("The 25 drives to inspect first,", 44, SEMI), "c", 1020, lt, r, out_at=sw - 0.25)
    put(lay, text("built from the real run outputs.", 44, SEMI, MUTED), "c", 1080, lt, r + 0.2, out_at=sw - 0.25)
    card(lay, port, (60, 370, 960, 600), lt, sw, d, crop=(0, 0, 1500, 940), pan=(0.0, 0.0, 0.2, 0.3))
    put(lay, text("Portfolio · report · slides · code", 44, SEMI), "c", 1020, lt, sw + 0.3)
    put(lay, text("all public on GitHub.", 44, SEMI, MUTED), "c", 1080, lt, sw + 0.5)


def s_outro(lay, lt, d):
    put(lay, kicker("ISIMA · BIG DATA PROJECT P01"), "c", 270, lt, 0.0)
    put(lay, text("Iheb BEKIR", 78), "c", 330, lt, 0.2)
    put(lay, text("Med Abderrahmen ESSAFI", 70), "c", 430, lt, 0.45)
    put(lay, text("Code · report · slides · live demo", 44, SEMI, MUTED), "c", 600, lt, 1.0)
    k = ease((lt - 1.3) / 0.5)
    if k > 0:
        box = Image.new("RGBA", (900, 170), (0, 0, 0, 0))
        ImageDraw.Draw(box).rounded_rectangle([0, 0, 899, 169], 24, fill=(15, 23, 42, 235), outline=CYAN + (230,), width=3)
        lay.alpha_composite(fade(box, k), (90, 700))
    put(lay, text("github.com/Iheb1Bekir/", 40, MONO, WHITE), "c", 725, lt, 1.5, dy=0)
    put(lay, text("disk-prediction", 46, MONOB, CYAN), "c", 785, lt, 1.7, dy=0)
    put(lay, text("Data: Backblaze Drive Stats (Q1 2025)", 30, SEMI, MUTED), "c", 930, lt, 2.3)
    put(lay, text("#BigData  #Hadoop  #ApacheIceberg  #MachineLearning", 30, SEMI, VIOLET), "c", 1050, lt, 2.6)
    put(lay, text("What would you predict next?", 44, SEMI), "c", 1115, lt, cue(8, "line1", 3.6))


SCENE_FUNCS = [s_hook, s_data, s_arch, s_mr, s_ice, s_ml, s_honest, s_product, s_outro]
MIN_DURS = [5.0, 6.0, 6.5, 7.5, 6.0, 10.0, 6.0, 6.5, 6.5]
SCENES = []


def background():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.zeros((H, W, 3), np.float32) + np.array([5, 9, 19], np.float32)
    for cx, cy, r, col, a in [(W * .92, -120, 820, VIOLET, .30), (-120, H * .35, 760, CYAN, .18), (W * .5, H * 1.08, 900, (59, 130, 246), .14)]:
        g = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * (r / 2) ** 2))[..., None] * a
        base += g * np.array(col, np.float32)
    bg = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert("RGBA")
    grid = Image.new("RGBA", (W + 54, H + 54), (0, 0, 0, 0))
    d = ImageDraw.Draw(grid)
    for i in range(0, W + 55, 54):
        d.line([(i, 0), (i, H + 54)], fill=CYAN + (16,))
    for j in range(0, H + 55, 54):
        d.line([(0, j), (W + 54, j)], fill=CYAN + (16,))
    prog = np.linspace(0, 1, W)[None, :, None]
    prog = Image.fromarray((np.array(CYAN) * (1 - prog) + np.array(VIOLET) * prog).repeat(8, 0).astype(np.uint8)).convert("RGBA")
    return bg, grid, prog


BG = GRID = PROG = None
TAG_L = TAG_R = None


def render(t):
    fr = BG.copy()
    off = int(t * 14) % 54
    fr.alpha_composite(GRID, (0, 0), (off, off, off + W, off + H))
    fr.alpha_composite(TAG_L, (60, 50))
    fr.alpha_composite(TAG_R, (W - 60 - TAG_R.width, 50))
    for a, b, fn in SCENES:
        if a <= t < b:
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            fn(lay, t - a, b - a)
            k = min(1.0, (t - a) / 0.35, (b - t) / 0.3)
            fr.alpha_composite(fade(lay, max(0.0, k)))
    draw_wave(fr, int(round(t * FPS)))
    d = ImageDraw.Draw(fr)
    d.rectangle([0, H - 8, W, H], fill=(30, 41, 59, 255))
    pw = max(1, int(W * t / T_END))
    fr.paste(PROG.crop((0, 0, pw, 8)), (0, H - 8))
    return fr.convert("RGB")


# ------------------------------------------------------------------ soundtrack (synthesised) and mix
def music_track(T, kick_from, hats_from, riser_at, hit_at):
    n = int(T * SR)
    t = np.arange(n) / SR
    bed, fx = np.zeros(n), np.zeros(n)
    beat = 60 / 96
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]  # Am F C G
    seg = 8 * beat
    for i, st in enumerate(np.arange(0, T, seg)):
        a, b = int(st * SR), min(n, int((st + seg + 0.8) * SR))
        tt = t[a:b] - st
        env = np.minimum(1, tt / 0.9) * np.clip((seg + 0.8 - tt) / 1.0, 0, 1)
        for m in chords[i % 4]:
            for det, octv, amp in [(0, 0, 1), (0.1, 0, .55), (0, 12, .3), (-0.08, -12, .5)]:
                f0 = hz(m + octv) * 2 ** (det / 12)
                bed[a:b] += amp * 0.045 * env * np.sin(2 * np.pi * f0 * tt + 0.4 * np.sin(2 * np.pi * 0.25 * tt))
    rng = np.random.default_rng(7)

    def hit(buf, tb, length, fn):
        a, b = int(tb * SR), min(n, int((tb + length) * SR))
        if 0 <= a < n:
            buf[a:b] += fn(t[a:b] - tb)

    for tb in np.arange(4.0, T - 3.0, beat):
        root = hz(chords[int(tb // seg) % 4][0] - 24)
        hit(bed, tb, 0.5, lambda x, f=root: 0.16 * np.exp(-x * 6) * np.sin(2 * np.pi * f * x))
        if kick_from <= tb < T - 4.5:
            hit(bed, tb, 0.35, lambda x: 0.55 * np.exp(-x * 10) * np.sin(2 * np.pi * (45 * x + 80 / 30 * (1 - np.exp(-30 * x)))))
        if hats_from <= tb < T - 4.5:
            hit(bed, tb + beat / 2, 0.08, lambda x: 0.05 * np.exp(-x * 70) * np.diff(rng.standard_normal(len(x) + 1)))
    a, b = int((riser_at - 1.4) * SR), int(riser_at * SR)
    tt = t[a:b] - (riser_at - 1.4)
    fx[a:b] += 0.10 * (tt / 1.4) ** 2 * np.sin(2 * np.pi * (200 * tt + 400 * tt ** 2))
    hit(fx, hit_at, 1.6, lambda x: 0.7 * np.exp(-x * 2.5) * np.sin(2 * np.pi * 52 * x) + 0.08 * np.exp(-x * 20) * rng.standard_normal(len(x)))
    pk = np.abs(bed).max() + 1e-9
    return bed / pk, fx / pk


def write_mix(path):
    n = int(T_END * SR)
    t = np.arange(n) / SR
    bed, fx = music_track(T_END, SCENES[2][0], SCENES[3][0], SCENES[5][0], SCENES[5][0] + cue(5, "two", 3.2))
    v = np.zeros(n)
    v[:min(n, len(VOICE))] = VOICE[:n] * 0.9
    env = movavg(np.abs(v), int(0.3 * SR))
    ref = np.percentile(env[env > 1e-3], 50) if (env > 1e-3).any() else 1.0
    duck = (1 - 0.72 * np.clip(env / ref, 0, 1)) * np.minimum(1, t / 0.3) * np.clip((T_END - t) / 2.0, 0, 1)
    left = 0.40 * bed * duck + 0.45 * fx + v
    right = 0.40 * np.roll(bed, 280) * duck + 0.45 * fx + v
    pk = max(1.0, max(np.abs(left).max(), np.abs(right).max()) / 0.97)
    pcm = (np.stack([left, right], 1) / pk * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def write_srt(path):
    def ts(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    with open(path, "w", encoding="utf-8") as f:
        for k, (a, b, s) in enumerate(SUBS, 1):
            f.write(f"{k}\n{ts(a)} --> {ts(b)}\n{s}\n\n")


def main():
    global BG, GRID, PROG, TAG_L, TAG_R, CHECK, SCENES, T_END, WAVE
    os.makedirs(BUILD, exist_ok=True)
    bounds, T_END = plan_voice(MIN_DURS)
    SCENES = [(a, b, fn) for (a, b), fn in zip(bounds, SCENE_FUNCS)]
    WAVE = wave_levels()
    BG, GRID, PROG = background()
    TAG_L, TAG_R = text("P01 · SMART LAKEHOUSE", 26, MONOB, CYAN), text("ISIMA · BIG DATA", 26, MONO, MUTED)
    CHECK = check_icon()
    wav = os.path.join(BUILD, "music.wav")
    write_mix(wav)
    write_srt(os.path.join(HERE, "P01_LinkedIn.srt"))
    out = os.path.join(HERE, "P01_LinkedIn.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    sheet_t = [a + 0.85 * (b - a) for a, b, _ in SCENES] + [T_END - 0.5]
    keep = {int(x * FPS) for x in sheet_t}
    poster_i = int((SCENES[5][1] - 0.5) * FPS)
    thumbs = []
    for i in range(int(T_END * FPS)):
        fr = render(i / FPS)
        proc.stdin.write(fr.tobytes())
        if i in keep:
            thumbs.append(fr.resize((216, 270)))
        if i == poster_i:
            fr.save(os.path.join(HERE, "poster.jpg"), quality=88)
    proc.stdin.close()
    proc.wait()
    cs = Image.new("RGB", (216 * 5, 270 * 2))
    for k, im in enumerate(thumbs[:10]):
        cs.paste(im, ((k % 5) * 216, (k // 5) * 270))
    cs.save(os.path.join(BUILD, "contact_sheet.jpg"), quality=85)
    print(f"wrote {out}: {T_END:.1f} s, {os.path.getsize(out) // 1024} KiB, ffmpeg exit {proc.returncode}")
    print("scene starts:", " ".join(f"{a:.1f}" for a, _, _ in SCENES))


if __name__ == "__main__":
    main()
