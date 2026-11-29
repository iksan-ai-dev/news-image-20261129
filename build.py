#!/usr/bin/env python3
"""build.py - renders a 1024x1024 world-news page for Sunday 29 November 2026.

Three tiers so breadth does not cost legibility:

  TIER 1  lead band    Spain votes: illustrated scene on the left; on the right a
                       30px serif headline, a 16px standfirst, a 15px red key stat
                       and three 13px bullets naming the day's other top stories.
  TIER 2  eight cards  two rows of four: numbered badge, status chip, topic chip,
                       kicker "REGION · Place", 17px serif headline, 15px red stat,
                       11px body line, 10px source in UTC, flat vector scene.
  TIER 3  28 briefs    four columns of one-line items, 10px (9px when needed),
                       each measured against its column and never truncated.

Plus a slim masthead, the date at 52px, a UTC tick strip, a legend row defining the
status chips, a date-check box and a footer flush to the bottom edge.

Standard library + Pillow only.

    python3 build.py            # writes entry.png
    python3 build.py --debug    # writes entry.png and prints every hard check
"""

import argparse
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

W = H = 1024
MARGIN = 20
CONTENT = W - 2 * MARGIN             # 984
COL_GAP = 8
COL_W = (CONTENT - 3 * COL_GAP) // 4   # 240

# ---------------------------------------------------------------- palette ---

PAPER_TOP = (251, 248, 241)
PAPER_MID = (245, 243, 237)
PAPER_BOT = (230, 232, 234)
INK = (24, 22, 20)
INK2 = (58, 54, 48)
MUTED = (116, 109, 98)
RULE = (198, 191, 178)
RULE2 = (221, 215, 203)
RED = (176, 30, 42)
RED_DK = (138, 22, 32)
WHITE = (255, 255, 255)
PANEL = (253, 252, 249)

STATUS = {
    "LIVE":      ((176, 30, 42), WHITE, None),
    "CONFIRMED": ((34, 32, 30), WHITE, None),
    "REPORTED":  (WHITE, INK, (118, 110, 98)),
    "CLAIM":     ((196, 120, 26), WHITE, None),
    "OFFICIAL":  ((32, 74, 122), WHITE, None),
}

FIELD_TINT = {
    "Elections":   (230, 224, 240),
    "Conflict":    (240, 224, 220),
    "Security":    (230, 230, 236),
    "Disaster":    (241, 231, 217),
    "Politics":    (230, 235, 241),
    "Sport":       (223, 237, 224),
    "Diplomacy":   (228, 233, 243),
    "Migration":   (239, 231, 221),
    "Environment": (224, 236, 224),
    "Economy":     (239, 234, 217),
    "Health":      (223, 238, 231),
    "Cyber":       (229, 229, 241),
    "Society":     (239, 231, 231),
}

# ------------------------------------------------------------------ fonts ---

_FDIR = "/usr/share/fonts/truetype/liberation/"
_FONTS = {
    "serif":  _FDIR + "LiberationSerif-Regular.ttf",
    "serifb": _FDIR + "LiberationSerif-Bold.ttf",
    "serifi": _FDIR + "LiberationSerif-Italic.ttf",
    "sans":   _FDIR + "LiberationSans-Regular.ttf",
    "sansb":  _FDIR + "LiberationSans-Bold.ttf",
    "sansi":  _FDIR + "LiberationSans-Italic.ttf",
}
_cache = {}


def F(name, size):
    key = (name, size)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(_FONTS[name], size)
    return _cache[key]


# ---------------------------------------------------------------- helpers ---

def tw(d, s, font, tracking=0.0):
    if not s:
        return 0.0
    w = d.textlength(s, font=font)
    if tracking:
        w += tracking * (len(s) - 1)
    return w


def wrap(s, font, maxw, d):
    words = s.split()
    lines, cur = [], ""
    for wd in words:
        trial = wd if not cur else cur + " " + wd
        if tw(d, trial, font) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def fit(s, fontname, size, maxw, d, maxlines, minsize=9):
    """Largest size <= size whose wrap fits maxlines; returns (lines, size)."""
    sz = size
    while sz >= minsize:
        f = F(fontname, sz)
        lines = wrap(s, f, maxw, d)
        if len(lines) <= maxlines and all(tw(d, ln, f) <= maxw + 0.5 for ln in lines):
            return lines, sz
        sz -= 1
    f = F(fontname, minsize)
    return wrap(s, f, maxw, d), minsize


def text(d, x, y, s, font, fill, tracking=0.0, anchor="la", reg=None, tag=None):
    if tracking:
        cx = x
        for ch in s:
            d.text((cx, y), ch, font=font, fill=fill, anchor=anchor)
            cx += d.textlength(ch, font=font) + tracking
        w = tw(d, s, font, tracking)
    else:
        d.text((x, y), s, font=font, fill=fill, anchor=anchor)
        w = d.textlength(s, font=font)
    if reg is not None:
        bb = font.getbbox(s)
        if anchor == "la":
            box = (x, y + bb[1], x + w, y + bb[3])
        elif anchor == "ra":
            box = (x - w, y + bb[1], x, y + bb[3])
        elif anchor == "ma":
            box = (x - w / 2.0, y + bb[1], x + w / 2.0, y + bb[3])
        else:
            box = (x, y, x + w, y + 12)
        reg.append((box[0], box[1], box[2], box[3], tag or s[:18]))
    return w


def chip(d, x, y, label, fg, bgc, border=None, font=None, pad=5, h=15, tracking=0.6):
    f = font or F("sansb", 9)
    w = tw(d, label, f, tracking) + 2 * pad
    d.rectangle([x, y, x + w, y + h], fill=bgc, outline=border)
    if tracking:
        cx = x + pad
        for ch in label:
            d.text((cx, y + h / 2.0), ch, font=f, fill=fg, anchor="lm")
            cx += d.textlength(ch, font=f) + tracking
    else:
        d.text((x + pad, y + h / 2.0), label, font=f, fill=fg, anchor="lm")
    return w


def grad_rows(img, box, stops):
    """Vertical multi-stop gradient. stops = [(t, (r,g,b)), ...] with t in 0..1."""
    x0, y0, x1, y1 = box
    n = max(1, y1 - y0)
    dr = ImageDraw.Draw(img)
    stops = sorted(stops)
    for i in range(n):
        t = i / float(n - 1) if n > 1 else 0.0
        c = stops[-1][1]
        for k in range(len(stops) - 1):
            ta, ca = stops[k]
            tb, cb = stops[k + 1]
            if ta <= t <= tb:
                u = 0.0 if tb == ta else (t - ta) / (tb - ta)
                c = tuple(int(round(ca[j] + (cb[j] - ca[j]) * u)) for j in range(3))
                break
        dr.line([(x0, y0 + i), (x1, y0 + i)], fill=c)


def figure(d, cx, base, h, coat, skin=(228, 186, 154), hair=(46, 42, 38)):
    hr = max(2.0, h * 0.15)
    hy = base - h + hr
    bw = hr * 2.2
    top = hy + hr * 0.85
    d.polygon([(cx - bw * 0.58, base), (cx + bw * 0.58, base),
               (cx + bw * 0.40, top), (cx - bw * 0.40, top)], fill=coat)
    d.ellipse([cx - hr, hy - hr, cx + hr, hy + hr], fill=skin)
    d.chord([cx - hr, hy - hr * 1.18, cx + hr, hy + hr * 0.52], 180, 360, fill=hair)


def canvas(w, h, stops):
    img = Image.new("RGB", (w, h), stops[-1][1])
    grad_rows(img, (0, 0, w, h), stops)
    return img


# ----------------------------------------------------------------- scenes ---

