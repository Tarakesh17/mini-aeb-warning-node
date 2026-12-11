#!/usr/bin/env python3
"""Build the narrated demo video from the raw lab footage.

Pipeline
  1. extract the 1080x596 scene area from the raw clip (drops the baked-in captions)
  2. synthesize the voiceover with edge-tts (neural, free)
  3. render 1920x1080 frames with PIL: live footage left, decision bands right
  4. build a synthetic ambient bed, mix, loudness-normalise, mux

    python3 tools/build_video.py

Requires: ffmpeg, edge-tts, numpy, Pillow, matplotlib. macOS fonts are used when
present, DejaVu otherwise. The committed media/demo.mp4 was built with this file.
"""

from __future__ import annotations

import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / ".build"
VO = BUILD / "vo"
FRAMES = BUILD / "src"
MEDIA = ROOT / "media"
RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else None

W, H, FPS = 1920, 1080, 30
SR = 48000
VO_LEAD = 0.25          # silence before each voiceover line
VO_TAIL = 0.55          # silence after it, before the next card

# ---------------------------------------------------------------- palette
BG = (10, 10, 11)
PANEL = (18, 18, 20)
STROKE = (44, 44, 48)
TEXT = (245, 245, 244)
MUTED = (142, 142, 148)
DIM = (90, 90, 96)
GREEN = (61, 220, 132)
AMBER = (255, 176, 32)
RED = (255, 59, 48)
BLUE = (86, 156, 255)
GREY = (152, 154, 160)
GOLD = (232, 196, 106)

F_DISPLAY = "/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf"
F_MONO = "/System/Library/Fonts/SFNSMono.ttf"
F_BODY = "/System/Library/Fonts/Supplemental/Arial.ttf"
F_BODY_B = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


def _font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)


def disp(size):
    return _font(F_DISPLAY, size)


def mono(size):
    return _font(F_MONO, size)


def body(size, bold=False):
    return _font(F_BODY_B if bold else F_BODY, size)


def text(d, xy, s, f, fill=TEXT, anchor="la", tracking=0):
    if tracking == 0:
        d.text(xy, s, font=f, fill=fill, anchor=anchor)
        return xy[0] + d.textlength(s, font=f)
    x = xy[0]
    if anchor[0] == "m":
        total = sum(d.textlength(c, font=f) for c in s) + tracking * (len(s) - 1)
        x -= total / 2
    elif anchor[0] == "r":
        total = sum(d.textlength(c, font=f) for c in s) + tracking * (len(s) - 1)
        x -= total
    for c in s:
        d.text((x, xy[1]), c, font=f, fill=fill, anchor="l" + anchor[1])
        x += d.textlength(c, font=f) + tracking
    return x


