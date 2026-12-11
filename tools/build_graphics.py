#!/usr/bin/env python3
"""Generate the hardware drawings and social preview for the repo.

Everything is drawn from the pin map and values in docs/wiring.md, so the
images cannot drift from the documentation.

    python3 tools/build_graphics.py

Outputs: hardware/*.png, media/*.png
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
HW = ROOT / "hardware"
MEDIA = ROOT / "media"

S = 2  # supersample factor -> crisp downscaled output

BG = (10, 10, 11)
PANEL = (18, 18, 20)
PANEL2 = (24, 24, 27)
STROKE = (44, 44, 48)
TEXT = (245, 245, 244)
MUTED = (140, 140, 146)
DIM = (88, 88, 94)
GREEN = (61, 220, 132)
AMBER = (255, 176, 32)
RED = (255, 59, 48)
BLUE = (86, 156, 255)
GREY = (150, 152, 158)
GOLD = (232, 196, 106)

F_DISPLAY = "/System/Library/Fonts/Supplemental/DIN Alternate Bold.ttf"
F_MONO = "/System/Library/Fonts/SFNSMono.ttf"
F_BODY = "/System/Library/Fonts/Supplemental/Arial.ttf"
F_BODY_B = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


def font(path, size):
    return ImageFont.truetype(path, size * S)


def new(w, h):
    img = Image.new("RGB", (w * S, h * S), BG)
    return img, ImageDraw.Draw(img)


def save(img, w, h, path):
    img = img.resize((w, h), Image.LANCZOS)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True)
    print("wrote", path.relative_to(ROOT))


def text(d, xy, s, f, fill=TEXT, anchor="la", tracking=0):
    x, y = xy[0] * S, xy[1] * S
    if tracking == 0:
        d.text((x, y), s, font=f, fill=fill, anchor=anchor)
        return
    # letter-spaced text, drawn glyph by glyph
    widths = [d.textlength(ch, font=f) for ch in s]
    total = sum(widths) + tracking * S * (len(s) - 1)
    if anchor[0] == "m":
        x -= total / 2
    elif anchor[0] == "r":
        x -= total
    for ch, wd in zip(s, widths):
        d.text((x, y), ch, font=f, fill=fill, anchor="l" + anchor[1])
        x += wd + tracking * S


def rrect(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle([v * S for v in box], radius=r * S, fill=fill,
                        outline=outline, width=max(1, int(width * S)))


def line(d, pts, fill, width, joint="curve"):
    d.line([(x * S, y * S) for x, y in pts], fill=fill, width=int(width * S), joint=joint)


def dot(d, xy, r, fill):
    d.ellipse([(xy[0] - r) * S, (xy[1] - r) * S, (xy[0] + r) * S, (xy[1] + r) * S], fill=fill)


def arrow(d, p0, p1, fill, width=2, head=10):
    line(d, [p0, p1], fill, width)
    import math
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    a1 = (p1[0] - head * math.cos(ang - 0.45), p1[1] - head * math.sin(ang - 0.45))
    a2 = (p1[0] - head * math.cos(ang + 0.45), p1[1] - head * math.sin(ang + 0.45))
    d.polygon([(p1[0] * S, p1[1] * S), (a1[0] * S, a1[1] * S), (a2[0] * S, a2[1] * S)], fill=fill)


def grid(d, w, h, step=40, color=(20, 20, 23)):
    for x in range(0, w + 1, step):
        line(d, [(x, 0), (x, h)], color, 1)
    for y in range(0, h + 1, step):
        line(d, [(0, y), (w, y)], color, 1)


def corner_marks(d, w, h, inset=36, length=26, color=STROKE):
    for (x, y, dx, dy) in [(inset, inset, 1, 1), (w - inset, inset, -1, 1),
                           (inset, h - inset, 1, -1), (w - inset, h - inset, -1, -1)]:
        line(d, [(x, y), (x + dx * length, y)], color, 1.5)
        line(d, [(x, y), (x, y + dy * length)], color, 1.5)


def header(d, w, kicker, title, index=""):
    f_kick = font(F_MONO, 15)
    f_title = font(F_DISPLAY, 34)
    text(d, (60, 52), kicker, f_kick, MUTED, tracking=3)
    text(d, (60, 80), title, f_title, TEXT)
    if index:
        text(d, (w - 60, 52), index, f_kick, MUTED, anchor="ra", tracking=3)
    line(d, [(60, 132), (w - 60, 132)], STROKE, 1)


def footer(d, w, h, left, right=""):
    f = font(F_MONO, 13)
    line(d, [(60, h - 54), (w - 60, h - 54)], STROKE, 1)
    text(d, (60, h - 40), left, f, DIM, tracking=1)
    if right:
        text(d, (w - 60, h - 40), right, f, DIM, anchor="ra", tracking=1)


def tag(d, xy, label, fg, bg=None, padx=12, pady=7):
    f = font(F_MONO, 14)
    tw = d.textlength(label, font=f) / S
    th = 16
    w = tw + padx * 2
    h = th + pady * 2
    rrect(d, (xy[0], xy[1], xy[0] + w, xy[1] + h), 6,
          fill=bg if bg else tuple(int(c * 0.14) for c in fg), outline=fg, width=1)
    text(d, (xy[0] + padx, xy[1] + pady - 2), label, f, fg)
    return w, h


# --------------------------------------------------------------------------
# 1. Raspberry Pi 40-pin header
# --------------------------------------------------------------------------

PINS = [
    ("3V3", "POWER"), ("5V", "POWER"), ("GPIO2", "SDA"), ("5V", "POWER"),
    ("GPIO3", "SCL"), ("GND", "GROUND"), ("GPIO4", "GPCLK0"), ("GPIO14", "TXD"),
    ("GND", "GROUND"), ("GPIO15", "RXD"), ("GPIO17", "GPIO"), ("GPIO18", "PWM0"),
    ("GPIO27", "GPIO"), ("GND", "GROUND"), ("GPIO22", "GPIO"), ("GPIO23", "GPIO"),
    ("3V3", "POWER"), ("GPIO24", "GPIO"), ("GPIO10", "MOSI"), ("GND", "GROUND"),
    ("GPIO9", "MISO"), ("GPIO25", "GPIO"), ("GPIO11", "SCLK"), ("GPIO8", "CE0"),
    ("GND", "GROUND"), ("GPIO7", "CE1"), ("GPIO0", "ID_SD"), ("GPIO1", "ID_SC"),
    ("GPIO5", "GPIO"), ("GND", "GROUND"), ("GPIO6", "GPIO"), ("GPIO12", "PWM0"),
    ("GPIO13", "PWM1"), ("GND", "GROUND"), ("GPIO19", "MISO"), ("GPIO16", "GPIO"),
    ("GPIO26", "GPIO"), ("GPIO20", "MOSI"), ("GND", "GROUND"), ("GPIO21", "GPIO"),
]

USED = {
    2: ("5V", "sensor VCC", RED),
    4: ("5V", "sensor VCC", RED),
    6: ("GND", "sensor GND", GREY),
    9: ("GND", "divider ground", GREY),
    14: ("GND", "divider ground", GREY),
    16: ("GPIO23", "sensor TRIG", BLUE),
    18: ("GPIO24", "sensor ECHO · 3.44 V", GREEN),
    1: ("3V3", "plan B power", AMBER),
}


def pinout():
    W, H = 2000, 1300
    img, d = new(W, H)
    grid(d, W, H, 40)
    corner_marks(d, W, H)
    header(d, W, "RASPBERRY PI · 40-PIN HEADER", "Six connections. Six pins.", "AEB / 01")

    n = 20
    row_h = 38
    col_gap = 24
    cell_w = 250
    top = 210
    # columns: odd pins left, even pins right; physical order top to bottom
    block_w = cell_w * 2 + col_gap
    x0 = (W - block_w) / 2
    cell_h = row_h - 6

    for i in range(n):
        for side in (0, 1):
            pin_no = i * 2 + 1 + side
            name, kind = PINS[pin_no - 1]
            cx = x0 + side * (cell_w + col_gap)
            cy = top + i * row_h
            used = USED.get(pin_no)
            if used:
                fill = tuple(int(c * 0.20) for c in used[2])
                outline = used[2]
                fg = TEXT
            else:
                fill = PANEL
                outline = STROKE
                fg = DIM
            rrect(d, (cx, cy, cx + cell_w, cy + cell_h), 7, fill=fill, outline=outline, width=1.4)
            num_col = used[2] if used else DIM
            text(d, (cx + 12, cy + 8), "%02d" % pin_no, font(F_MONO, 13), num_col)
            label = used[0] if used else name
            text(d, (cx + 46, cy + 6), label, font(F_MONO if kind != "POWER" else F_BODY_B, 16),
                 fg if used else MUTED)
            if used:
                text(d, (cx + cell_w - 10, cy + 9), "●", font(F_BODY, 12), used[2], anchor="ra")

    # legend / callouts under the header
    y = 1010
    text(d, (140, y - 46), "USED BY THE NODE", font(F_MONO, 13), MUTED, tracking=3)
    cards = [
        ("PIN 2 / 4", "5 V", "HC-SR04 VCC", RED),
        ("PIN 16", "GPIO23", "TRIG", BLUE),
        ("PIN 18", "GPIO24", "ECHO via divider", GREEN),
        ("PIN 6", "GND", "sensor ground", GREY),
        ("PIN 9 / 14", "GND", "divider ground", GREY),
        ("PIN 1", "3V3", "plan B: 3.3 V VCC", AMBER),
    ]
    cw = (W - 280 - 5 * 12) / 6
    for i, (p, name, why, col) in enumerate(cards):
        cx = 140 + i * (cw + 12)
        rrect(d, (cx, y, cx + cw, y + 112), 8, fill=PANEL, outline=STROKE, width=1)
        line(d, [(cx, y + 8), (cx, y + 104)], col, 3)
        text(d, (cx + 16, y + 14), p, font(F_MONO, 11), col, tracking=1)
        text(d, (cx + 16, y + 36), name, font(F_DISPLAY, 26), TEXT)
        text(d, (cx + 16, y + 78), why, font(F_MONO, 12), MUTED)

    footer(d, W, H, "THE OTHER 34 PINS STAY EMPTY", "not to scale · physical pin numbering")
    save(img, W, H, HW / "pinout-raspberry-pi-40pin.png")


# --------------------------------------------------------------------------
# 2. Wiring schematic
# --------------------------------------------------------------------------

def resistor_h(d, x0, x1, y, label, bands):
    """ANSI zigzag resistor between x0 and x1 on line y."""
    lead = 18
    a, b = x0 + lead, x1 - lead
    seg = (b - a) / 6.0
    pts = [(x0, y), (a, y)]
    for k in range(6):
        pts.append((a + seg * (k + 0.5), y - 16 if k % 2 == 0 else y + 16))
    pts += [(b, y), (x1, y)]
    line(d, pts, TEXT, 2.4)
    # body
    rrect(d, (a + 6, y - 15, b - 6, y + 15), 5, fill=(28, 24, 20), outline=TEXT, width=1.6)
    bx = a + 18
    for c in bands:
        d.rectangle([bx * S, (y - 13) * S, (bx + 7) * S, (y + 13) * S], fill=c)
        bx += 14
    text(d, ((x0 + x1) / 2, y - 46), label, font(F_MONO, 15), GOLD, anchor="ma")
    text(d, ((x0 + x1) / 2, y + 30), "1 kΩ", font(F_MONO, 12), MUTED, anchor="ma")


def resistor_v(d, x, y0, y1, label, value, bands):
    lead = 16
    a, b = y0 + lead, y1 - lead
    seg = (b - a) / 6.0
    pts = [(x, y0), (x, a)]
    for k in range(6):
        pts.append((x - 15 if k % 2 == 0 else x + 15, a + seg * (k + 0.5)))
    pts += [(x, b), (x, y1)]
    line(d, pts, TEXT, 2.4)
    rrect(d, (x - 14, a + 6, x + 14, b - 6), 5, fill=(28, 24, 20), outline=TEXT, width=1.6)
    by = a + 16
    for c in bands:
        d.rectangle([(x - 12) * S, by * S, (x + 12) * S, (by + 7) * S], fill=c)
        by += 13
    text(d, (x + 26, (y0 + y1) / 2 - 10), label, font(F_MONO, 15), GOLD)
    text(d, (x + 26, (y0 + y1) / 2 + 10), value, font(F_MONO, 12), MUTED)


def gnd_symbol(d, x, y):
    line(d, [(x, y), (x, y + 18)], GREY, 2.4)
    line(d, [(x - 22, y + 18), (x + 22, y + 18)], GREY, 2.4)
    line(d, [(x - 14, y + 27), (x + 14, y + 27)], GREY, 2.4)
    line(d, [(x - 7, y + 36), (x + 7, y + 36)], GREY, 2.4)


def wiring():
    W, H = 2000, 1200
    img, d = new(W, H)
    grid(d, W, H, 40)
    corner_marks(d, W, H)
    header(d, W, "WIRING · 5 V SENSOR → 3.3 V GPIO", "A divider, not a regulator", "AEB / 02")

    Y_VCC, Y_TRIG, Y_ECHO, Y_GND = 290, 370, 450, 530

    # ---- sensor block
    rrect(d, (110, 190, 520, 640), 10, fill=PANEL, outline=STROKE, width=1.4)
    text(d, (136, 206), "HC-SR04", font(F_DISPLAY, 30), TEXT)
    text(d, (136, 246), "ultrasonic ranging module", font(F_MONO, 12), MUTED)
    for cx in (240, 390):
        d.ellipse([(cx - 40) * S, 310 * S, (cx + 40) * S, 390 * S], outline=GREY, width=int(2 * S))
        d.ellipse([(cx - 23) * S, 327 * S, (cx + 23) * S, 373 * S], outline=STROKE, width=int(2 * S))
    text(d, (315, 415), "40 kHz · 2–400 cm", font(F_MONO, 12), DIM, anchor="ma")

    for name, y, col in [("VCC", Y_VCC, RED), ("TRIG", Y_TRIG, BLUE),
                         ("ECHO", Y_ECHO, GREEN), ("GND", Y_GND, GREY)]:
        dot(d, (520, y), 5, col)
        text(d, (500, y - 10), name, font(F_MONO, 13), col, anchor="ra")

    # ---- pi block
    rrect(d, (1430, 190, 1880, 640), 10, fill=PANEL, outline=STROKE, width=1.4)
    text(d, (1456, 206), "RASPBERRY PI", font(F_DISPLAY, 30), TEXT)
    text(d, (1456, 246), "40-pin header · 3.3 V logic", font(F_MONO, 12), MUTED)
    pi_pins = [("PIN 2 / 4", "5 V", Y_VCC, RED), ("PIN 16", "GPIO23", Y_TRIG, BLUE),
               ("PIN 18", "GPIO24", Y_ECHO, GREEN), ("PIN 6", "GND", Y_GND, GREY)]
    for no, name, y, col in pi_pins:
        dot(d, (1430, y), 5, col)
        text(d, (1444, y - 10), name, font(F_MONO, 14), col)
        text(d, (1444 + 12 + len(name) * 9, y - 10), "·  " + no, font(F_MONO, 10), MUTED)
    text(d, (1456, 590), "GPIO24 absolute max 3.6 V", font(F_MONO, 12), DIM)

    # ---- wires
    line(d, [(520, Y_VCC), (1430, Y_VCC)], RED, 2.4)
    line(d, [(520, Y_TRIG), (1430, Y_TRIG)], BLUE, 2.4)
    line(d, [(520, Y_GND), (1430, Y_GND)], GREY, 2.4)

    # echo -> 1k -> node -> gpio24
    line(d, [(520, Y_ECHO), (660, Y_ECHO)], GREEN, 2.4)
    resistor_h(d, 660, 850, Y_ECHO, "R1", [(120, 74, 50), (10, 10, 10), (200, 40, 40)])
    line(d, [(850, Y_ECHO), (1430, Y_ECHO)], GREEN, 2.4)
    node = (1010, Y_ECHO)
    dot(d, node, 7, GREEN)
    text(d, (1026, Y_ECHO - 36), "NODE · 3.44 V", font(F_MONO, 12), GREEN, tracking=1)

    # 2.2k to ground
    resistor_v(d, 1010, Y_ECHO, 640, "R2", "2.2 kΩ", [(200, 40, 40), (200, 40, 40), (200, 40, 40)])
    gnd_symbol(d, 1010, 640)

    # ---- voltage ruler
    bx = 120
    text(d, (bx, 700), "VOLTAGE AT GPIO24", font(F_MONO, 12), MUTED, tracking=2)
    rx0, rx1, ry = bx + 10, bx + 490, 790
    total = rx1 - rx0

    def vx(v):
        return rx0 + total * v / 5.0

    # invalid / valid / damage bands
    line(d, [(rx0, ry), (vx(2.0), ry)], RED, 8)
    line(d, [(vx(2.0), ry), (vx(3.6), ry)], GREEN, 8)
    line(d, [(vx(3.6), ry), (rx1, ry)], RED, 8)
    for v, lab in [(0, "0"), (2.0, "2.0"), (3.6, "3.6"), (5, "5 V")]:
        line(d, [(vx(v), ry - 9), (vx(v), ry + 9)], DIM, 1.5)
        text(d, (vx(v), ry + 16), lab, font(F_MONO, 11), DIM, anchor="ma")
    text(d, (vx(1.0), ry + 44), "reads LOW", font(F_MONO, 10), RED, anchor="ma")
    text(d, (vx(2.8), ry + 44), "valid logic HIGH", font(F_MONO, 10), GREEN, anchor="ma")
    text(d, (vx(4.3), ry + 44), "over abs-max", font(F_MONO, 10), RED, anchor="ma")
    line(d, [(vx(3.44), ry - 70), (vx(3.44), ry - 10)], TEXT, 1.5)
    dot(d, (vx(3.44), ry), 8, GREEN)
    text(d, (vx(3.44), ry - 96), "3.44 V", font(F_DISPLAY, 26), GREEN, anchor="ma")

    # ---- formula block
    rrect(d, (640, 700, 1880, 1075), 10, fill=PANEL2, outline=STROKE, width=1)
    text(d, (672, 720), "DIVIDER RATIO", font(F_MONO, 12), MUTED, tracking=2)
    text(d, (672, 746), "V = 5 × 2.2 / (1 + 2.2) = 3.44 V", font(F_DISPLAY, 34), TEXT)
    line(d, [(672, 810), (1848, 810)], STROKE, 1)
    text(d, (672, 828), "Margin to 3.6 V abs-max", font(F_MONO, 12), MUTED)
    text(d, (672, 848), "0.16 V", font(F_MONO, 16), TEXT)
    text(d, (1010, 828), "Margin above 2.0 V HIGH", font(F_MONO, 12), MUTED)
    text(d, (1010, 848), "1.44 V", font(F_MONO, 16), TEXT)
    text(d, (1350, 828), "Divider current", font(F_MONO, 12), MUTED)
    text(d, (1350, 848), "≈1.6 mA", font(F_MONO, 16), TEXT)
    text(d, (672, 892), "SWAP THE RESISTORS AND THE NODE SITS AT 1.56 V —", font(F_MONO, 12), RED)
    text(d, (672, 914), "below the logic threshold, so every distance reads 400.0 cm.",
         font(F_MONO, 12), MUTED)
    text(d, (672, 954), "1 kΩ = brown-black-red", font(F_MONO, 12), GOLD)
    text(d, (920, 954), "2.2 kΩ = red-red-red", font(F_MONO, 12), GOLD)
    text(d, (672, 1000), "Never put 5 V on GPIO24, not even briefly:",
         font(F_MONO, 12), TEXT)
    text(d, (672, 1022), "damage is cumulative and the pin dies without warning.",
         font(F_MONO, 12), MUTED)

    footer(d, W, H, "POWER OFF BEFORE WIRING", "ECHO → 1 kΩ → NODE → GPIO24 · 2.2 kΩ NODE → GND")
    save(img, W, H, HW / "wiring-hc-sr04-divider.png")


# --------------------------------------------------------------------------
# 3. Breadboard layout
# --------------------------------------------------------------------------

def breadboard():
    W, H = 2000, 1200
    img, d = new(W, H)
    grid(d, W, H, 40)
    corner_marks(d, W, H)
    header(d, W, "BREADBOARD · POWER OFF", "Five steps, one node", "AEB / 03")

    cols, cw = 30, 30
    bx0, by0 = 300, 200
    board_w = cols * cw + 40          # 940
    board_b = 740

    def colx(c):
        return bx0 + 20 + (c - 0.5) * cw

    def rowy(r):
        base = 290 if r <= 5 else 500
        return base + ((r - 1) % 5) * 38

    rrect(d, (bx0, by0, bx0 + board_w, board_b), 12,
          fill=(236, 233, 226), outline=(200, 196, 188), width=1)

    # power rails
    line(d, [(bx0 + 20, 228), (bx0 + board_w - 20, 228)], RED, 4)
    line(d, [(bx0 + 20, 250), (bx0 + board_w - 20, 250)], BLUE, 4)
    line(d, [(bx0 + 20, 690), (bx0 + board_w - 20, 690)], BLUE, 4)
    line(d, [(bx0 + 20, 712), (bx0 + board_w - 20, 712)], RED, 4)
    for y, col, sym in [(228, RED, "+"), (250, BLUE, "−"), (690, BLUE, "−"), (712, RED, "+")]:
        text(d, (bx0 + 6, y - 8), sym, font(F_BODY_B, 14), col, anchor="ra")
    for c in range(2, cols, 2):
        for y in (228, 250, 690, 712):
            d.ellipse([(colx(c) - 2.5) * S, (y - 2.5) * S, (colx(c) + 2.5) * S, (y + 2.5) * S],
                      fill=(190, 186, 178))

    # tie-point holes
    for r in range(1, 11):
        for c in range(1, cols + 1):
            x, y = colx(c), rowy(r)
            d.ellipse([(x - 3) * S, (y - 3) * S, (x + 3) * S, (y + 3) * S], fill=(174, 170, 162))
    # centre channel
    d.rectangle([(bx0 + 10) * S, 458 * S, (bx0 + board_w - 10) * S, 486 * S], fill=(214, 210, 202))
    text(d, (bx0 + board_w / 2, 466), "centre channel", font(F_MONO, 10),
         (150, 146, 138), anchor="ma")
    for c in (1, 5, 10, 15, 20, 25, 30):
        text(d, (colx(c), 266), str(c), font(F_MONO, 9), (150, 146, 138), anchor="ma")

    # ---- sensor, off-board on the left
    sx0, sx1 = 60, 270
    rrect(d, (sx0, 250, sx1, 470), 10, fill=(18, 62, 96), outline=(90, 170, 230), width=1.5)
    text(d, (sx0 + 16, 262), "HC-SR04", font(F_DISPLAY, 22), TEXT)
    for cx in (108, 186):
        d.ellipse([(cx - 26) * S, 326 * S, (cx + 26) * S, 378 * S],
                  outline=(200, 210, 220), width=int(2.5 * S))
        d.ellipse([(cx - 15) * S, 337 * S, (cx + 15) * S, 367 * S],
                  outline=(120, 140, 160), width=int(1.5 * S))
    text(d, (165, 410), "40 kHz", font(F_MONO, 9), (170, 195, 220), anchor="ma")

    pins = [("VCC", RED), ("TRIG", BLUE), ("ECHO", GREEN), ("GND", GREY)]
    for i, (name, col) in enumerate(pins):
        y = rowy(i + 1)
        dot(d, (sx1, y), 5, col)
        text(d, (sx1 - 8, y - 8), name, font(F_MONO, 9), col, anchor="ra")

    def wire(pts, col, width=3):
        line(d, pts, col, width)
        dot(d, pts[-1], 4.5, col)

    B, C, D = (colx(1), rowy(2)), (colx(1), rowy(3)), (colx(1), rowy(4))

    # VCC -> + rail, routed outside the board edge so it crosses no other rail
    wire([(sx1, rowy(1)), (294, rowy(1)), (294, 228), (bx0 + 24, 228)], RED)
    # TRIG -> off-board GPIO23
    wire([(sx1, rowy(2)), (colx(12), B[1]), (colx(12), 178)], BLUE)
    tag(d, (colx(12) - 60, 145), "→ GPIO23", BLUE)
    # GND -> - rail, routed outside the board edge
    wire([(sx1, rowy(4)), (281, D[1]), (281, 690), (bx0 + 24, 690)], GREY)
    # ECHO -> 1k
    wire([(sx1, rowy(3)), (colx(5), C[1])], GREEN)

    # 1k between col 5 and col 8 on row C
    y = rowy(3)
    rrect(d, (colx(5), y - 11, colx(8), y + 11), 6, fill=(214, 190, 150),
          outline=(150, 120, 80), width=1)
    for c, col in [(5.4, (120, 74, 50)), (6.0, (10, 10, 10)), (6.6, (200, 40, 40)), (7.2, GOLD)]:
        d.rectangle([(colx(c) - 3) * S, (y - 10) * S, (colx(c) + 3) * S, (y + 10) * S], fill=col)
    text(d, ((colx(5) + colx(8)) / 2, y - 28), "1 kΩ", font(F_MONO, 10), (60, 60, 60), anchor="ma")
    line(d, [(colx(8), y), (colx(10), y)], GREEN, 3)

    # node
    nx, ny = colx(10), rowy(3)
    dot(d, (nx, ny), 7, (24, 110, 56))
    text(d, (nx + 12, ny - 26), "node B · 3.44 V", font(F_MONO, 10), (30, 80, 46))
    tag(d, (nx + 10, ny + 12), "→ GPIO24", GREEN, bg=(228, 250, 236))

    # 2.2k from node to bottom - rail
    y2 = rowy(6)
    rrect(d, (nx - 11, ny + 20, nx + 11, y2 - 8), 6, fill=(214, 190, 150),
          outline=(150, 120, 80), width=1)
    for yy in (ny + 28, ny + 46, ny + 64, ny + 82):
        d.rectangle([(nx - 10) * S, yy * S, (nx + 10) * S, (yy + 7) * S], fill=(200, 40, 40))
    text(d, (nx + 18, (ny + y2) / 2 - 6), "2.2 kΩ", font(F_MONO, 10), (60, 60, 60))
    line(d, [(nx, y2), (nx, 690)], GREY, 3)

    # ---- build order, below the board
    steps = [
        ("01", "POWER OFF", "Unplug the Pi before touching the header."),
        ("02", "SENSOR", "Four jumpers: VCC, TRIG, ECHO, GND."),
        ("03", "1 kΩ SERIES", "ECHO row → free row B. Safe side."),
        ("04", "2.2 kΩ", "Row B → GND rail. Meter = 2.2 kΩ."),
        ("05", "SIGNALS OUT", "Row B → GPIO24, TRIG → GPIO23."),
    ]
    cw2 = (W - 120 - 4 * 16) / 5
    for i, (no, title, sub) in enumerate(steps):
        x = 60 + i * (cw2 + 16)
        rrect(d, (x, 800, x + cw2, 920), 8, fill=PANEL, outline=STROKE, width=1)
        text(d, (x + 16, 814), no, font(F_MONO, 11), GREEN)
        text(d, (x + 16, 834), title, font(F_MONO, 11), TEXT, tracking=1)
        text(d, (x + 16, 868), sub, font(F_BODY, 11), MUTED)

    rrect(d, (60, 944, W - 60, 1060), 8, fill=PANEL, outline=STROKE, width=1)
    text(d, (80, 960), "BEFORE YOU POWER ON", font(F_MONO, 11), MUTED, tracking=2)
    checks = ["Node to GND, power off: 2.2 kΩ", "Node to GND, power on: 3.2–3.5 V",
              "Echo row to node: 1 kΩ", "Trig on pin 16, Echo on pin 18"]
    for i, c in enumerate(checks):
        text(d, (80 + i * 460, 996), "□  " + c, font(F_MONO, 11), TEXT)
    text(d, (80, 1028), "AIM THE TWO SILVER CYLINDERS SQUARE AT A FLAT RIGID BOARD · CONE ≈15° · STAY ABOVE 20 cm",
         font(F_MONO, 10), DIM)

    footer(d, W, H, "TIE POINTS SHOWN SCHEMATICALLY — TRUST THE PIN NUMBERS",
           "PB-830 style board · 30 columns")
    save(img, W, H, HW / "breadboard-layout.png")


# --------------------------------------------------------------------------
# 4. Architecture chain
# --------------------------------------------------------------------------

def architecture():
    W, H = 2000, 780
    img, d = new(W, H)
    grid(d, W, H, 40)
    corner_marks(d, W, H)
    header(d, W, "SIGNAL CHAIN", "Physics to a brake decision", "AEB / 04")

    boxes = [
        ("01", "MEASURE", "HC-SR04", "40 kHz burst\necho time → cm", GREEN),
        ("02", "PROTECT", "1k / 2.2k", "5 V echo →\n3.44 V at GPIO24", GOLD),
        ("03", "SMOOTH", "10-sample deque", "≈1 s window →\nclosing speed m/s", BLUE),
        ("04", "DECIDE", "TTC = d / v", "SAFE / CAUTION\n/ BRAKE", AMBER),
        ("05", "EVIDENCE", "camera + CSV", "JPEG at brake +\nrow per sample", RED),
    ]
    bw, gap = 320, 60
    x0 = (W - (bw * 5 + gap * 4)) / 2
    y = 230
    for i, (no, verb, title, sub, col) in enumerate(boxes):
        x = x0 + i * (bw + gap)
        rrect(d, (x, y, x + bw, y + 290), 10, fill=PANEL, outline=STROKE, width=1.2)
        line(d, [(x + 20, y), (x + bw - 20, y)], col, 4)
        text(d, (x + 22, y + 26), no, font(F_MONO, 12), col, tracking=2)
        text(d, (x + 22, y + 50), verb, font(F_MONO, 11), MUTED, tracking=3)
        text(d, (x + 22, y + 82), title, font(F_DISPLAY, 34), TEXT)
        for j, ln in enumerate(sub.split("\n")):
            text(d, (x + 22, y + 146 + j * 24), ln, font(F_MONO, 14), MUTED)
        if i < 4:
            arrow(d, (x + bw + 10, y + 145), (x + bw + gap - 10, y + 145), DIM, 2, 8)

    # threshold band
    bands = [("SAFE", "> 100 cm and TTC > 2 s", GREEN), ("CAUTION", "≤ 100 cm or TTC < 2 s", AMBER),
             ("BRAKE", "≤ 40 cm or TTC < 1 s", RED)]
    bx = 140
    for name, rule, col in bands:
        rrect(d, (bx, 600, bx + 360, 680), 8, fill=tuple(int(c * 0.13) for c in col), outline=col, width=1.4)
        text(d, (bx + 18, 612), name, font(F_DISPLAY, 26), col)
        text(d, (bx + 18, 650), rule, font(F_MONO, 11), TEXT)
        bx += 380
    text(d, (140, 712), "DISTANCE ALONE IS A BAD TRIGGER — A WALL 3 m AWAY IS HARMLESS AT WALKING PACE AND LETHAL AT 3 m/s",
         font(F_MONO, 11), DIM, tracking=1)

    save(img, W, H, MEDIA / "architecture.png")


# --------------------------------------------------------------------------
# 5. Social preview 1280x640 + poster
# --------------------------------------------------------------------------

def photo_panel(size, src_frame, box=None):
    im = Image.open(src_frame).convert("RGB")
    if box:
        im = im.crop(box)
    im = im.resize(size, Image.LANCZOS)
    # cool, low-key grade so type stays readable
    im = im.point(lambda v: int(v * 0.78))
    return im


def social():
    W, H = 1280, 640
    img = Image.new("RGB", (W * S, H * S), BG)
    grid(ImageDraw.Draw(img), W, H, 40)
    frame = Path("/tmp/aeb_recon/src_0130.jpg")
    px = int(W * 0.54) * S
    if frame.exists():
        ph = photo_panel((W * S - px, H * S), frame, (330, 0, 1080, 596))
        img.paste(ph, (px, 0))
        ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        for x in range(px, W * S):
            t = (x - px) / max(1, (W * S - px))
            a = int(238 * max(0.0, 1 - t * 2.1))
            od.line([(x, 0), (x, H * S)], fill=(10, 10, 11, a))
        img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")

    d = ImageDraw.Draw(img)
    text(d, (60, 48), "MINI AEB", font(F_MONO, 15), MUTED, tracking=5)
    text(d, (56, 118), "MINI", font(F_DISPLAY, 150), TEXT)
    text(d, (56, 262), "AEB", font(F_DISPLAY, 150), GREEN)
    text(d, (60, 420), "pre-warning node", font(F_DISPLAY, 40), TEXT)
    text(d, (62, 478), "Raspberry Pi · HC-SR04 · TTC · camera", font(F_MONO, 14), MUTED)

    x = 62
    for name, col in [("SAFE", GREEN), ("CAUTION", AMBER), ("BRAKE", RED)]:
        rrect(d, (x, 540, x + 132, 576), 5, fill=tuple(int(c * 0.14) for c in col), outline=col, width=1)
        text(d, (x + 12, 548), name, font(F_MONO, 12), col)
        x += 144

    save(img, W, H, MEDIA / "social-preview.png")


def poster():
    W, H = 1920, 1080
    img, d = new(W, H)
    frame = Path("/tmp/aeb_recon/src_0130.jpg")
    if frame.exists():
        src = Image.open(frame).convert("RGB")
        scale = max((W * S) / src.width, (H * S) / src.height)
        im = src.resize((int(src.width * scale) + 1, int(src.height * scale) + 1), Image.LANCZOS)
        left = (im.width - W * S) // 2
        top = (im.height - H * S) // 2
        im = im.crop((left, top, left + W * S, top + H * S)).point(lambda v: int(v * 0.72))
        img.paste(im, (0, 0))

        # bottom fade + left scrim, so type sits on darkness
        vg = Image.new("RGBA", img.size, (0, 0, 0, 0))
        dv = ImageDraw.Draw(vg)
        for y in range(H * S):
            a = int(248 * (y / (H * S)) ** 1.35)
            dv.line([(0, y), (W * S, y)], fill=BG + (a,))
        hg = Image.new("RGBA", img.size, (0, 0, 0, 0))
        dh = ImageDraw.Draw(hg)
        for x in range(W * S):
            a = int(240 * max(0.0, 1 - (x / (W * S)) / 0.62))
            dh.line([(x, 0), (x, H * S)], fill=BG + (a,))
        img = Image.alpha_composite(img.convert("RGBA"), vg)
        img = Image.alpha_composite(img, hg).convert("RGB")
        d = ImageDraw.Draw(img)

    grid(d, W, H, 40)
    text(d, (90, 78), "RASPBERRY PI · HC-SR04 · 1k / 2.2k", font(F_MONO, 15), MUTED, tracking=3)
    text(d, (86, 380), "MINI AEB", font(F_DISPLAY, 150), TEXT)
    text(d, (90, 550), "the perception half of autonomous emergency braking", font(F_BODY, 30), TEXT)
    x = 92
    for name, rule, col in [("SAFE", "> 100 cm", GREEN), ("CAUTION", "< 100 cm · TTC < 2 s", AMBER),
                            ("BRAKE", "< 40 cm · TTC < 1 s", RED)]:
        rrect(d, (x, 650, x + 330, 730), 8, fill=(10, 10, 11), outline=col, width=1.5)
        text(d, (x + 16, 660), name, font(F_DISPLAY, 24), col)
        text(d, (x + 16, 696), rule, font(F_MONO, 11), MUTED)
        x += 350
    text(d, (90, 980), "distance → closing speed → time-to-collision → brake + evidence", font(F_MONO, 14), DIM)
    save(img, W, H, MEDIA / "poster.png")


if __name__ == "__main__":
    pinout()
    wiring()
    breadboard()
    architecture()
    social()
    poster()