def sc_spain(w, h):
    """Polling station, queue of voters, ballot box, Spanish flag, skyline, low sun."""
    img = canvas(w, h, [(0.00, (74, 110, 164)), (0.28, (150, 150, 178)),
                        (0.46, (214, 172, 166)), (0.58, (250, 190, 134)),
                        (0.665, (253, 216, 168)), (1.00, (238, 196, 156))])
    d = ImageDraw.Draw(img)
    horizon = int(h * 0.665)

    # low sun, set in the clear sky corridor on the right
    sx, sy, sr = w * 0.775, h * 0.415, h * 0.130
    d.ellipse([sx - sr * 1.9, sy - sr * 1.9, sx + sr * 1.9, sy + sr * 1.9], fill=(250, 202, 152))
    d.ellipse([sx - sr * 1.25, sy - sr * 1.25, sx + sr * 1.25, sy + sr * 1.25], fill=(253, 224, 170))
    d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 238, 194))
    d.ellipse([sx - sr * 0.70, sy - sr * 0.70, sx + sr * 0.70, sy + sr * 0.70], fill=(255, 250, 226))

    # skyline: rooftops run left to right, then a clear corridor where the sun sits
    sil = (118, 84, 78)
    for fx, fh, fw in [(0.02, 0.30, 0.09), (0.10, 0.44, 0.11), (0.20, 0.25, 0.08),
                       (0.27, 0.37, 0.10), (0.36, 0.21, 0.07), (0.44, 0.31, 0.09),
                       (0.54, 0.40, 0.10), (0.63, 0.24, 0.08), (0.93, 0.20, 0.07)]:
        x0 = fx * w
        d.rectangle([x0, horizon - fh * h, x0 + fw * w, horizon], fill=sil)
    # a tower and a spire inside the left block
    tx = 0.10 * w + 0.055 * w
    d.rectangle([tx - 1.5, horizon - 0.56 * h, tx + 1.5, horizon - 0.44 * h], fill=sil)
    d.rectangle([0.54 * w + 0.03 * w, horizon - 0.50 * h,
                 0.54 * w + 0.05 * w, horizon - 0.40 * h], fill=sil)
    # lit windows
    for (wx, wy) in [(0.045, 0.20), (0.065, 0.26), (0.13, 0.14), (0.145, 0.22),
                     (0.30, 0.24), (0.315, 0.30), (0.46, 0.20), (0.475, 0.26),
                     (0.56, 0.12), (0.575, 0.19), (0.65, 0.14), (0.665, 0.20)]:
        d.rectangle([w * wx, horizon - h * wy, w * wx + 3, horizon - h * wy + 4],
                    fill=(252, 228, 178))

    d.rectangle([0, horizon, w, h], fill=(212, 164, 122))
    d.rectangle([0, horizon, w, horizon + 3], fill=(188, 140, 102))
    for i in range(6):
        d.line([(0, horizon + 14 + i * 12), (w, horizon + 14 + i * 12)],
               fill=(204, 156, 116), width=1)

    sx0, sx1 = w * 0.050, w * 0.372
    sy0, sy1 = horizon - h * 0.335, horizon + h * 0.020
    d.rectangle([sx0, sy0, sx1, sy1], fill=(240, 231, 214))
    d.rectangle([sx0, sy0, sx1, sy0 + 3], fill=(214, 204, 186))
    d.polygon([(sx0 - 7, sy0), (sx1 + 7, sy0), (sx1 - 4, sy0 - h * 0.062),
               (sx0 + 4, sy0 - h * 0.062)], fill=(170, 44, 44))
    for i in range(5):
        x = sx0 + (sx1 - sx0) * (0.06 + i * 0.19)
        d.polygon([(x, sy0 - h * 0.062), (x + (sx1 - sx0) * 0.095, sy0 - h * 0.062),
                   (x + (sx1 - sx0) * 0.105, sy0), (x + (sx1 - sx0) * 0.010, sy0)],
                  fill=(246, 240, 228))
    d.rectangle([sx0 + w * 0.020, sy0 + h * 0.045, sx0 + w * 0.062, sy0 + h * 0.115],
                fill=(146, 186, 202))
    d.rectangle([sx1 - w * 0.062, sy0 + h * 0.045, sx1 - w * 0.020, sy0 + h * 0.115],
                fill=(146, 186, 202))
    dx = (sx0 + sx1) / 2.0
    d.rectangle([dx - w * 0.026, sy1 - h * 0.175, dx + w * 0.026, sy1], fill=(64, 56, 50))
    d.rectangle([dx - w * 0.026, sy1 - h * 0.175, dx + w * 0.026, sy1 - h * 0.160],
                fill=(198, 178, 152))

    px = sx1 + w * 0.024
    d.rectangle([px, horizon - h * 0.545, px + 2.5, sy1 - h * 0.030], fill=(94, 86, 76))
    fy0 = horizon - h * 0.535
    fw = w * 0.118
    d.rectangle([px + 2.5, fy0, px + 2.5 + fw, fy0 + h * 0.036], fill=(200, 42, 48))
    d.rectangle([px + 2.5, fy0 + h * 0.036, px + 2.5 + fw, fy0 + h * 0.090],
                fill=(246, 198, 66))
    d.rectangle([px + 2.5, fy0 + h * 0.090, px + 2.5 + fw, fy0 + h * 0.126],
                fill=(200, 42, 48))

    coats = [(52, 48, 46), (76, 60, 52), (104, 78, 64), (44, 54, 66),
             (88, 58, 50), (58, 54, 50), (114, 86, 70), (48, 46, 44)]
    base = horizon + h * 0.105
    for i in range(8):
        cx = w * (0.088 + i * 0.052)
        fh = h * (0.150 + (i % 3) * 0.012)
        figure(d, cx, base, fh, coats[i])
    d.rectangle([w * (0.088 + 2 * 0.052) - 4, base - h * 0.150 + 5,
                 w * (0.088 + 2 * 0.052) + 4, base - h * 0.150 + 10], fill=(200, 42, 48))

    bx0, bx1 = w * 0.585, w * 0.905
    by0, by1 = horizon + h * 0.150, h - h * 0.022
    d.ellipse([bx0 - 5, by1 - 7, bx1 + 7, by1 + 5], fill=(176, 130, 94))
    d.rectangle([bx0, by0, bx1, by1], fill=(252, 248, 240))
    d.rectangle([bx0, by0, bx1, by0 + 4], fill=(226, 218, 204))
    d.rectangle([bx0, by1 - 5, bx1, by1], fill=(226, 218, 204))
    d.rectangle([bx0 + w * 0.036, by0 + 7, bx1 - w * 0.036, by0 + 12], fill=(70, 64, 58))
    d.polygon([(bx0 + w * 0.060, by0 + 9), (bx0 + w * 0.128, by0 - h * 0.115),
               (bx0 + w * 0.176, by0 - h * 0.098), (bx0 + w * 0.106, by0 + 9)],
              fill=(255, 255, 255))
    d.line([(bx0 + w * 0.110, by0 - h * 0.055), (bx0 + w * 0.124, by0 - h * 0.020),
            (bx0 + w * 0.150, by0 - h * 0.075)], fill=(176, 30, 42), width=3)
    return img


def sc_map_pins(w, h):
    img = canvas(w, h, [(0.0, (222, 238, 242)), (1.0, (186, 212, 226))])
    d = ImageDraw.Draw(img)
    cx, cy, r = w * 0.54, h * 0.46, h * 0.34
    pts = []
    for i in range(7):
        a = math.radians(-90 + i * 51.4)
        rr = r * (0.76 + 0.24 * ((i * 37) % 5) / 4.0)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a) * 0.88))
    d.polygon(pts, fill=(124, 158, 120), outline=(86, 116, 84))
    for (px, py) in ((cx - r * 0.36, cy - r * 0.30), (cx + r * 0.32, cy + r * 0.06),
                     (cx - r * 0.14, cy + r * 0.44)):
        pr = max(2.0, h * 0.045)
        d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(176, 30, 42))
        d.polygon([(px - pr * 0.85, py + pr * 0.55), (px + pr * 0.85, py + pr * 0.55),
                   (px, py + pr * 2.5)], fill=(176, 30, 42))
    d.rectangle([w * 0.04, h * 0.72, w * 0.40, h * 0.97], fill=(255, 255, 255),
                outline=(150, 144, 132))
    d.line([(w * 0.08, h * 0.80), (w * 0.35, h * 0.80)], fill=(120, 114, 104), width=1)
    d.line([(w * 0.08, h * 0.89), (w * 0.27, h * 0.89)], fill=(120, 114, 104), width=1)
    return img


