#!/usr/bin/env python3
"""Programmatic newspaper poster, 1024x1024 PNG, stdlib only.

Own rasteriser (rects, circles, polygons, thick lines) and own stroke
glyph font defined below. PNG encoded manually with zlib + struct.
Deterministic: no timestamps, no randomness.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersampling factor, box-downsampled at end
SW, SH = W * SS, H * SS

PAPER = (247, 241, 227)
PANEL = (255, 252, 244)
INK = (26, 25, 23)
ACCENT = (227, 62, 31)      # vermilion
SLATE = (91, 107, 122)
SLATE_LT = (216, 222, 226)
CREAM = (247, 241, 227)

buf = bytearray(SW * SH * 3)


def _set_span(y, x0, x1, col):
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def rect(x, y, w, h, col):
    x0, y0 = round(x * SS), round(y * SS)
    x1, y1 = round((x + w) * SS) - 1, round((y + h) * SS) - 1
    for yy in range(y0, y1 + 1):
        _set_span(yy, x0, x1, col)


def circle(cx, cy, r, col):
    cx, cy, r = cx * SS, cy * SS, r * SS
    y0, y1 = int(cy - r), int(cy + r)
    for yy in range(y0, y1 + 1):
        dy = yy + 0.5 - cy
        if abs(dy) >= r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        _set_span(yy, round(cx - dx), round(cx + dx), col)


def polygon(points, col):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        yc = yy + 0.5
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yc < y2) or (y2 <= yc < y1):
                xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _set_span(yy, round(xs[i]), round(xs[i + 1]), col)


def line(x1, y1, x2, y2, width, col):
    """Thick line with round caps: stamp circles along the segment."""
    r = width / 2.0
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist / max(1.0, r * 0.6)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, col)


def polyline(points, width, col):
    for i in range(len(points) - 1):
        line(points[i][0], points[i][1], points[i + 1][0],
             points[i + 1][1], width, col)


def arc(cx, cy, r, a0, a1, width, col, steps=40):
    pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
            cy + r * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    polyline(pts, width, col)


# ---------------------------------------------------------------- glyphs
# Stroke font on a 4 x 6 grid (x: 0..4, y: 0 top .. 6 baseline).
# Lowercase x-height is y 2..6. Each glyph is a list of polylines;
# a single point means a dot.
GLYPHS = {
    'A': [[(0, 6), (2, 0), (4, 6)], [(1, 4), (3, 4)]],
    'B': [[(0, 0), (0, 6)], [(0, 0), (2.5, 0), (3.5, 1), (3.5, 2), (2.5, 3), (0, 3)],
          [(0, 3), (2.8, 3), (4, 4.2), (4, 5.2), (2.8, 6), (0, 6)]],
    'C': [[(3.8, 1), (2.8, 0), (1.2, 0), (0.2, 1.5), (0.2, 4.5), (1.2, 6), (2.8, 6), (3.8, 5)]],
    'D': [[(0, 0), (0, 6)], [(0, 0), (2.2, 0), (3.8, 1.8), (3.8, 4.2), (2.2, 6), (0, 6)]],
    'E': [[(3.8, 0), (0, 0), (0, 6), (3.8, 6)], [(0, 3), (3, 3)]],
    'F': [[(3.8, 0), (0, 0), (0, 6)], [(0, 3), (3, 3)]],
    'G': [[(3.8, 1), (2.8, 0), (1.2, 0), (0.2, 1.5), (0.2, 4.5), (1.2, 6), (3, 6),
           (3.8, 5), (3.8, 3.5), (2.5, 3.5)]],
    'H': [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    'I': [[(2, 0), (2, 6)], [(0.8, 0), (3.2, 0)], [(0.8, 6), (3.2, 6)]],
    'J': [[(3.5, 0), (3.5, 4.8), (2.5, 6), (1, 6), (0.2, 5)]],
    'K': [[(0, 0), (0, 6)], [(3.8, 0), (0.5, 3)], [(1.2, 2.4), (4, 6)]],
    'L': [[(0, 0), (0, 6), (3.8, 6)]],
    'M': [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    'N': [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    'O': [[(1.2, 0), (2.8, 0), (4, 1.5), (4, 4.5), (2.8, 6), (1.2, 6), (0, 4.5), (0, 1.5), (1.2, 0)]],
    'P': [[(0, 6), (0, 0), (2.8, 0), (4, 1.2), (4, 2.8), (2.8, 3.8), (0, 3.8)]],
    'Q': [[(1.2, 0), (2.8, 0), (4, 1.5), (4, 4.5), (2.8, 6), (1.2, 6), (0, 4.5), (0, 1.5), (1.2, 0)],
          [(2.6, 4.2), (4.2, 6.2)]],
    'R': [[(0, 6), (0, 0), (2.8, 0), (4, 1.2), (4, 2.8), (2.8, 3.8), (0, 3.8)],
          [(2.2, 3.8), (4, 6)]],
    'S': [[(3.8, 1), (2.8, 0), (1.2, 0), (0.2, 1), (0.2, 2.2), (1.2, 3), (2.8, 3.2),
           (3.8, 4), (3.8, 5.2), (2.8, 6), (1.2, 6), (0.2, 5)]],
    'T': [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    'U': [[(0, 0), (0, 4.8), (1.2, 6), (2.8, 6), (4, 4.8), (4, 0)]],
    'V': [[(0, 0), (2, 6), (4, 0)]],
    'W': [[(0, 0), (1, 6), (2, 2.5), (3, 6), (4, 0)]],
    'X': [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    'Y': [[(0, 0), (2, 2.8), (4, 0)], [(2, 2.8), (2, 6)]],
    'Z': [[(0, 0), (4, 0), (0, 6), (4, 6)]],
    'a': [[(3.2, 3), (2, 2), (0.5, 3), (0.5, 5), (2, 6), (3.2, 5)], [(3.2, 2), (3.2, 6)]],
    'b': [[(0.5, 0), (0.5, 6)], [(0.5, 3), (2, 2), (3.5, 3), (3.5, 5), (2, 6), (0.5, 5)]],
    'c': [[(3.5, 2.8), (2.5, 2), (1, 2), (0.2, 3), (0.2, 5), (1, 6), (2.5, 6), (3.5, 5.2)]],
    'd': [[(3.5, 3), (2, 2), (0.5, 3), (0.5, 5), (2, 6), (3.5, 5)], [(3.5, 0), (3.5, 6)]],
    'e': [[(0.2, 4), (3.5, 4), (3.5, 3), (2.5, 2), (1, 2), (0.2, 3), (0.2, 5),
           (1, 6), (2.5, 6), (3.5, 5.2)]],
    'f': [[(3, 0.8), (2, 0), (1.2, 1), (1.2, 6)], [(0.2, 2.5), (2.8, 2.5)]],
    'g': [[(3.5, 3), (2, 2), (0.5, 3), (0.5, 5), (2, 6), (3.5, 5)],
          [(3.5, 2), (3.5, 6.6), (2.5, 7.5), (1, 7.5), (0.2, 6.8)]],
    'h': [[(0.5, 0), (0.5, 6)], [(0.5, 3.2), (1.5, 2), (3, 2), (3.5, 3), (3.5, 6)]],
    'i': [[(2, 2), (2, 6)], [(2, 0.6)]],
    'j': [[(3, 2), (3, 6.4), (2, 7.4), (0.8, 7.4)], [(3, 0.6)]],
    'k': [[(0.5, 0), (0.5, 6)], [(3.5, 2), (0.8, 4.2)], [(1.5, 3.6), (3.5, 6)]],
    'l': [[(2, 0), (2, 6)]],
    'm': [[(0.2, 6), (0.2, 2)], [(0.2, 3), (1, 2), (1.8, 2), (2, 3), (2, 6)],
          [(2, 3), (2.8, 2), (3.6, 2), (3.8, 3), (3.8, 6)]],
    'n': [[(0.5, 6), (0.5, 2)], [(0.5, 3), (1.5, 2), (3, 2), (3.5, 3), (3.5, 6)]],
    'o': [[(1.2, 2), (2.8, 2), (3.8, 3), (3.8, 5), (2.8, 6), (1.2, 6), (0.2, 5), (0.2, 3), (1.2, 2)]],
    'p': [[(0.5, 2), (0.5, 7.5)], [(0.5, 3), (2, 2), (3.5, 3), (3.5, 5), (2, 6), (0.5, 5)]],
    'q': [[(3.5, 3), (2, 2), (0.5, 3), (0.5, 5), (2, 6), (3.5, 5)], [(3.5, 2), (3.5, 7.5)]],
    'r': [[(0.5, 6), (0.5, 2)], [(0.5, 3), (1.5, 2), (3, 2)]],
    's': [[(3.6, 2.7), (2.6, 2), (1.2, 2), (0.3, 2.7), (0.3, 3.6), (1.2, 4.1),
           (2.7, 4.2), (3.6, 4.7), (3.6, 5.5), (2.6, 6), (1.2, 6), (0.3, 5.4)]],
    't': [[(2, 0.5), (2, 5), (3, 6)], [(0.5, 2.5), (3.5, 2.5)]],
    'u': [[(0.5, 2), (0.5, 5), (1.5, 6), (3, 6), (3.5, 5), (3.5, 2)], [(3.5, 4), (3.5, 6)]],
    'v': [[(0, 2), (2, 6), (4, 2)]],
    'w': [[(0, 2), (1, 6), (2, 3.2), (3, 6), (4, 2)]],
    'x': [[(0.3, 2), (3.7, 6)], [(3.7, 2), (0.3, 6)]],
    'y': [[(0, 2), (2, 4.5), (4, 2)], [(2, 4.5), (1.4, 7.5)]],
    'z': [[(0.3, 2), (3.7, 2), (0.3, 6), (3.7, 6)]],
    '0': [[(1.2, 0), (2.8, 0), (4, 1.5), (4, 4.5), (2.8, 6), (1.2, 6), (0, 4.5), (0, 1.5), (1.2, 0)]],
    '1': [[(1, 1.2), (2.2, 0), (2.2, 6)], [(0.8, 6), (3.4, 6)]],
    '2': [[(0.3, 1.2), (1.2, 0), (2.8, 0), (3.8, 1.2), (3.8, 2.5), (0.3, 6), (3.8, 6)]],
    '3': [[(0.3, 0.8), (1.5, 0), (2.8, 0), (3.8, 1.2), (2.8, 2.8), (1.5, 3)],
          [(1.5, 3), (2.8, 3), (3.8, 4.2), (3.8, 5.2), (2.8, 6), (1.2, 6), (0.3, 5.2)]],
    '4': [[(2.8, 6), (2.8, 0), (0, 4.2), (4, 4.2)]],
    '5': [[(3.8, 0), (0.5, 0), (0.5, 2.6), (2.5, 2.4), (3.8, 3.5), (3.8, 5),
           (2.8, 6), (1, 6), (0.2, 5)]],
    '6': [[(3.5, 1), (2.5, 0), (1.2, 0.5), (0.3, 2.5), (0.3, 5), (1.2, 6), (2.8, 6),
           (3.8, 5), (3.8, 3.8), (2.8, 2.9), (1, 3), (0.3, 4)]],
    '7': [[(0, 0), (4, 0), (1.8, 6)]],
    '8': [[(1.2, 0), (2.8, 0), (3.6, 1), (3.6, 2.2), (2.8, 3), (1.2, 3), (0.4, 2.2),
           (0.4, 1), (1.2, 0)],
          [(1.2, 3), (2.8, 3), (4, 4.2), (4, 5.2), (2.8, 6), (1.2, 6), (0, 5.2),
           (0, 4.2), (1.2, 3)]],
    '9': [[(0.5, 5), (1.5, 6), (2.8, 5.5), (3.7, 3.5), (3.7, 1), (2.8, 0), (1.2, 0),
           (0.2, 1), (0.2, 2.2), (1.2, 3.1), (3, 3), (3.7, 2)]],
    ' ': [],
    '-': [[(0.6, 3.4), (3.4, 3.4)]],
    ',': [[(2.2, 5.6), (1.8, 6.8)]],
    ':': [[(2, 2.2)], [(2, 5)]],
    '|': [[(2, 0.4), (2, 5.6)]],
    '/': [[(3.4, 0), (0.6, 6)]],
    '.': [[(2, 5.8)]],
    '%': [[(0.1, 1), (0.8, 0.2), (1.6, 1), (0.8, 1.9), (0.1, 1)],
          [(3.7, 0), (0.3, 6)],
          [(2.4, 5), (3.2, 4.1), (4, 5), (3.2, 5.9), (2.4, 5)]],
}
ADV = 5.1  # advance in grid units (generous side bearings)


def text_width(s, size, tracking=0.0, condense=0.70):
    if not s:
        return 0.0
    unit = size / 6.0 * condense
    return len(s) * ADV * unit + (len(s) - 1) * tracking - 0.7 * unit


def fit_size(s, size, max_w, tracking=0.0, condense=0.70):
    while size > 8 and text_width(s, size, tracking, condense) > max_w:
        size -= 0.5
    return size


def text(s, x, y, size, col, weight=0.12, tracking=0.0, condense=0.70,
         align='left'):
    """y is the top of the cap height."""
    w = text_width(s, size, tracking, condense)
    if align == 'center':
        x = x - w / 2.0
    elif align == 'right':
        x = x - w
    unit_x = size / 6.0 * condense
    unit_y = size / 6.0
    stroke = max(1.6, size * weight)
    cx = x
    for ch in s:
        for stroke_pts in GLYPHS.get(ch, []):
            pts = [(cx + px * unit_x, y + py * unit_y) for px, py in stroke_pts]
            if len(pts) == 1:
                circle(pts[0][0], pts[0][1], stroke * 0.62, col)
            else:
                polyline(pts, stroke, col)
        cx += ADV * unit_x + tracking
    return w


# ---------------------------------------------------------------- icons
def icon_parliament(cx, cy):
    # dome
    pts = [(cx + 42 * math.cos(math.pi + math.pi * i / 24),
            cy - 4 + 34 * math.sin(math.pi + math.pi * i / 24))
           for i in range(25)]
    polygon(pts + [(cx + 42, cy - 4), (cx - 42, cy - 4)], SLATE)
    line(cx, cy - 44, cx, cy - 36, 5, ACCENT)
    circle(cx, cy - 46, 5, ACCENT)
    rect(cx - 52, cy - 2, 104, 7, INK)           # entablature
    for i in range(5):                           # columns
        rect(cx - 45 + i * 21, cy + 9, 8, 28, SLATE)
    rect(cx - 56, cy + 39, 112, 7, INK)          # base


def icon_chip(cx, cy):
    for i in range(4):                           # pins
        off = -28 + i * 19
        line(cx + off, cy - 46, cx + off, cy - 33, 6, SLATE)
        line(cx + off, cy + 33, cx + off, cy + 46, 6, SLATE)
        line(cx - 46, cy + off, cx - 33, cy + off, 6, SLATE)
        line(cx + 33, cy + off, cx + 46, cy + off, 6, SLATE)
    rect(cx - 35, cy - 35, 70, 70, SLATE)
    rect(cx - 20, cy - 20, 40, 40, ACCENT)
    rect(cx - 8, cy - 8, 16, 16, PANEL)


def icon_mountains(cx, cy):
    polygon([(cx - 58, cy + 26), (cx - 24, cy - 36), (cx + 5, cy + 26)], SLATE)
    polygon([(cx - 6, cy + 26), (cx + 27, cy - 24), (cx + 58, cy + 26)], INK)
    polygon([(cx - 34, cy - 18), (cx - 24, cy - 36), (cx - 14, cy - 18),
             (cx - 21, cy - 13), (cx - 26, cy - 20), (cx - 30, cy - 13)], PANEL)
    for row, yy in enumerate((cy + 38, cy + 50)):
        pts = [(cx - 58 + i * 5,
                yy + 4 * math.sin(i * 0.9 + row * 1.7)) for i in range(24)]
        polyline(pts, 5, ACCENT if row == 0 else SLATE)


def hero_illustration():
    # panel
    rect(596, 162, 380, 368, SLATE_LT)
    # sun rays
    scx, scy = 762, 292
    for i in range(12):
        a = i * math.pi / 6 + 0.26
        line(scx + 104 * math.cos(a), scy + 104 * math.sin(a),
             scx + 132 * math.cos(a), scy + 132 * math.sin(a), 11, ACCENT)
    circle(scx, scy, 94, ACCENT)
    # ocean waves
    for row, yy in enumerate((438, 468, 498)):
        pts = [(612 + i * 7, yy + 7 * math.sin(i * 0.75 + row * 1.9))
               for i in range(50)]
        polyline(pts, 8, SLATE if row != 1 else INK)
    # thermometer, right side
    tx = 928
    rect(tx - 11, 196, 22, 218, PANEL)
    line(tx - 11, 196, tx - 11, 414, 5, INK)
    line(tx + 11, 196, tx + 11, 414, 5, INK)
    arc(tx, 196, 11, math.pi, 2 * math.pi, 5, INK)
    rect(tx - 5, 262, 10, 152, ACCENT)
    circle(tx, 428, 24, PANEL)
    circle(tx, 428, 24, INK)
    circle(tx, 428, 17, ACCENT)
    for i in range(4):                           # tick marks
        line(tx - 24, 226 + i * 44, tx - 14, 226 + i * 44, 4, INK)


def draw():
    rect(0, 0, W, H, PAPER)
    # frame
    rect(26, 26, W - 52, 3, INK)
    rect(26, H - 29, W - 52, 3, INK)
    rect(26, 26, 3, H - 52, INK)
    rect(W - 29, 26, 3, H - 52, INK)

    # ---- masthead
    text("THE WORLD TODAY", 512, 38, 23, ACCENT, weight=0.14,
         tracking=10, align='center')
    date = "FRIDAY 4 DECEMBER 2026"
    ds = fit_size(date, 72, 916, condense=0.64)
    text(date, 512, 68, ds, INK, weight=0.12, condense=0.64, align='center')
    rect(48, 146, 928, 8, INK)
    rect(48, 159, 928, 3, ACCENT)

    # ---- hero
    rect(48, 162, 532, 368, PANEL)
    text("CLIMATE - WMO WARNS", 72, 178, 26, ACCENT, weight=0.15, tracking=2)
    for i, word in enumerate(("STRONGEST", "EL NINO", "ON RECORD")):
        text(word, 70, 214 + i * 82, 68, INK, weight=0.125, tracking=7)
    text("Peaks Dec-Jan: heat, flood", 72, 458, 28, SLATE, weight=0.11)
    text("and drought risk into 2027", 72, 489, 28, SLATE, weight=0.11)
    hero_illustration()

    # ---- secondary panels
    panels = [
        ("INDIA", ("33% SEATS", "FOR WOMEN"),
         ("Parliament backs", "quota plan 177-65"), icon_parliament),
        ("USA", ("NVIDIA CHIEF", "GRILLED"),
         ("Senators probe AI chips", "reaching China"), icon_chip),
        ("NEPAL", ("FLOOD TOLL", "5,366"),
         ("3,915 missing", "declared dead"), icon_mountains),
    ]
    for idx, (kicker, head, fact, icon) in enumerate(panels):
        x = 48 + idx * 316
        rect(x, 546, 296, 304, PANEL)
        rect(x, 546, 296, 6, ACCENT)
        icon(x + 148, 602)
        text(kicker, x + 24, 652, 25, ACCENT, weight=0.15, tracking=3)
        for i, ln in enumerate(head):
            hs = fit_size(ln, 36, 252, condense=0.66)
            text(ln, x + 24, 684 + i * 47, hs, INK, weight=0.13,
                 condense=0.66)
        for i, ln in enumerate(fact):
            fs = fit_size(ln, 24, 252, condense=0.58)
            text(ln, x + 24, 776 + i * 29, fs, SLATE, weight=0.11,
                 condense=0.58)

    # ---- also-today strip
    rect(48, 866, 928, 62, INK)
    strip = "ALSO TODAY: ITALY GENERAL STRIKE | ISRAEL COALITION BID REVIVES"
    ss = fit_size(strip, 28, 884, condense=0.62)
    text(strip, 512, 866 + (62 - ss) / 2, ss, CREAM, weight=0.13,
         condense=0.62, align='center')

    # ---- footer
    foot = "Sources: Reuters, AP, AFP, Hindu BusinessLine | As of 00:30 UTC, 4 Dec 2026"
    fs = fit_size(foot, 20, 928, condense=0.66)
    text(foot, 512, 946, fs, SLATE, weight=0.12, condense=0.66, align='center')


def downsample():
    out = bytearray(W * H * 3)
    n = SS * SS
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            o = (y * W + x) * 3
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample())


if __name__ == "__main__":
    main()