def rrect(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def dot(d, xy, r, fill):
    d.ellipse([xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r], fill=fill)


def grid(d, step=48, color=(21, 21, 24)):
    for x in range(0, W + 1, step):
        d.line([(x, 0), (x, H)], fill=color)
    for y in range(0, H + 1, step):
        d.line([(0, y), (W, y)], fill=color)


def base_frame():
    img = Image.new("RGB", (W, H), BG)
    grid(ImageDraw.Draw(img))
    return img


def chrome(d, idx, total, section):
    """Header and footer shared by every frame."""
    ex = text(d, (70, 44), "MINI AEB", mono(15), MUTED, tracking=4)
    text(d, (ex + 18, 44), "·  RASPBERRY PI  ·  HC-SR04  ·  1k / 2.2k", mono(13), DIM, tracking=2)
    text(d, (W - 70, 44), f"{idx:02d} / {total:02d}   {section.upper()}", mono(13), DIM,
         anchor="ra", tracking=2)
    d.line([(70, 78), (W - 70, 78)], fill=STROKE)
    # y > 900 is reserved for burned-in subtitles


def progress(d, t, total_t):
    x1 = 70 + (W - 140) * min(1.0, t / total_t)
    d.rectangle([70, 1066, W - 70, 1069], fill=(28, 28, 32))
    d.rectangle([70, 1066, int(x1), 1069], fill=GREEN if t / total_t < 0.99 else MUTED)


# ---------------------------------------------------------------- script
# Each section: id, kind, subtitle, and the voiceover line.
# Loop/VO wording is frozen here so the committed SRT and the audio cannot drift.

SECTIONS = [
    # src = exact caption-phase boundaries in the raw clip: 0 / 11.5 / 17.5 /
    # 26.5 / 35.5 / 42.0 / 53.0 / 61.5. Each section shows the footage that the
    # original edit labelled with the same word, so picture and voice agree.
    dict(id="title", kind="title", src=(0.0, 6.0), word="MINI AEB", color=TEXT,
         sub="the perception half of autonomous emergency braking",
         vo="This is a mini AEB node: a Raspberry Pi, an ultrasonic sensor, and a camera."),
    dict(id="why", kind="footage", src=(0.0, 11.5), word="WHY", color=TEXT,
         sub="AEB ends in a brake command · this is what precedes it",
         vo="It measures distance, estimates closing speed, and decides ten times a second "
            "whether a vehicle must brake. AEB ends in a brake command: this is the "
            "perception half."),
    dict(id="chain", kind="image", image="media/architecture.png", word="THE CHAIN", color=TEXT,
         sub="measure → protect → smooth → decide → capture",
         vo="One sensor, one divider, one loop. The HC-SR04 fires a burst and times the echo. "
            "A ten sample window turns that into closing speed; distance over speed gives time "
            "to collision. Then three zones decide."),
    dict(id="wiring", kind="divider", image="hardware/wiring-hc-sr04-divider.png",
         word="THE DIVIDER", color=TEXT,
         sub="5 V echo, 3.3 V logic, 3.44 V node",
         vo="The echo pin swings to five volts; GPIO24 is rated to three point six. A one k and "
            "two point two k divider brings it to three point four four. Order matters: one k on "
            "the echo side, two point two k to ground. Swapped, the node sits at one point five "
            "six volts and every reading becomes four hundred centimetres."),
    dict(id="demo", kind="footage", src=(11.5, 17.5), word="DEMO", color=TEXT,
         sub="ultrasonic + Pi camera, on a desk",
         vo="The loop runs live on the Pi, ten times a second, and logs every decision."),
    dict(id="values", kind="footage", src=(17.5, 26.5), word="VALUES", color=TEXT,
         sub="distance · speed · TTC · zone, ten times a second",
         vo="Distance, speed, TTC and zone, ten times a second. Distance alone is a bad "
            "trigger: harmless at walking pace, lethal at three metres per second."),
    dict(id="safe", kind="footage", src=(26.5, 35.5), word="SAFE", color=GREEN,
         sub="> 100 cm and TTC > 2 s · nothing to do",
         vo="Outside a metre, with more than two seconds to collision, it is safe. Just logging."),
    dict(id="caution", kind="footage", src=(35.5, 42.0), word="CAUTION", color=AMBER,
         sub="≤ 100 cm or TTC < 2 s · first warning",
         vo="Cross a hundred centimetres, or drop under two seconds of TTC, and it warns: caution."),
    dict(id="brake", kind="footage", src=(42.0, 53.0), word="BRAKE", color=RED,
         sub="≤ 40 cm or TTC < 1 s · decision made",
         vo="Under forty centimetres, or TTC under one second, it commands brake. In this run, "
            "that landed at twenty two point six centimetres."),
    dict(id="photo", kind="footage", src=(53.0, 61.5), word="PHOTO", color=TEXT,
         sub="brake event → JPEG + one CSV row",
         vo="The camera captures a frame, and the CSV closes the row: timestamp, distance, speed, "
            "TTC, zone. Sensor and camera on one timeline."),
    dict(id="data", kind="image", image="media/ttc-plot.png", word="THE NUMBERS", color=TEXT,
         sub="calibration first · then the thresholds",
         vo="Every threshold inherits ranging error, so calibration comes first: ruler against "
            "reading at ten, twenty, thirty, fifty and a hundred centimetres. Loop period sets "
            "detection latency."),
    dict(id="outro", kind="outro", src=(0.0, 0.0), word="ONE CAN FRAME AWAY", color=GREEN,
         sub="the actuation half is the next module",
         vo="What is missing is one CAN frame: the command that turns a warning into an actuator. "
            "Code, wiring and the divider maths are in the repository."),
]


# ---------------------------------------------------------------- TTS
def edge_bin():
    """edge-tts binary: $EDGE_TTS, then PATH, then this interpreter's module."""
    import os
    import shutil
    if os.environ.get("EDGE_TTS"):
        return [os.environ["EDGE_TTS"]]
    found = shutil.which("edge-tts")
    if found:
        return [found]
    return [sys.executable, "-m", "edge_tts"]


def ensure_vo():
    VO.mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(SECTIONS):
        mp3 = VO / f"{i:02d}_{s['id']}.mp3"
        wav = VO / f"{i:02d}_{s['id']}.wav"
        sub = VO / f"{i:02d}_{s['id']}.srt"
        if not mp3.exists() or not sub.exists():
            subprocess.run(edge_bin() + ["--voice", "en-IN-NeerjaNeural",
                                         "--rate=+0%", "--text", s["vo"],
                                         "--write-media", str(mp3),
                                         "--write-subtitles", str(sub)], check=True)
        if not wav.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-ar", str(SR),
                            "-ac", "1", str(wav)], check=True)