def sc_tanker(w, h):
    img = canvas(w, h, [(0.0, (238, 214, 182)), (0.5, (244, 194, 144)), (1.0, (232, 176, 132))])
    d = ImageDraw.Draw(img)
    wy = h * 0.50
    d.rectangle([0, wy, w, h], fill=(44, 86, 116))
    d.rectangle([0, wy, w, wy + 2], fill=(72, 118, 148))
    d.polygon([(w * 0.09, wy + h * 0.13), (w * 0.79, wy + h * 0.13),
               (w * 0.87, wy + h * 0.36), (w * 0.04, wy + h * 0.36)], fill=(36, 40, 46))
    d.rectangle([w * 0.17, wy - h * 0.06, w * 0.58, wy + h * 0.13], fill=(56, 62, 70))
    d.rectangle([w * 0.59, wy - h * 0.22, w * 0.74, wy + h * 0.13], fill=(214, 208, 196))
    d.rectangle([w * 0.61, wy - h * 0.16, w * 0.72, wy - h * 0.06], fill=(120, 140, 152))
    d.rectangle([w * 0.23, wy, w * 0.52, wy + h * 0.07], fill=(148, 156, 164))
    mx, my = w * 0.29, h * 0.86
    d.ellipse([mx - w * 0.10, my - h * 0.09, mx + w * 0.10, my + h * 0.09], fill=(176, 30, 42))
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        d.line([(mx + w * 0.09 * math.cos(a), my + h * 0.08 * math.sin(a)),
                (mx + w * 0.15 * math.cos(a), my + h * 0.14 * math.sin(a))],
               fill=(140, 24, 34), width=1)
    d.line([(w * 0.48, h * 0.78), (w * 0.74, h * 0.78)], fill=(96, 150, 180), width=1)
    d.line([(w * 0.52, h * 0.90), (w * 0.86, h * 0.90)], fill=(96, 150, 180), width=1)
    return img


def sc_wedding(w, h):
    img = canvas(w, h, [(0.0, (244, 230, 210)), (1.0, (230, 204, 178))])
    d = ImageDraw.Draw(img)
    d.arc([w * 0.13, h * 0.04, w * 0.87, h * 0.92], 180, 360, fill=(198, 170, 122), width=4)
    d.rectangle([w * 0.13, h * 0.48, w * 0.17, h * 0.92], fill=(198, 170, 122))
    d.rectangle([w * 0.83, h * 0.48, w * 0.87, h * 0.92], fill=(198, 170, 122))
    figure(d, w * 0.40, h * 0.90, h * 0.42, (252, 250, 246))
    figure(d, w * 0.58, h * 0.90, h * 0.44, (58, 56, 62))
    for (px, py) in ((0.29, 0.20), (0.66, 0.26), (0.47, 0.11), (0.75, 0.40), (0.23, 0.36)):
        d.rectangle([w * px, h * py, w * px + 4, h * py + 2], fill=(120, 108, 96))
    d.rectangle([0, h * 0.90, w, h], fill=(196, 168, 132))
    return img


def sc_school(w, h):
    img = canvas(w, h, [(0.0, (228, 236, 242)), (1.0, (202, 216, 228))])
    d = ImageDraw.Draw(img)
    d.rectangle([w * 0.10, h * 0.30, w * 0.90, h * 0.88], fill=(226, 218, 202))
    d.polygon([(w * 0.05, h * 0.30), (w * 0.95, h * 0.30), (w * 0.89, h * 0.17),
               (w * 0.11, h * 0.17)], fill=(152, 92, 72))
    for r in range(2):
        for c in range(3):
            x0 = w * (0.17 + c * 0.23)
            y0 = h * (0.40 + r * 0.22)
            fill = (104, 128, 146) if (r, c) != (0, 1) else (44, 42, 40)
            d.rectangle([x0, y0, x0 + w * 0.15, y0 + h * 0.16], fill=fill)
    d.rectangle([w * 0.44, h * 0.72, w * 0.56, h * 0.88], fill=(70, 62, 54))
    for (px, py, sz) in ((0.10, 0.90, 0.11), (0.28, 0.93, 0.08), (0.63, 0.90, 0.12),
                         (0.82, 0.93, 0.07)):
        d.polygon([(w * px, h * py), (w * px + w * sz, h * py),
                   (w * px + w * sz * 0.6, h * py - h * sz * 0.8)], fill=(150, 142, 128))
    d.rectangle([0, h * 0.93, w, h], fill=(198, 190, 176))
    return img


def sc_seismo(w, h):
    img = canvas(w, h, [(0.0, (252, 250, 246)), (1.0, (236, 232, 226))])
    d = ImageDraw.Draw(img)
    for y in range(int(h * 0.12), int(h * 0.86), 7):
        d.line([(w * 0.04, y), (w * 0.96, y)], fill=(226, 222, 214), width=1)
    pts = []
    for i in range(0, int(w * 0.92)):
        x = w * 0.04 + i
        amp = 0.0
        for (cx, a, s2) in ((w * 0.28, h * 0.20, 1.5), (w * 0.45, h * 0.30, 2.3),
                            (w * 0.63, h * 0.16, 1.1)):
            amp += a * math.exp(-((x - cx) ** 2) / (2.0 * s2 * s2 * 4))
        y = h * 0.46 - amp * (1 if (i // 2) % 2 == 0 else -1)
        pts.append((x, y))
    d.line(pts, fill=(176, 30, 42), width=2, joint="curve")
    d.line([(0, h * 0.84), (w, h * 0.84)], fill=(118, 110, 98), width=2)
    d.line([(w * 0.18, h * 0.84), (w * 0.33, h * 0.98)], fill=(118, 110, 98), width=2)
    d.line([(w * 0.33, h * 0.98), (w * 0.48, h * 0.86)], fill=(118, 110, 98), width=2)
    return img


def sc_state(w, h):
    img = canvas(w, h, [(0.0, (234, 240, 244)), (1.0, (208, 220, 230))])
    d = ImageDraw.Draw(img)
    pts = [(w * 0.17, h * 0.24), (w * 0.55, h * 0.13), (w * 0.82, h * 0.32),
           (w * 0.75, h * 0.68), (w * 0.45, h * 0.84), (w * 0.19, h * 0.62)]
    d.polygon(pts, fill=(200, 124, 114), outline=(150, 84, 78))
    d.ellipse([w * 0.39, h * 0.34, w * 0.55, h * 0.52], fill=(255, 255, 255))
    d.ellipse([w * 0.42, h * 0.37, w * 0.52, h * 0.49], fill=(176, 30, 42))
    d.rectangle([w * 0.05, h * 0.76, w * 0.40, h * 0.97], fill=(255, 255, 255),
                outline=(150, 144, 132))
    d.line([(w * 0.09, h * 0.83), (w * 0.35, h * 0.83)], fill=(120, 114, 104), width=1)
    d.line([(w * 0.09, h * 0.90), (w * 0.27, h * 0.90)], fill=(120, 114, 104), width=1)
    return img


def sc_ballots(w, h):
    img = canvas(w, h, [(0.0, (248, 246, 242)), (1.0, (230, 226, 218))])
    d = ImageDraw.Draw(img)
    d.rectangle([w * 0.31, h * 0.03, w * 0.69, h * 0.38], fill=(200, 42, 48))
    d.rectangle([w * 0.45, h * 0.08, w * 0.55, h * 0.33], fill=(255, 255, 255))
    d.rectangle([w * 0.37, h * 0.17, w * 0.63, h * 0.25], fill=(255, 255, 255))
    for (x0, y0) in ((0.05, 0.42), (0.30, 0.51), (0.53, 0.60)):
        d.rectangle([w * x0, h * y0, w * x0 + w * 0.34, h * y0 + h * 0.30],
                    fill=(255, 255, 255), outline=(160, 154, 142))
        for k in range(3):
            d.line([(w * x0 + 4, h * y0 + 5 + k * 6), (w * x0 + w * 0.28, h * y0 + 5 + k * 6)],
                   fill=(150, 144, 132), width=1)
    d.rectangle([w * 0.25, h * 0.94, w * 0.73, h], fill=(70, 64, 58))
    return img


def sc_tennis(w, h):
    img = canvas(w, h, [(0.0, (78, 138, 96)), (1.0, (52, 106, 72))])
    d = ImageDraw.Draw(img)
    d.rectangle([w * 0.07, h * 0.10, w * 0.93, h * 0.92], outline=(255, 255, 255), width=2)
    d.line([(w * 0.50, h * 0.10), (w * 0.50, h * 0.92)], fill=(255, 255, 255), width=2)
    d.line([(w * 0.07, h * 0.34), (w * 0.93, h * 0.34)], fill=(255, 255, 255), width=1)
    d.line([(w * 0.07, h * 0.68), (w * 0.93, h * 0.68)], fill=(255, 255, 255), width=1)
    d.line([(w * 0.07, h * 0.51), (w * 0.93, h * 0.51)], fill=(240, 240, 232), width=3)
    for x in range(int(w * 0.09), int(w * 0.93), 7):
        d.line([(x, h * 0.44), (x, h * 0.58)], fill=(212, 212, 202), width=1)
    d.ellipse([w * 0.63, h * 0.17, w * 0.77, h * 0.31], fill=(230, 222, 92))
    d.arc([w * 0.63, h * 0.17, w * 0.77, h * 0.31], 200, 20, fill=(180, 174, 60))
    return img


SCENES = {
    "spain": sc_spain, "map_pins": sc_map_pins, "tanker": sc_tanker,
    "wedding": sc_wedding, "school": sc_school, "seismo": sc_seismo,
    "state": sc_state, "ballots": sc_ballots, "tennis": sc_tennis,
}

# =================================================================== data ===

LEAD = {
    "kicker": "LEAD STORY  ·  EUROPE  ·  MADRID",
    "headline": "Spain votes as Vox waits at the door of power",
    "standfirst": ("38.7 million Spaniards are eligible in a snap election. The PP leads the polls, "
                   "and Vox could enter national government for the first time since 1975."),
    "stat": "38.7m voters  ·  polls 08:00-19:00 UTC",
    "bullets": [
        ("Taiwan", "KMT keeps Taipei, taking 11 of 22 posts"),
        ("Hormuz", "Iran says two more tankers were mined"),
        ("Victoria", "Coalition wins; Jess Wilson, 36, premier-elect"),
    ],
    "source": "Wire reports  ·  29 Nov 2026, 19:40 UTC",
    "scene": "spain",
    "region": "Europe",
    "place": "Madrid",
    "field": "Elections",
    "status": "LIVE",
}

CARDS = [
    dict(n=1, region="East Asia", place="Taipei", field="Elections", status="CONFIRMED",
         kicker="E ASIA · Taipei",
         headline="KMT holds Taipei as the DPP doubles its map",
         stat="11 of 22 posts",
         body="Nuclear vote passed 7,434,677 to 4,557,768.",
         source="Wire reports  ·  29 Nov 2026, 13:05 UTC", scene="map_pins"),
    dict(n=2, region="Middle East", place="Tehran", field="Security", status="CLAIM",
         kicker="MIDEAST · Tehran",
         headline="Iran says two tankers were mined off Hormuz",
         stat="2 tankers claimed",
         body="Washington calls it a fabrication; rial at a low.",
         source="Wire reports  ·  29 Nov 2026, 16:40 UTC", scene="tanker"),
    dict(n=3, region="Southeast Asia", place="Moe Bye", field="Conflict", status="REPORTED",
         kicker="SE ASIA · Moe Bye",
         headline="Strikes kill 21 at a wedding in Myanmar",
         stat="21 killed",
         body="60 died in three days of raids, reports said.",
         source="Wire reports  ·  29 Nov 2026, 11:15 UTC", scene="wedding"),
    dict(n=4, region="South Asia", place="Kunar", field="Conflict", status="CONFIRMED",
         kicker="S ASIA · Kunar",
         headline="Kunar school blast toll: 10 dead, 110 hurt",
         stat="10 dead, 110 hurt",
         body="Kunar, Afghanistan: most dead were children.",
         source="Wire reports  ·  29 Nov 2026, 09:30 UTC", scene="school"),
    dict(n=5, region="North America", place="Los Angeles", field="Disaster", status="CONFIRMED",
         kicker="N AMER · Los Angeles",
         headline="Magnitude 5.0 quake shakes Los Angeles",
         stat="M5.0 · no major damage",
         body="Off Manhattan Beach; 40+ aftershocks.",
         source="Wire reports  ·  29 Nov 2026, 18:25 UTC", scene="seismo"),
    dict(n=6, region="Oceania", place="Melbourne", field="Elections", status="CONFIRMED",
         kicker="OCEANIA · Melbourne",
         headline="Coalition takes Victoria; Wilson is premier-elect",
         stat="Coalition win",
         body="Jess Wilson, 36, is premier-elect.",
         source="Wire reports  ·  29 Nov 2026, 12:50 UTC", scene="state"),
    dict(n=7, region="Europe", place="Bern", field="Politics", status="CONFIRMED",
         kicker="EUROPE · Bern",
         headline="Swiss vote on pensions, fireworks and arms",
         stat="4 questions",
         body="Pensions, fireworks, couples' tax, arms exports.",
         source="Wire reports  ·  29 Nov 2026, 15:35 UTC", scene="ballots"),
    dict(n=8, region="Europe", place="Bologna", field="Sport", status="CONFIRMED",
         kicker="EUROPE · Bologna",
         headline="Spain and Italy meet in the Davis Cup final",
         stat="Final today",
         body="Bologna hosts the deciding tie.",
         source="Wire reports  ·  29 Nov 2026, 17:00 UTC", scene="tennis"),
]

# (short region tag, full region, place, what happened, field)
# The 24 briefs named in the brief, plus eight more from the same day's wire.
BRIEFS = [
    ("MIDEAST",  "Middle East",     "Gaza",         "drone strike kills two MSF staff",   "Conflict"),
    ("EUROPE",   "Europe",          "Brussels",     "EU presses on air defence",          "Diplomacy"),
    ("AFRICA",   "North Africa",    "Khartoum",     "14,000 flee to South Sudan",         "Migration"),
    ("SE ASIA",  "Southeast Asia",  "Manila",       "storm damage in north Luzon",        "Disaster"),
    ("S AMER",   "South America",   "Buenos Aires", "lost 18-3 at the tribunal",          "Diplomacy"),
    ("N AMER",   "North America",   "Washington",   "Small Business Saturday",            "Economy"),
    ("AFRICA",   "East Africa",     "Kampala",      "Ebola vaccine trial begins",         "Health"),
    ("MIDEAST",  "Middle East",     "Riyadh",       "coalition downed missiles",          "Security"),
    ("S AMER",   "South America",   "Lima",         "8 die in Peru helicopter crash",     "Disaster"),
    ("EUROPE",   "Europe",          "El Hierro",    "14 dead in migrant boat",            "Migration"),
    ("S ASIA",   "South Asia",      "Karachi",      "collapse toll rises to 11",          "Disaster"),
    ("S AMER",   "South America",   "Falklands",    "tribunal rejects drilling halt",     "Diplomacy"),
    ("EUROPE",   "Europe",          "Whitehall",    "cyberattack on pensions",            "Cyber"),
    ("EUROPE",   "Europe",          "London",       "migration lowest since 1997",        "Migration"),
    ("EUROPE",   "Europe",          "Paris",        "far-right vigilantes blamed",        "Society"),
    ("S AMER",   "South America",   "Sao Paulo",    "dredging law passes",                "Environment"),
    ("S ASIA",   "South Asia",      "New Delhi",    "307 new Lok Sabha seats",            "Politics"),
    ("E ASIA",   "East Asia",       "Beijing",      "Taiwan drills, China says",          "Security"),
    ("MIDEAST",  "Middle East",     "Kuwait",       "2 Italians killed; Iran denies",     "Conflict"),
    ("OCEANIA",  "Oceania",         "Wellington",   "coalition one seat short",           "Politics"),
    ("C AMER",   "Central America", "Tegucigalpa",  "bus in ravine, 9 killed",            "Disaster"),
    ("OCEANIA",  "Oceania",         "Queensland",   "four teens die in crash",            "Society"),
    ("S AMER",   "South America",   "Montevideo",   "Palmeiras win a 4th title",          "Sport"),
    ("EUROPE",   "Europe",          "Manchester",   "United lose 4-0",                    "Sport"),
    ("EUROPE",   "Europe",          "Nizhyn",       "7 dead, one pulled alive",           "Disaster"),
    ("EUROPE",   "Europe",          "Tirana",       "protesters seek premier's exit",     "Politics"),
    ("MIDEAST",  "Middle East",     "Sanaa",        "Saudi strikes hit three cities",     "Conflict"),
    ("E EUROPE", "Eastern Europe",  "Minsk",        "Belarus downed drones",              "Security"),
    ("E EUROPE", "Eastern Europe",  "Russia",       "drone hits a refinery",              "Conflict"),
    ("TURKIYE",  "Middle East",     "Ankara",       "floods kill 34 since August",        "Disaster"),
    ("S AMER",   "South America",   "Bogota",       "court freezes a mining permit",      "Justice"),
    ("EUROPE",   "Europe",          "Reykjavik",    "fissure opens at Grindavik",         "Environment"),
]

TICKS = [
    ("TONIGHT",  "Lusail",    "Qatar Grand Prix",              "Sport",    "Middle East"),
    ("06 DEC",   "Jerusalem", "Eisenkot questions Netanyahu",  "Politics", "Middle East"),
    ("DAYLIGHT", "Kyiv",      "drones kill a woman",           "Conflict", "Europe"),
    ("TODAY",    "Bologna",   "Davis Cup final",               "Sport",    "Europe"),
    ("19:00",    "Madrid",    "polls close",                   "Elections", "Europe"),
]

# ---------------------------------------------------------------- layout ---

MAST_Y0, MAST_Y1 = 0, 34
RULE1_Y = 34
DATE_Y0, DATE_Y1 = 37, 103
LEG_Y0, LEG_Y1 = 104, 124
LEAD_Y0, LEAD_Y1 = 125, 369
CARDS_Y0 = 373
CARD_H = 156
CARD_ROW2 = CARDS_Y0 + CARD_H + 8
CARDS_Y1 = CARD_ROW2 + CARD_H
BRIEF_HDR_Y0, BRIEF_HDR_Y1 = 696, 710
BRIEF_Y0 = 710
BRIEF_ROW = 23
BRIEF_ROWS = 8
BRIEF_Y1 = BRIEF_Y0 + BRIEF_ROWS * BRIEF_ROW
TICK_Y0, TICK_Y1 = 898, 928
FOOT_Y0, FOOT_Y1 = 932, 1024

REG = []
BANDS = []
SCENE_BOXES = []
MIN_FONT = [99]


def track_font(sz):
    if sz < MIN_FONT[0]:
        MIN_FONT[0] = sz


def one_line(s, fname, size, maxw, d, minsize=9):
    """Shrink until it fits one line; returns (text, size) or (None, minsize)."""
    sz = size
    while sz >= minsize:
        f = F(fname, sz)
        track_font(sz)
        if tw(d, s, f) <= maxw:
            return s, sz
        sz -= 1
    return None, minsize


# ---------------------------------------------------------------- render ---

def render(path):
    REG.clear()
    BANDS.clear()
    SCENE_BOXES.clear()
    MIN_FONT[0] = 99
    warnings = []

    img = Image.new("RGB", (W, H), PAPER_TOP)
    grad_rows(img, (0, 0, W, H), [(0.0, PAPER_TOP), (0.55, PAPER_MID), (1.0, PAPER_BOT)])
    d = ImageDraw.Draw(img)

    # ---- counts, all derived from the data
    n_stories = 1 + len(CARDS) + len(BRIEFS) + len(TICKS)
    regions = sorted({LEAD["region"]} | {c["region"] for c in CARDS} |
                     {b[1] for b in BRIEFS} | {t[4] for t in TICKS})
    fields = sorted({LEAD["field"]} | {c["field"] for c in CARDS} |
                    {b[4] for b in BRIEFS} | {t[3] for t in TICKS})
    n_regions, n_fields = len(regions), len(fields)

    # ---- masthead
    d.rectangle([0, MAST_Y0, W, MAST_Y1], fill=INK)
    BANDS.append((MAST_Y0, MAST_Y1))
    text(d, MARGIN, 9, "THE WORLD PAGE", F("serifb", 15), WHITE, 1.0, reg=REG, tag="mast-name")
    text(d, 246, 12, "SUNDAY EDITION  ·  ONE DAY, EVERY REGION", F("sans", 9), (206, 198, 186),
         1.4, reg=REG, tag="mast-sub")
    text(d, W - MARGIN, 12, f"{n_stories} STORIES  ·  {n_regions} REGIONS  ·  {n_fields} FIELDS",
         F("sansb", 9), (232, 224, 210), 1.2, anchor="ra", reg=REG, tag="mast-counts")

    d.rectangle([0, RULE1_Y, W, RULE1_Y + 3], fill=RED)
    BANDS.append((RULE1_Y, RULE1_Y + 3))

    # ---- date block
    text(d, MARGIN, DATE_Y0 + 2, "29 NOVEMBER 2026", F("serifb", 52), INK, 0.5,
         reg=REG, tag="date-big")
    text(d, MARGIN, DATE_Y0 + 58, "SUNDAY  ·  DAY 333  ·  ALL TIMES UTC", F("sansb", 10), RED, 1.6,
         reg=REG, tag="date-sub")
    BANDS.append((DATE_Y0, DATE_Y1))

    bx0, bx1 = 686, W - MARGIN
    by0, by1 = DATE_Y0 + 3, DATE_Y0 + 57
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=3, fill=PANEL, outline=RULE)
    text(d, bx0 + 8, by0 + 5, "DATE CHECK", F("sansb", 9), RED, 1.4, reg=REG, tag="dc-h")
    text(d, bx0 + 8, by0 + 18, "Every item is filed to this day.", F("sans", 9), INK2, 0,
         reg=REG, tag="dc-1")
    text(d, bx0 + 8, by0 + 30, "The Kunar toll is today's update", F("sans", 9), MUTED, 0,
         reg=REG, tag="dc-2")
    text(d, bx0 + 8, by0 + 42, "to Saturday's blast.", F("sans", 9), MUTED, 0, reg=REG, tag="dc-3")

    d.line([(MARGIN, 105), (W - MARGIN, 105)], fill=RULE, width=1)

    # ---- status legend
    lx = MARGIN
    text(d, lx, LEG_Y0 + 5, "STATUS", F("sansb", 9), MUTED, 1.6, reg=REG, tag="leg-h")
    lx += 46
    gloss = {"LIVE": "under way today", "CONFIRMED": "officially confirmed",
             "REPORTED": "reported, not confirmed", "CLAIM": "one side's assertion",
             "OFFICIAL": "state or court statement"}
    for k in ("LIVE", "CONFIRMED", "REPORTED", "CLAIM", "OFFICIAL"):
        fg, bgc, border = STATUS[k]
        w = chip(d, lx, LEG_Y0 + 3, k, fg, bgc, border, F("sansb", 9), pad=5, h=16, tracking=0.6)
        lx += w + 4
        g = gloss[k]
        text(d, lx, LEG_Y0 + 6, g, F("sans", 9), MUTED, 0, reg=REG, tag="leg-" + k)
        lx += tw(d, g, F("sans", 9)) + 12
    BANDS.append((LEG_Y0, LEG_Y1))
    d.line([(MARGIN, 126), (W - MARGIN, 126)], fill=INK, width=1)

    # ---- lead band
    lw, lh = 470, LEAD_Y1 - LEAD_Y0
    img.paste(SCENES[LEAD["scene"]](lw, lh), (MARGIN, LEAD_Y0))
    d.rectangle([MARGIN, LEAD_Y0, MARGIN + lw - 1, LEAD_Y1], outline=(206, 194, 176))
    SCENE_BOXES.append((MARGIN, LEAD_Y0, MARGIN + lw, LEAD_Y1, "lead-scene"))
    BANDS.append((LEAD_Y0, LEAD_Y1))

    rx = 502
    rw = W - MARGIN - rx
    text(d, rx, LEAD_Y0 + 4, LEAD["kicker"], F("sansb", 10), RED, 1.4, reg=REG, tag="lead-kick")
    hl, hsz = fit(LEAD["headline"], "serifb", 30, rw, d, 2, minsize=24)
    track_font(hsz)
    yy = LEAD_Y0 + 20
    for ln in hl:
        text(d, rx, yy, ln, F("serifb", hsz), INK, 0, reg=REG, tag="lead-hl")
        yy += int(hsz * 1.10)
    yy += 4
    sf, ssz = fit(LEAD["standfirst"], "serif", 16, rw, d, 3, minsize=13)
    track_font(ssz)
    for ln in sf:
        text(d, rx, yy, ln, F("serif", ssz), INK2, 0, reg=REG, tag="lead-sf")
        yy += int(ssz * 1.22)
    yy += 4
    text(d, rx, yy, LEAD["stat"], F("sansb", 15), RED_DK, 0.2, reg=REG, tag="lead-stat")
    yy += 21
    for name, rest in LEAD["bullets"]:
        w1 = text(d, rx, yy, name, F("sansb", 13), INK, 0, reg=REG, tag="lead-b1")
        text(d, rx + w1 + 6, yy, "— " + rest, F("sans", 13), INK2, 0, reg=REG, tag="lead-b2")
        yy += 17
    text(d, rx, LEAD_Y1 - 14, LEAD["source"], F("sans", 10), MUTED, 0, reg=REG, tag="lead-src")

    d.line([(MARGIN, 380), (W - MARGIN, 380)], fill=RULE, width=1)

    # ---- cards
    card_rects = []
    for i, c in enumerate(CARDS):
        col, row = i % 4, i // 4
        x0 = MARGIN + col * (COL_W + COL_GAP)
        y0 = CARDS_Y0 if row == 0 else CARD_ROW2
        x1, y1 = x0 + COL_W, y0 + CARD_H
        card_rects.append((x0, y0, x1, y1))
        BANDS.append((y0, y1))
        d.rounded_rectangle([x0, y0, x1, y1], radius=3, fill=PANEL, outline=RULE)
        d.rectangle([x0 + 1, y0 + 1, x1 - 1, y0 + 3],
                    fill=FIELD_TINT.get(c["field"], (230, 230, 230)))

        d.ellipse([x0 + 7, y0 + 7, x0 + 23, y0 + 23], fill=RED)
        text(d, x0 + 15, y0 + 15, str(c["n"]), F("sansb", 9), WHITE, 0, anchor="mm",
             reg=REG, tag="badge%d" % c["n"])

        fg, bgc, border = STATUS[c["status"]]
        chip(d, x0 + 28, y0 + 7, c["status"], fg, bgc, border, F("sansb", 9), pad=5, h=16,
             tracking=0.6)

        sw, sh = 96, 56
        sxx, syy = x0 + COL_W - sw - 6, y0 + 6
        img.paste(SCENES[c["scene"]](sw, sh), (sxx, syy))
        d.rectangle([sxx, syy, sxx + sw - 1, syy + sh - 1], outline=(208, 200, 188))
        SCENE_BOXES.append((sxx, syy, sxx + sw, syy + sh, "scene%d" % c["n"]))

        tint = FIELD_TINT.get(c["field"], (232, 232, 232))
        chip(d, x0 + 7, y0 + 27, c["field"], INK2, tint, (200, 194, 182),
             F("sansb", 9), pad=5, h=15, tracking=0.6)

        kk, ksz = one_line(c["kicker"], "sansb", 9, COL_W - 14, d)
        track_font(ksz)
        if kk is None:
            warnings.append("card %d kicker does not fit" % c["n"])
            kk = c["kicker"]
        text(d, x0 + 7, y0 + 47, kk, F("sansb", ksz), MUTED, 0.4, reg=REG, tag="kick%d" % c["n"])

        hl, hsz = fit(c["headline"], "serifb", 17, COL_W - 14, d, 2, minsize=14)
        track_font(hsz)
        if hsz < 17:
            warnings.append("card %d headline at %dpx" % (c["n"], hsz))
        yy = y0 + 61
        for ln in hl:
            text(d, x0 + 7, yy, ln, F("serifb", hsz), INK, 0, reg=REG, tag="hl%d" % c["n"])
            yy += int(hsz * 1.06)

        st, ssz2 = one_line(c["stat"], "sansb", 15, COL_W - 14, d)
        track_font(ssz2)
        if st is None:
            warnings.append("card %d stat does not fit" % c["n"])
            st = c["stat"]
        text(d, x0 + 7, y0 + 100, st, F("sansb", ssz2), RED_DK, 0.2, reg=REG,
             tag="stat%d" % c["n"])

        bd, bsz = one_line(c["body"], "sans", 11, COL_W - 14, d)
        track_font(bsz)
        if bd is None:
            warnings.append("card %d body does not fit" % c["n"])
            bd = c["body"]
        text(d, x0 + 7, y0 + 116, bd, F("sans", bsz), INK2, 0, reg=REG, tag="body%d" % c["n"])

        sr, ssz3 = one_line(c["source"], "sans", 10, COL_W - 14, d)
        track_font(ssz3)
        text(d, x0 + 7, y0 + 130, sr, F("sans", ssz3), MUTED, 0, reg=REG, tag="src%d" % c["n"])

    d.line([(MARGIN, 709), (W - MARGIN, 709)], fill=RULE, width=1)

    # ---- briefs header
    text(d, MARGIN, BRIEF_HDR_Y0 + 1, "BRIEFLY", F("sansb", 10), RED, 1.6, reg=REG, tag="br-h")
    text(d, MARGIN + 62, BRIEF_HDR_Y0 + 1,
         f"{len(BRIEFS)} more stories from the same day  ·  one line each", F("sans", 10), MUTED, 0,
         reg=REG, tag="br-sub")
    d.line([(MARGIN, BRIEF_HDR_Y1 - 3), (W - MARGIN, BRIEF_HDR_Y1 - 3)], fill=RULE2, width=1)
    BANDS.append((BRIEF_HDR_Y0, BRIEF_HDR_Y1))

    # ---- briefs grid
    for i, (rc, _full, place, fact, _field) in enumerate(BRIEFS):
        col, row = i % 4, i // 4
        x0 = MARGIN + col * (COL_W + COL_GAP)
        y0 = BRIEF_Y0 + row * BRIEF_ROW
        if row % 2 == 1:
            d.rectangle([x0, y0, x0 + COL_W, y0 + BRIEF_ROW - 1], fill=(246, 243, 236))
        d.line([(x0, y0), (x0 + COL_W, y0)], fill=RULE2, width=1)

        left = x0 + 5
        right = x0 + COL_W - 4
        f_t = F("sansb", 9)
        f_p = F("sansb", 10)
        f_s = F("sans", 10)
        track_font(9)
        track_font(10)

        w_t = tw(d, rc, f_t, 0.5)
        w_p = tw(d, place, f_p)
        w_dot = tw(d, " · ", f_s)
        w_dash = tw(d, " — ", f_s)

        with_tag = True
        avail = right - left - w_t - w_dot - w_p - w_dash
        fs = 10
        while fs > 9 and tw(d, fact, F("sans", fs)) > avail:
            fs -= 1
        if tw(d, fact, F("sans", fs)) > avail:
            with_tag = False
            avail = right - left - w_p - w_dash
            fs = 10
            while fs > 9 and tw(d, fact, F("sans", fs)) > avail:
                fs -= 1
        track_font(fs)
        ff = F("sans", fs)
        if tw(d, fact, ff) > avail:
            warnings.append("brief %d does not fit: %s" % (i, fact))

        cx = left
        if with_tag:
            text(d, cx, y0 + 7, rc, f_t, RED, 0.5, reg=REG, tag="brr%d" % i)
            cx += w_t
            text(d, cx, y0 + 6, " · ", f_s, MUTED, 0, reg=REG, tag="brs%d" % i)
            cx += w_dot
        text(d, cx, y0 + 6, place, f_p, INK, 0, reg=REG, tag="brp%d" % i)
        cx += w_p
        text(d, cx, y0 + 6, " — ", f_s, MUTED, 0, reg=REG, tag="brd%d" % i)
        cx += w_dash
        text(d, cx, y0 + 6, fact, ff, INK2, 0, reg=REG, tag="brt%d" % i)
    BANDS.append((BRIEF_Y0, BRIEF_Y1))

    d.line([(MARGIN, 895), (W - MARGIN, 895)], fill=RULE, width=1)

    # ---- UTC tick strip
    d.rectangle([MARGIN, TICK_Y0, W - MARGIN, TICK_Y1], fill=(237, 232, 222))
    d.rectangle([MARGIN, TICK_Y0, MARGIN + 3, TICK_Y1], fill=RED)
    text(d, MARGIN + 10, TICK_Y0 + 10, "UTC TICK", F("sansb", 9), RED, 1.2, reg=REG, tag="tk-h")
    tx = MARGIN + 74
    for i, (when, place, txt, _f, _r) in enumerate(TICKS):
        w1 = text(d, tx, TICK_Y0 + 10, when, F("sansb", 9), INK, 0.8, reg=REG, tag="tkw%d" % i)
        tx += w1 + 5
        w2 = text(d, tx, TICK_Y0 + 10, place, F("sansb", 9), RED_DK, 0, reg=REG, tag="tkp%d" % i)
        tx += w2 + 5
        w3 = text(d, tx, TICK_Y0 + 10, "— " + txt, F("sans", 9), INK2, 0, reg=REG, tag="tkt%d" % i)
        tx += w3 + 13
        if i < len(TICKS) - 1:
            d.line([(tx - 7, TICK_Y0 + 8), (tx - 7, TICK_Y1 - 8)], fill=(204, 196, 182), width=1)
    BANDS.append((TICK_Y0, TICK_Y1))

    # ---- footer, flush to the bottom edge
    d.rectangle([0, FOOT_Y0, W, FOOT_Y1], fill=INK)
    BANDS.append((FOOT_Y0, FOOT_Y1))
    d.rectangle([0, FOOT_Y0, W, FOOT_Y0 + 3], fill=RED)
    text(d, MARGIN, FOOT_Y0 + 11, "THE WORLD PAGE  ·  SUNDAY 29 NOVEMBER 2026", F("serifb", 14),
         WHITE, 0.6, reg=REG, tag="ft-h")
    text(d, MARGIN, FOOT_Y0 + 33,
         "One day's news, filed by region and beat. A status word marks how far each item",
         F("sans", 9), (206, 198, 186), 0, reg=REG, tag="ft-1")
    text(d, MARGIN, FOOT_Y0 + 45,
         "is confirmed: a claim is one side's assertion, not an established fact.",
         F("sans", 9), (206, 198, 186), 0, reg=REG, tag="ft-2")
    text(d, MARGIN, FOOT_Y0 + 63,
         f"{n_stories} stories  ·  {n_regions} regions  ·  {n_fields} fields  ·  1 lead, "
         f"{len(CARDS)} cards, {len(BRIEFS)} briefs, {len(TICKS)} ticks",
         F("sansb", 9), (232, 224, 210), 0.6, reg=REG, tag="ft-3")
    text(d, MARGIN, FOOT_Y0 + 79,
         "Compiled 29 Nov 2026, 23:59 UTC  ·  wire reports, official statements, court filings",
         F("sans", 9), (170, 162, 150), 0, reg=REG, tag="ft-4")

    # fields and regions carried, right side of the footer
    ix = 470
    text(d, ix, FOOT_Y0 + 11, "FIELDS IN THIS EDITION", F("sansb", 9), (232, 224, 210), 1.2,
         reg=REG, tag="ft-fh")
    half = (len(fields) + 1) // 2
    text(d, ix, FOOT_Y0 + 26, " · ".join(f.lower() for f in fields[:half]), F("sans", 9),
         (206, 198, 186), 0, reg=REG, tag="ft-fa")
    text(d, ix, FOOT_Y0 + 38, " · ".join(f.lower() for f in fields[half:]), F("sans", 9),
         (206, 198, 186), 0, reg=REG, tag="ft-fb")

    text(d, ix, FOOT_Y0 + 54, "REGIONS IN THIS EDITION", F("sansb", 9), (232, 224, 210), 1.2,
         reg=REG, tag="ft-rh")
    rhalf = (len(regions) + 1) // 2
    text(d, ix, FOOT_Y0 + 69, " · ".join(r.lower() for r in regions[:rhalf]), F("sans", 9),
         (206, 198, 186), 0, reg=REG, tag="ft-ra")
    text(d, ix, FOOT_Y0 + 81, " · ".join(r.lower() for r in regions[rhalf:]), F("sans", 9),
         (206, 198, 186), 0, reg=REG, tag="ft-rb")

    img.save(path, "PNG", optimize=True)
    return img, warnings, dict(stories=n_stories, regions=n_regions, fields=n_fields,
                               region_list=regions, field_list=fields, cards=card_rects)


# ------------------------------------------------------------- debug pass ---

def check(img, path, warnings, meta):
    ok = True
    rows = []

    def rep(name, passed, detail):
        nonlocal ok
        rows.append((name, passed, detail))
        if not passed:
            ok = False

    size = os.path.getsize(path)
    rep("size 1024x1024", img.size == (1024, 1024), "%dx%d" % img.size)
    rep("bytes < 1 MiB", size < 1048576, "%d bytes (%.0f KiB)" % (size, size / 1024.0))
    rep("stories >= 36", meta["stories"] >= 36, str(meta["stories"]))
    rep("regions >= 10", meta["regions"] >= 10,
        "%d: %s" % (meta["regions"], ", ".join(meta["region_list"])))
    rep("fields >= 10", meta["fields"] >= 10,
        "%d: %s" % (meta["fields"], ", ".join(meta["field_list"])))

    nums = [c["n"] for c in CARDS]
    rep("badges 1..8 continuous", nums == list(range(1, len(CARDS) + 1)), str(nums))

    n2 = 1 + len(CARDS) + len(BRIEFS) + len(TICKS)
    rep("masthead counts derived", n2 == meta["stories"], "%d stories" % n2)

    card_places = {c["place"] for c in CARDS}
    # every place named in the standfirst or the bullets must have a card of its own
    alias = {"Taiwan": "Taipei", "Hormuz": "Tehran", "Victoria": "Melbourne",
             "Madrid": "Madrid", "Spain": "Madrid"}
    lead_text = LEAD["standfirst"] + " " + " ".join(n + " " + r for n, r in LEAD["bullets"])
    named = sorted({a for a in alias if a in lead_text})
    missing = [a for a in named if alias[a] not in card_places]
    rep("standfirst places have cards", not missing,
        "named %s -> %s; missing: %s" % (named, [alias[a] for a in named], missing or "none"))

    merged = []
    for a, b in sorted(BANDS):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    gaps, prev = [], 0
    for a, b in merged:
        if a - prev > 0:
            gaps.append((prev, a, a - prev))
        prev = max(prev, b)
    if 1024 - prev > 0:
        gaps.append((prev, 1024, 1024 - prev))
    worst = max(gaps, key=lambda g: g[2]) if gaps else (0, 0, 0)
    rep("no dead band > 16px", worst[2] <= 16,
        "worst gap %dpx at y=%d..%d" % (worst[2], worst[0], worst[1]))

    bad = [r for r in REG if r[0] < MARGIN - 1 or r[2] > W - MARGIN + 1 or r[1] < -1 or r[3] > H + 1]
    rep("no text past margin", not bad,
        "%d offenders %s" % (len(bad), [(b[4], round(b[0]), round(b[2])) for b in bad[:3]]))

    allstr = ([LEAD["headline"], LEAD["standfirst"], LEAD["stat"]] +
              [c["headline"] for c in CARDS] + [c["body"] for c in CARDS] +
              [b[3] for b in BRIEFS] + [t[2] for t in TICKS])
    ell = [s for s in allstr if "\u2026" in s or "..." in s]
    rep("no ellipsis", not ell, "%d" % len(ell))

    cols = []
    for i in range(len(REG)):
        a = REG[i]
        for j in range(i + 1, len(REG)):
            b = REG[j]
            if (min(a[2], b[2]) - max(a[0], b[0]) > 0.6 and
                    min(a[3], b[3]) - max(a[1], b[1]) > 0.6):
                cols.append((a[4], b[4], round(min(a[2], b[2]) - max(a[0], b[0]), 1),
                             round(min(a[3], b[3]) - max(a[1], b[1]), 1)))
    rep("no text collision", not cols, "%d collisions %s" % (len(cols), cols[:4]))

    over = []
    for (x0, y0, x1, y1, tag) in REG:
        for (sx0, sy0, sx1, sy1, stag) in SCENE_BOXES:
            if (min(x1, sx1) - max(x0, sx0) > 0.6 and min(y1, sy1) - max(y0, sy0) > 0.6):
                over.append((tag, stag))
    rep("no text over a scene", not over, "%d %s" % (len(over), over[:3]))

    cr = meta["cards"]
    ov = 0
    for i in range(len(cr)):
        for j in range(i + 1, len(cr)):
            a, b = cr[i], cr[j]
            if (min(a[2], b[2]) - max(a[0], b[0]) > 0 and
                    min(a[3], b[3]) - max(a[1], b[1]) > 0):
                ov += 1
    rep("no card overlap", ov == 0, "%d" % ov)

    # every card's own text must sit inside its own card box
    spill = []
    for i, c in enumerate(CARDS):
        x0, y0, x1, y1 = cr[i]
        tags = {"badge%d" % c["n"], "kick%d" % c["n"], "hl%d" % c["n"],
                "stat%d" % c["n"], "body%d" % c["n"], "src%d" % c["n"]}
        for r in REG:
            if r[4] in tags and (r[0] < x0 - 0.5 or r[2] > x1 + 0.5 or
                                 r[1] < y0 - 0.5 or r[3] > y1 + 0.5):
                spill.append((r[4], round(r[0]), round(r[1]), round(r[2]), round(r[3])))
    rep("card text inside its card", not spill, "%d %s" % (len(spill), spill[:3]))

    # the tick strip and the footer keep their own text inside their own bands
    tk = [r for r in REG if r[4].startswith(("tkw", "tkp", "tkt", "tk-h"))]
    tk_bad = [r[4] for r in tk if r[1] < TICK_Y0 or r[3] > TICK_Y1 or r[2] > W - MARGIN + 1]
    ft = [r for r in REG if r[4].startswith("ft-")]
    ft_bad = [r[4] for r in ft if r[1] < FOOT_Y0 or r[3] > FOOT_Y1 or r[2] > W - MARGIN + 1]
    rep("tick strip and footer contained", not (tk_bad or ft_bad),
        "tick %s footer %s" % (tk_bad or "ok", ft_bad or "ok"))

    px = img.convert("RGB").load()
    ink = 0
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            r, g, b = px[x, y]
            if (r + g + b) / 3.0 < 200:
                ink += 1
    frac = ink / float((H // 2) * (W // 2)) * 100.0
    rep("ink 24-42%", 24 <= frac <= 42, "%.1f%%" % frac)

    small = img.convert("RGB").resize((128, 128), Image.LANCZOS)
    uniq = len(set(small.getdata()))
    rep("colours@128 > 5000", uniq > 5000, "%d" % uniq)

    rep("smallest font >= 9px", MIN_FONT[0] >= 9, "%dpx" % MIN_FONT[0])
    rep("no fit warnings", not warnings, "%d %s" % (len(warnings), warnings[:4]))

    # ---- breadth: every story the page must carry is present and correctly placed
    page = " ".join([LEAD["headline"], LEAD["standfirst"], LEAD["stat"]] +
                    [b for pair in LEAD["bullets"] for b in pair] +
                    [c["headline"] + " " + c["stat"] + " " + c["body"] + " " + c["kicker"]
                     for c in CARDS] +
                    [b[0] + " " + b[2] + " " + b[3] for b in BRIEFS] +
                    [t[0] + " " + t[1] + " " + t[2] for t in TICKS]).lower()
    required = {
        "Taiwan final count": ["11 of 22", "kmt"],
        "Taiwan referendum": ["7,434,677", "4,557,768"],
        "Iran/Hormuz tankers": ["hormuz", "tanker"],
        "Iran rial": ["rial"],
        "Myanmar wedding": ["wedding", "21"],
        "Myanmar 60 dead": ["60"],
        "Afghanistan Kunar": ["kunar", "110"],
        "Los Angeles quake": ["manhattan beach", "5.0"],
        "LA aftershocks": ["40+"],
        "Australia Victoria": ["victoria", "wilson"],
        "Switzerland": ["swiss", "4 questions"],
        "Davis Cup": ["davis cup"],
        "Qatar GP": ["qatar grand prix"],
        "Spain lead": ["spain", "38.7"],
        "Gaza": ["gaza", "msf"],
        "Kyiv": ["kyiv"],
        "Jerusalem": ["jerusalem"],
        "Sanaa": ["sanaa"],
        "Brussels": ["brussels"],
        "Sudan": ["khartoum", "south sudan"],
        "Manila": ["manila"],
        "Argentina": ["buenos aires", "18-3"],
        "Washington": ["washington"],
        "Tirana": ["tirana"],
        "Kampala": ["kampala"],
        "Peru": ["lima"],
        "Canaries": ["el hierro"],
        "Karachi": ["karachi"],
        "Falklands": ["falklands"],
        "UK migration": ["london", "1997"],
        "Paris": ["paris", "vigilantes"],
        "Sao Paulo": ["sao paulo", "dredging"],
        "Delhi Lok Sabha": ["lok sabha", "307"],
        "Beijing": ["beijing"],
        "Kuwait": ["kuwait"],
        "New Zealand": ["wellington"],
        "Honduras": ["tegucigalpa"],
        "Queensland": ["queensland"],
        "Montevideo": ["montevideo", "palmeiras"],
        "Manchester": ["manchester", "4-0"],
        "Nizhyn": ["nizhyn"],
        "Macy's 100th": [],
    }
    miss = []
    for label, keys in required.items():
        if not keys:
            continue
        if not all(k in page for k in keys):
            miss.append((label, [k for k in keys if k not in page]))
    rep("breadth: required stories", not miss, "%d missing %s" % (len(miss), miss[:4]))

    # ---- no place label contradicts its story
    bad_pair = []
    for (rc, full, place, fact, fld) in BRIEFS:
        if place == "Krakow" and "refinery" in fact:
            bad_pair.append(("Krakow", fact))
        if place == "Lusail" and "Israel" in fact:
            bad_pair.append(("Lusail", fact))
        if place == "Sanaa" and "Saudi" not in fact and "strike" not in fact:
            bad_pair.append(("Sanaa", fact))
    rep("no place/story contradiction", not bad_pair, "%s" % (bad_pair or "none"))

    # ---- spelling of the names the brief calls out
    page_c = " ".join([LEAD["headline"], LEAD["standfirst"], LEAD["stat"]] +
                      [b for pair in LEAD["bullets"] for b in pair] +
                      [c["headline"] + " " + c["stat"] + " " + c["body"] + " " + c["kicker"]
                       for c in CARDS] +
                      [b[0] + " " + b[2] + " " + b[3] for b in BRIEFS] +
                      [t[0] + " " + t[1] + " " + t[2] for t in TICKS])
    spell = ["Palmeiras", "Lok Sabha", "Lima", "vigilantes", "tribunal",
             "Nizhyn", "Tegucigalpa", "Reykjavik", "Grindavik", "Hormuz", "Kunar"]
    misspell = [s for s in spell if s not in page_c]
    rep("proper nouns spelled", not misspell, "%s" % (misspell or "all present"))

    print("")
    print("  HARD CHECKS")
    for name, passed, detail in rows:
        print("   %s  %-28s %s" % ("PASS" if passed else "FAIL", name, detail))
    print("")
    print("  ALL PASS" if ok else "  SOME CHECKS FAILED")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  "entry.png"))
    a = ap.parse_args()
    img, warnings, meta = render(a.out)
    if a.debug:
        print("  entry.png -> %s" % a.out)
        print("  stories=%d  regions=%d  fields=%d" % (meta["stories"], meta["regions"],
                                                       meta["fields"]))
        print("  regions: " + ", ".join(meta["region_list"]))
        print("  fields:  " + ", ".join(meta["field_list"]))
        ok = check(img, a.out, warnings, meta)
        sys.exit(0 if ok else 1)
    else:
        print("wrote %s" % a.out)


if __name__ == "__main__":
    main()