def wav_dur(p):
    with wave.open(str(p), "rb") as w:
        return w.getnframes() / w.getframerate()


# ---------------------------------------------------------------- frames from the raw clip
def ensure_source():
    if RAW is None:
        raise SystemExit("pass the raw clip: python3 tools/build_video.py '/path/raw.mp4'")
    FRAMES.mkdir(parents=True, exist_ok=True)
    if not list(FRAMES.glob("*.jpg")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(RAW), "-vf",
                        "fps=30,crop=1080:596:0:0", "-q:v", "2", str(FRAMES / "%04d.jpg")],
                       check=True)


class Source:
    def __init__(self):
        self.files = sorted(FRAMES.glob("*.jpg"))
        self.n = len(self.files)
        self.cache = {}

    def frame(self, t):
        idx = max(0, min(self.n - 1, int(round(t * FPS))))
        im = self.cache.get(idx)
        if im is None:
            im = Image.open(self.files[idx]).convert("RGB")
            if len(self.cache) > 90:
                self.cache.clear()
            self.cache[idx] = im
        return im


# ---------------------------------------------------------------- card drawing
def bands_panel(d, active=None, y0=100):
    x0, x1 = 1210, 1860
    rrect(d, (x0, y0, x1, 960), 10, fill=PANEL, outline=STROKE, width=1)
    text(d, (x0 + 26, y0 + 26), "DECISION BANDS", mono(12), MUTED, tracking=3)
    rows = [("SAFE", "> 100 cm and TTC > 2 s", GREEN),
            ("CAUTION", "≤ 100 cm or TTC < 2 s", AMBER),
            ("BRAKE", "≤ 40 cm or TTC < 1 s", RED)]
    y = y0 + 78
    for name, rule, col in rows:
        on = name == active
        rrect(d, (x0 + 24, y, x1 - 24, y + 108), 8,
              fill=(col[0] // 8, col[1] // 8, col[2] // 8) if on else (22, 22, 25),
              outline=col if on else (38, 38, 42), width=2 if on else 1)
        text(d, (x0 + 48, y + 26), name, disp(38), col if on else DIM,
             tracking=2)
        text(d, (x0 + 48, y + 74), rule, mono(12), TEXT if on else DIM)
        y += 124
    text(d, (x0 + 26, y + 22), "TTC = distance ÷ closing speed", mono(14), MUTED)
    text(d, (x0 + 26, y + 46), "window: 10 samples ≈ 1 s", mono(12), DIM)
    d.line([(x0 + 26, y + 84), (x1 - 26, y + 84)], fill=STROKE)
    text(d, (x0 + 26, y + 100), "LOOP PERIOD", mono(11), MUTED, tracking=2)
    text(d, (x0 + 26, y + 118), "0.1 s", disp(44), TEXT)
    text(d, (x0 + 150, y + 140), "10 decisions / second", mono(12), DIM)
    d.line([(x0 + 26, y + 190), (x1 - 26, y + 190)], fill=STROKE)
    text(d, (x0 + 26, y + 206), "AT BRAKE", mono(11), MUTED, tracking=2)
    text(d, (x0 + 26, y + 228), "JPEG + one CSV row", mono(15), TEXT)
    text(d, (x0 + 26, y + 254), "capture limited to one per 3 s", mono(11), DIM)
    return y + 290


def draw_footage_base(section, idx, total, active, total_t):
    img = base_frame()
    d = ImageDraw.Draw(img)
    chrome(d, idx, total, section["id"])
    # scene frame
    rrect(d, (70, 100, 1150, 696), 10, fill=(0, 0, 0), outline=STROKE, width=1)
    # caption column
    col = section["color"]
    text(d, (70, 744), section["id"].upper(), mono(13), col, tracking=3)
    word = section["word"]
    size = 104 if len(word) <= 6 else 74
    text(d, (66, 764), word, disp(size), col)
    text(d, (70, 900), section["sub"], mono(19), MUTED)
    bands_panel(d, active)
    return img


def draw_outro_base(idx, total, total_t):
    img = base_frame()
    d = ImageDraw.Draw(img)
    chrome(d, idx, total, "outro")
    text(d, (70, 250), "ONE CAN", disp(130), TEXT)
    text(d, (70, 380), "FRAME AWAY", disp(130), GREEN)
    d.line([(76, 560), (900, 560)], fill=STROKE, width=2)
    text(d, (76, 584), "the actuation half is the next module", disp(38), TEXT)
    text(d, (76, 650), "warning node → CAN frame → brake actuator", mono(16), MUTED)
    items = [("REPO", "code · wiring · video"), ("LOG", "aeb_log.csv"), ("FRAME", "aeb_brake_*.jpg")]
    x = 76
    for k, v in items:
        rrect(d, (x, 730, x + 330, 830), 8, fill=PANEL, outline=STROKE, width=1)
        text(d, (x + 18, 744), k, mono(11), GREEN, tracking=3)
        text(d, (x + 18, 774), v, mono(15), TEXT)
        x += 350
    text(d, (76, 890), "TTC below one second triggered BRAKE — the camera captured the frame.",
         mono(14), MUTED)
    return img


def draw_image_base(section):
    """A slide above the caption band. The PNG carries its own header."""
    img = Image.new("RGB", (W, H), BG)
    src = Image.open(ROOT / section["image"]).convert("RGB")
    scale = min(W / src.width, 900 / src.height)
    im = src.resize((int(src.width * scale), int(src.height * scale)), Image.LANCZOS)
    img.paste(im, ((W - im.width) // 2, (900 - im.height) // 2))
    return img


def caption_scrim(img, strength=190, start=880, solid=None):
    """Darken the bottom band so white subtitles always have contrast.

    solid = y where the scrim reaches full strength; below that it stays flat.
    """
    solid = H if solid is None else solid
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(ov)
    for y in range(start, H):
        if y >= solid or solid <= start:
            a = strength
        else:
            a = int(strength * ((y - start) / (solid - start)) ** 1.2)
        dd.line([(0, y), (W, y)], fill=(8, 8, 9, a))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def draw_divider_base(idx, total):
    """Large-type divider card: the equation is the hero, the circuit is a sketch."""
    img = base_frame()
    d = ImageDraw.Draw(img)
    chrome(d, idx, total, "wiring")

    text(d, (70, 128), "THE DIVIDER", disp(62), TEXT)
    text(d, (72, 208), "5 V ECHO  →  3.3 V GPIO  ·  A RATIO, NOT A REGULATOR", mono(14), MUTED,
         tracking=2)

    text(d, (70, 268), "V = 5 × 2.2 / (1 + 2.2)", mono(30), MUTED)
    text(d, (66, 312), "3.44 V", disp(104), GREEN)
    text(d, (420, 366), "at GPIO24", mono(20), MUTED)

    # --- circuit sketch
    y = 590
    rrect(d, (60, 520, 330, 668), 10, fill=PANEL, outline=STROKE, width=1)
    text(d, (82, 536), "HC-SR04", disp(26), TEXT)
    text(d, (82, 574), "ECHO pin", mono(13), MUTED)
    text(d, (82, 600), "5 V logic", mono(13), MUTED)
    text(d, (82, 634), "40 kHz burst", mono(11), DIM)

    d.line([(330, y), (420, y)], fill=GREEN, width=3)
    # resistor
    a, b = 420, 560
    pts = [(a, y)]
    seg = (b - a) / 6.0
    for k in range(6):
        pts.append((a + seg * (k + 0.5), y - 16 if k % 2 == 0 else y + 16))
    pts.append((b, y))
    d.line(pts, fill=TEXT, width=3)
    rrect(d, (a + 10, y - 16, b - 10, y + 16), 6, fill=(30, 26, 22), outline=TEXT, width=2)
    for j, c in enumerate([(120, 74, 50), (10, 10, 10), (200, 40, 40)]):
        d.rectangle([a + 24 + j * 16, y - 13, a + 31 + j * 16, y + 13], fill=c)
    text(d, ((a + b) / 2, y - 48), "1 kΩ", mono(18), GOLD, anchor="ma")
    d.line([(b, y), (660, y)], fill=GREEN, width=3)
    dot(d, (660, y), 7, GREEN)
    text(d, (676, y - 40), "3.44 V", disp(28), GREEN)
    d.line([(660, y), (800, y)], fill=GREEN, width=3)

    # 2.2k down to ground
    a2, b2 = y + 20, y + 150
    pts2 = [(660, a2)]
    seg2 = (b2 - a2) / 6.0
    for k in range(6):
        pts2.append((660 - 16 if k % 2 == 0 else 660 + 16, a2 + seg2 * (k + 0.5)))
    pts2.append((660, b2))
    d.line(pts2, fill=TEXT, width=3)
    rrect(d, (644, a2 + 10, 676, b2 - 10), 6, fill=(30, 26, 22), outline=TEXT, width=2)
    for j, c in enumerate([(200, 40, 40), (200, 40, 40), (200, 40, 40)]):
        d.rectangle([648, a2 + 24 + j * 14, 672, a2 + 31 + j * 14], fill=c)
    text(d, (690, (a2 + b2) / 2 - 12), "2.2 kΩ", mono(16), GOLD)
    d.line([(660, b2), (660, b2 + 26)], fill=GREY, width=3)
    for i, wd in enumerate((44, 30, 16)):
        d.line([(660 - wd, b2 + 26 + i * 9), (660 + wd, b2 + 26 + i * 9)], fill=GREY, width=3)

    rrect(d, (800, 520, 1080, 668), 10, fill=PANEL, outline=STROKE, width=1)
    text(d, (822, 536), "GPIO24", disp(26), TEXT)
    text(d, (822, 574), "pin 18", mono(13), MUTED)
    text(d, (822, 600), "abs max 3.6 V", mono(13), MUTED)
    text(d, (822, 634), "needs > 2.0 V", mono(11), DIM)

    # --- right: order matters
    text(d, (1180, 268), "ORDER MATTERS", mono(12), MUTED, tracking=3)
    rows = [("1 kΩ", "echo side", "brown · black · red", [(120, 74, 50), (10, 10, 10), (200, 40, 40)]),
            ("2.2 kΩ", "ground side", "red · red · red", [(200, 40, 40), (200, 40, 40), (200, 40, 40)])]
    yy = 306
    for name, side, code, cols in rows:
        rrect(d, (1180, yy, 1850, yy + 96), 8, fill=PANEL, outline=STROKE, width=1)
        text(d, (1200, yy + 16), name, disp(30), TEXT)
        text(d, (1330, yy + 24), side, mono(13), MUTED)
        text(d, (1200, yy + 62), code, mono(11), DIM)
        for j, c in enumerate(cols):
            d.rectangle([1690 + j * 18, yy + 62, 1704 + j * 18, yy + 78], fill=c)
        yy += 112

    rrect(d, (1180, 560, 1850, 860), 10, fill=(30, 12, 12), outline=RED, width=2)
    text(d, (1200, 578), "SWAPPED", mono(12), RED, tracking=3)
    text(d, (1198, 606), "1.56 V", disp(64), RED)
    text(d, (1200, 690), "below the 2.0 V logic threshold", mono(14), TEXT)
    text(d, (1200, 716), "→ every distance reads 400.0 cm", mono(14), MUTED)
    d.line([(1200, 752), (1830, 752)], fill=(70, 30, 30), width=1)
    text(d, (1200, 768), "and 5 V direct on GPIO24", mono(13), TEXT)
    text(d, (1200, 790), "damages the pin — cumulatively.", mono(13), MUTED)

    # --- margins
    stats = [("3.6 V", "absolute max", "0.16 V margin"), ("2.0 V", "logic HIGH", "1.44 V margin"),
             ("1.6 mA", "divider current", "safe for echo")]
    x = 60
    for big, mid, low in stats:
        rrect(d, (x, 754, x + 330, 880), 8, fill=PANEL, outline=STROKE, width=1)
        text(d, (x + 18, 768), big, disp(40), TEXT)
        text(d, (x + 18, 820), mid, mono(12), MUTED)
        text(d, (x + 18, 844), low, mono(11), DIM)
        x += 350

    return img


# ---------------------------------------------------------------- timeline
def build_timeline():
    ensure_vo()
    total_t = 0.0
    for i, s in enumerate(SECTIONS):
        vo = VO / f"{i:02d}_{s['id']}.wav"
        dur_vo = wav_dur(vo)
        if s["kind"] == "footage":
            src_len = s["src"][1] - s["src"][0]
            dur = dur_vo + VO_TAIL
            rate = min(1.0, max(0.6, src_len / dur))
            dur = max(dur, src_len / rate)
            s["rate"] = rate
        else:
            dur = dur_vo + 1.0
            s["rate"] = 1.0
        s["vo_dur"] = dur_vo
        s["dur"] = dur
        s["start"] = total_t
        total_t += dur
    return total_t


def make_plot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t = np.linspace(0, 5, 501)
    cm = 300 - 60 * t
    ttc = np.where(cm > 0, cm / 60, 0)
    fig = plt.figure(figsize=(9.6, 5.4), dpi=200, facecolor="#0A0A0B")
    ax = fig.add_axes([0.10, 0.14, 0.84, 0.70])
    ax.set_facecolor("#0A0A0B")
    for x0, x1, col in [(0, 3.0, "#3DDC84"), (3.0, 4.0, "#FFB020"), (4.0, 5.0, "#FF3B30")]:
        ax.axvspan(x0, x1, color=col, alpha=0.10, lw=0)
    ax.plot(t, cm, color="#F5F5F4", lw=2.2, label="distance (cm)")
    ax.set_ylim(0, 320)
    ax.set_xlim(0, 5)
    ax.set_ylabel("distance  cm", color="#8E8E94", fontsize=9)
    ax.tick_params(colors="#8E8E94", labelsize=8)
    for sp in ax.spines.values():
        sp.set_color("#2C2C30")
    ax.grid(color="#1C1C20", lw=0.8)
    ax2 = ax.twinx()
    ax2.plot(t, ttc, color="#3DDC84", lw=2.0, ls="--", label="TTC (s)")
    ax2.set_ylim(0, 5.5)
    ax2.set_ylabel("TTC  s", color="#3DDC84", fontsize=9)
    ax2.tick_params(colors="#8E8E94", labelsize=8)
    for sp in ax2.spines.values():
        sp.set_color("#2C2C30")
    ax.axvline(3.0, color="#FFB020", lw=1, ls=":")
    ax.axvline(4.0, color="#FF3B30", lw=1, ls=":")
    ax.text(3.02, 300, "CAUTION", color="#FFB020", fontsize=8, va="top")
    ax.text(4.02, 300, "BRAKE", color="#FF3B30", fontsize=8, va="top")
    ax.set_xlabel("time  s", color="#8E8E94", fontsize=9)
    fig.text(0.10, 0.93, "TTC CROSSES 1 s AT 60 cm · t = 4.0 s",
             color="#F5F5F4", fontsize=11, family="monospace")
    fig.text(0.10, 0.885, "simulated constant approach at 0.6 m/s  ·  sim_aeb.py",
             color="#8E8E94", fontsize=8, family="monospace")
    fig.savefig(MEDIA / "ttc-plot.png", facecolor="#0A0A0B")
    plt.close(fig)
    print("wrote media/ttc-plot.png")


# ---------------------------------------------------------------- audio
def build_audio(timeline, out):
    n = int(timeline * SR) + SR
    master = np.zeros(n, dtype=np.float64)
    for i, s in enumerate(SECTIONS):
        p = VO / f"{i:02d}_{s['id']}.wav"
        with wave.open(str(p), "rb") as w:
            data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64)
        data /= 32768.0
        # 8 ms fade in/out to avoid clicks
        f = int(0.008 * SR)
        data[:f] *= np.linspace(0, 1, f)
        data[-f:] *= np.linspace(1, 0, f)
        start = int((s["start"] + VO_LEAD) * SR)
        master[start:start + len(data)] += data

    # ambient bed: four slow minor chords, band-limited sines only
    t = np.arange(n) / SR
    bed = np.zeros(n)
    chords = [(110.0, 164.8, 220.0), (98.0, 146.8, 196.0), (87.3, 130.8, 174.6),
              (98.0, 146.8, 196.0)]
    seg = timeline / len(chords)
    for k, (a, b, c) in enumerate(chords):
        env = np.clip((t - k * seg) / 3.0, 0, 1) * np.clip(((k + 1) * seg - t) / 3.0, 0, 1)
        bed += env * (0.50 * np.sin(2 * np.pi * a * t) +
                      0.30 * np.sin(2 * np.pi * b * t) +
                      0.18 * np.sin(2 * np.pi * c * t) +
                      0.06 * np.sin(2 * np.pi * a * 2.002 * t))
    bed *= 0.035 * (1 + 0.12 * np.sin(2 * np.pi * 0.07 * t))
    master = master + bed

    peak = np.max(np.abs(master)) or 1.0
    if peak > 0.98:
        master *= 0.98 / peak
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((master * 32767).astype(np.int16).tobytes())


def _parse_srt(text):
    """Return [(start, end, text)] from a normal SRT file."""
    cues = []
    for block in text.replace("\r\n", "\n").strip().split("\n\n"):
        lines = block.strip().split("\n")
        if len(lines) < 3 or "-->" not in lines[1]:
            continue
        raw_a, raw_b = [x.strip() for x in lines[1].split("-->")]
        def sec(ts):
            hms, ms = ts.split(",")
            h, m, sec = hms.split(":")
            return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
        cues.append([sec(raw_a), sec(raw_b), " ".join(lines[2:]).strip()])
    return cues


def _split_cue(a, b, txt, maxlen=110):
    """Split long sentences at punctuation near the middle, else at a word.

    Timing is proportional to character count, so the two halves stay in sync
    with the voice even though edge-tts only reports sentence boundaries.
    """
    if len(txt) <= maxlen:
        return [[a, b, txt]]
    words = txt.split()
    best = None
    for i, w in enumerate(words[:-1]):
        clean = w.rstrip('"\')')
        if clean.endswith((",", ";", ":", ".")):
            pos = len(" ".join(words[:i + 1]))
            score = abs(pos - len(txt) / 2)
            if best is None or score < best[0]:
                best = (score, i)
    half = len(txt) / 2
    if best and best[0] <= len(txt) * 0.3:
        cut = best[1] + 1
    else:
        cut, run = 1, len(words[0])
        while cut < len(words) - 1 and run < half:
            run += 1 + len(words[cut])
            cut += 1
    left, right = " ".join(words[:cut]), " ".join(words[cut:])
    if not left or not right:
        return [[a, b, txt]]
    frac = len(left) / len(txt)
    mid = a + (b - a) * frac
    return _split_cue(a, mid, left, maxlen) + _split_cue(mid, b, right, maxlen)


def _srt_ts(x):
    hh, mm, ss = int(x // 3600), int((x % 3600) // 60), int(x % 60)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{int((x - int(x)) * 1000):03d}"


CAPTION_CUES = []


def build_srt():
    """Merge the per-segment edge-tts timings into demo.srt.

    edge-tts writes one cue per sentence with the real speech boundaries, so
    the burned-in captions cannot drift from the audio.
    """
    cues = []
    for i, s in enumerate(SECTIONS):
        p = VO / f"{i:02d}_{s['id']}.srt"
        if not p.exists():
            raise SystemExit(f"missing {p}; delete .build/vo and rebuild")
        off = s["start"] + VO_LEAD
        for a, b, txt in _parse_srt(p.read_text(encoding="utf-8")):
            cues.extend(_split_cue(a + off, b + off, txt))

    cues.sort(key=lambda c: c[0])
    merged = []
    for k, c in enumerate(cues):
        if k + 1 < len(cues) and c[1] > cues[k + 1][0] - 0.03:
            c[1] = cues[k + 1][0] - 0.03
        if c[1] - c[0] >= 0.25:
            merged.append(c)

    blocks = []
    for i, (a, b, txt) in enumerate(merged, 1):
        blocks += [str(i), f"{_srt_ts(a)} --> {_srt_ts(b)}", txt, ""]
    (MEDIA / "demo.srt").write_text("\n".join(blocks), encoding="utf-8")
    CAPTION_CUES[:] = merged
    print(f"wrote media/demo.srt ({len(merged)} cues)")


def wrap_caption(txt, f, maxw):
    words, lines, cur = txt.split(), [], []
    for w in words:
        trial = " ".join(cur + [w])
        if cur and ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(trial, font=f) > maxw:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return lines[:2]


_CAP_FONT = None
_CAP_CACHE = {}


def draw_caption(img, txt):
    """Burned-in subtitle: bold, outlined, bottom-centre, max two lines."""
    global _CAP_FONT
    if _CAP_FONT is None:
        _CAP_FONT = body(40, bold=True)
    f = _CAP_FONT
    lines = _CAP_CACHE.get(txt)
    if lines is None:
        lines = wrap_caption(txt, f, 1640)
        _CAP_CACHE[txt] = lines
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        y = 996 + (i - (len(lines) - 1) / 2) * 50
        d.text((W // 2 + 2, y + 3), line, font=f, fill=(0, 0, 0), anchor="mm",
               stroke_width=3, stroke_fill=(0, 0, 0))
        d.text((W // 2, y), line, font=f, fill=TEXT, anchor="mm",
               stroke_width=3, stroke_fill=(0, 0, 0))


# ---------------------------------------------------------------- render
def render(timeline, audio, out):
    src = Source()
    cards = {}
    total = len(SECTIONS)
    poster = caption_scrim(Image.open(MEDIA / "poster.png").convert("RGB"),
                           strength=245, start=900, solid=950)
    for i, s in enumerate(SECTIONS):
        if s["kind"] == "footage":
            active = s["id"].upper() if s["id"] in ("safe", "caution", "brake") else None
            cards[s["id"]] = draw_footage_base(s, i + 1, total, active, timeline)
        elif s["kind"] == "title":
            cards[s["id"]] = poster
        elif s["kind"] == "divider":
            cards[s["id"]] = draw_divider_base(i + 1, total)
        elif s["kind"] == "outro":
            cards[s["id"]] = draw_outro_base(i + 1, total, timeline)
        else:
            cards[s["id"]] = draw_image_base(s)
        if s["kind"] != "title":
            cards[s["id"]] = caption_scrim(cards[s["id"]])

    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(audio),
           "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", "-shortest", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, cwd=str(ROOT))
    n_frames = int(timeline * FPS)
    for f in range(n_frames):
        t = f / FPS
        s = next((s for s in SECTIONS if s["start"] <= t < s["start"] + s["dur"]), SECTIONS[-1])
        local = t - s["start"]
        if s["kind"] == "title":
            z = 1.0 + 0.05 * (local / s["dur"])
            cw, ch = int(W / z), int(H / z)
            box = ((W - cw) // 2, (H - ch) // 2, (W + cw) // 2, (H + ch) // 2)
            img = cards[s["id"]].crop(box).resize((W, H), Image.LANCZOS)
        else:
            img = cards[s["id"]].copy()
        if s["kind"] == "footage":
            src_len = s["src"][1] - s["src"][0]
            st = s["src"][0] + min(src_len - 0.04, local * s["rate"])
            img.paste(src.frame(st), (70, 100))
        for a, b, txt in CAPTION_CUES:
            if a <= t < b:
                draw_caption(img, txt)
                break
        progress(ImageDraw.Draw(img), t, timeline)
        proc.stdin.write(img.tobytes())
        if f % 300 == 0:
            print(f"  frame {f}/{n_frames}", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit("ffmpeg failed")


def normalise(path):
    """Two-pass loudness normalisation to -16 LUFS, -1.5 dBTP, then remux.

    The raw mix peaks around -7 dBFS, which is quiet on phone speakers.
    Re-encoding only the audio keeps the 1080p video bit-exact.
    """
    import re

    probe = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af",
         "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True)
    start = probe.stderr.rfind("{")
    m = re.search(r"\{[^{}]*\}", probe.stderr[start:]) if start != -1 else None
    if not m:
        print("loudnorm: no stats, keeping original audio")
        return
    st = json.loads(m.group(0))
    tmp = path.with_suffix(".norm.mp4")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(path), "-c:v", "copy",
         "-af",
         "loudnorm=I=-16:TP=-1.5:LRA=11"
         f":measured_I={st['input_i']}:measured_TP={st['input_tp']}"
         f":measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}"
         f":offset={st['target_offset']}:linear=true",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)],
        check=True)
    tmp.replace(path)
    print("normalised audio to -16 LUFS")


def main():
    if not RAW:
        raise SystemExit("usage: python3 tools/build_video.py '/path/to/raw.mp4'")
    ensure_source()
    make_plot()
    timeline = build_timeline()
    print(f"timeline: {timeline:.1f}s")
    for s in SECTIONS:
        print(f"  {s['id']:<8} start {s['start']:6.1f}  dur {s['dur']:5.1f}  vo {s['vo_dur']:5.1f}")
    audio = BUILD / "mix.wav"
    build_audio(timeline, audio)
    build_srt()
    render(timeline, audio, MEDIA / "demo.mp4")
    normalise(MEDIA / "demo.mp4")
    print("wrote media/demo.mp4")


if __name__ == "__main__":
    main()
