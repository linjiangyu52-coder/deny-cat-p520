#!/usr/bin/env python3
"""Deny Everything: a cat caught on the keyboard, swearing it wasn't her.

Draws one 1024x1024 PNG to /output/entry.png using only the standard
library: scanline shape fills on a supersampled canvas, then a box
downsample for smooth edges. No fonts, no image libraries -- the few
letters needed are tiny stroke glyphs defined below.
"""
import math
import os
import struct
import zlib

S = 2                      # supersampling factor
W = H = 1024 * S
canvas = [bytearray(W * 3) for _ in range(H)]


def px(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        row = canvas[y]
        row[x * 3:x * 3 + 3] = bytes(color)


def span(y, x0, x1, color):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    canvas[y][x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, color):
    for y in range(int(y0 * S), int(y1 * S)):
        span(y, x0 * S, x1 * S, color)


def ellipse(cx, cy, rx, ry, color):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(y, cx - dx, cx + dx, color)


def polygon(points, color):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(pts)):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % len(pts)]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, xs[i], xs[i + 1], color)


def line(x0, y0, x1, y1, width, color):
    x0, y0, x1, y1, width = x0 * S, y0 * S, x1 * S, y1 * S, width * S
    steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    r = width / 2
    for i in range(steps + 1):
        cx = x0 + (x1 - x0) * i / steps
        cy = y0 + (y1 - y0) * i / steps
        for y in range(int(cy - r), int(cy + r) + 1):
            t = (y - cy) / r if r else 0
            if abs(t) <= 1:
                dx = r * math.sqrt(1 - t * t)
                span(y, cx - dx, cx + dx, color)


def rrect(x0, y0, x1, y1, r, color):
    rect(x0 + r, y0, x1 - r, y1, color)
    rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, color)


def outlined_ellipse(cx, cy, rx, ry, fill, outline, ow=7):
    ellipse(cx, cy, rx + ow, ry + ow, outline)
    ellipse(cx, cy, rx, ry, fill)


def outlined_polygon(points, fill, outline, ow=7):
    polygon(points, fill)
    for i in range(len(points)):
        x0, y0 = points[i]
        x1, y1 = points[(i + 1) % len(points)]
        line(x0, y0, x1, y1, ow, outline)


# --- tiny stroke font (5x7 grid, polylines) -------------------------------
GLYPHS = {
    'A': [[(0, 7), (2.5, 0), (5, 7)], [(1.2, 4.5), (3.8, 4.5)]],
    'D': [[(0, 0), (0, 7)], [(0, 0), (3, 0), (5, 2), (5, 5), (3, 7), (0, 7)]],
    'E': [[(5, 0), (0, 0), (0, 7), (5, 7)], [(0, 3.5), (4, 3.5)]],
    'F': [[(5, 0), (0, 0), (0, 7)], [(0, 3.5), (4, 3.5)]],
    'G': [[(5, 1.5), (3.5, 0), (1.5, 0), (0, 2), (0, 5), (1.5, 7),
           (3.5, 7), (5, 5.5), (5, 4), (3, 4)]],
    'H': [[(0, 0), (0, 7)], [(5, 0), (5, 7)], [(0, 3.5), (5, 3.5)]],
    'I': [[(2.5, 0), (2.5, 7)], [(0.5, 0), (4.5, 0)], [(0.5, 7), (4.5, 7)]],
    'J': [[(5, 0), (5, 5.5), (3.5, 7), (1, 7), (0, 5.5)]],
    'K': [[(0, 0), (0, 7)], [(5, 0), (0.5, 3.8)], [(1.8, 2.8), (5, 7)]],
    'L': [[(0, 0), (0, 7), (5, 7)]],
    'M': [[(0, 7), (0, 0), (2.5, 3.5), (5, 0), (5, 7)]],
    'N': [[(0, 7), (0, 0), (5, 7), (5, 0)]],
    'O': [[(1.5, 0), (3.5, 0), (5, 2), (5, 5), (3.5, 7), (1.5, 7),
           (0, 5), (0, 2), (1.5, 0)]],
    'P': [[(0, 7), (0, 0), (3.5, 0), (5, 1.5), (5, 3), (3.5, 4.2), (0, 4.2)]],
    'Q': [[(1.5, 0), (3.5, 0), (5, 2), (5, 5), (3.5, 7), (1.5, 7),
           (0, 5), (0, 2), (1.5, 0)], [(3.2, 5), (5.2, 7.2)]],
    'R': [[(0, 7), (0, 0), (3.5, 0), (5, 1.5), (5, 3), (3.5, 4.2), (0, 4.2)],
          [(2.8, 4.2), (5, 7)]],
    'S': [[(5, 1.2), (3.5, 0), (1.5, 0), (0, 1.5), (0, 3), (1.5, 4),
           (3.5, 4.2), (5, 5.2), (5, 6.2), (3.5, 7), (1.5, 7), (0, 5.8)]],
    'T': [[(0, 0), (5, 0)], [(2.5, 0), (2.5, 7)]],
    'U': [[(0, 0), (0, 5), (1.5, 7), (3.5, 7), (5, 5), (5, 0)]],
    'V': [[(0, 0), (2.5, 7), (5, 0)]],
    'W': [[(0, 0), (1.2, 7), (2.5, 2.5), (3.8, 7), (5, 0)]],
    'Y': [[(0, 0), (2.5, 3.2), (5, 0)], [(2.5, 3.2), (2.5, 7)]],
    'Z': [[(0, 0), (5, 0), (0, 7), (5, 7)]],
    '?': [[(0.5, 1.5), (1.5, 0), (3.5, 0), (5, 1.5), (5, 3), (2.5, 4.5),
           (2.5, 5.5)], [(2.5, 6.8), (2.5, 7.1)]],
    '.': [[(2.5, 6.8), (2.5, 7.1)]],
    ';': [[(2.5, 1.8), (2.5, 2.1)], [(3, 4.8), (2.2, 7)]],
    '!': [[(2.5, 0), (2.5, 5)], [(2.5, 6.8), (2.5, 7.1)]],
    ' ': [],
}


def text(x, y, s, size, color, width=None):
    """Stroke text; size = cap height in px."""
    unit = size / 7.0
    width = width or max(3.0, size * 0.16)
    cx = x
    for ch in s.upper():
        for stroke in GLYPHS.get(ch, []):
            for i in range(len(stroke) - 1):
                (ax, ay), (bx, by) = stroke[i], stroke[i + 1]
                line(cx + ax * unit, y + ay * unit,
                     cx + bx * unit, y + by * unit, width, color)
        cx += 6.4 * unit
    return cx - x


# --- palette ---------------------------------------------------------------
INK = (38, 32, 54)
BG_TOP = (24, 30, 64)
BG_BOT = (10, 58, 66)
SCREEN = (178, 255, 222)
SCREEN_DK = (16, 92, 86)
ORANGE = (245, 146, 52)
ORANGE_DK = (206, 102, 28)
CREAM = (255, 240, 214)
PINK = (255, 140, 165)
RED = (232, 64, 64)
KEY = (250, 246, 235)
KEY_DK = (196, 188, 172)
BOARD = (52, 48, 78)


def background():
    for y in range(1024):
        t = y / 1023
        c = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t)
                  for i in range(3))
        rect(0, y, 1024, y + 1, c)
    # warm spotlight behind the cat
    for r, c in ((520, (36, 66, 84)), (430, (48, 82, 92)), (340, (62, 98, 98))):
        ellipse(512, 520, r, r * 0.92, c)


def monitor():
    rrect(84, 52, 940, 452, 34, INK)
    rrect(112, 80, 912, 424, 22, SCREEN)
    # gibberish the cat just typed, big enough to read at thumbnail size
    text(150, 104, "ASDFGHJKL;;;", 58, SCREEN_DK)
    # the highlighted line: her alibi, typed perfectly, above the ears
    rrect(138, 188, 886, 272, 14, (255, 214, 92))
    text(226, 202, "I WAS ASLEEP", 54, (150, 60, 20))
    text(150, 296, "QWERTYUIOP", 58, SCREEN_DK)
    # little paw prints marching across the screen corner
    for cx, cy in ((812, 132), (862, 330)):
        ellipse(cx, cy, 17, 14, SCREEN_DK)
        for dx, dy in ((-20, -16), (-7, -24), (7, -24), (20, -16)):
            ellipse(cx + dx, cy + dy, 7, 9, SCREEN_DK)


def keyboard():
    polygon([(40, 956), (120, 792), (904, 792), (984, 956)], BOARD)
    rows = [(806, 56), (874, 62)]
    for ri, (y, kh) in enumerate(rows):
        n = 11
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            # interpolate the trapezoid width at this row
            def edge(t, y=y):
                top = 120 + (904 - 120) * t
                bot = 40 + (984 - 40) * t
                return top + (bot - top) * (y - 792) / 164
            x0, x1 = edge(t0) + 7, edge(t1) - 7
            color = KEY
            if ri == 1 and i == 6:
                color = RED          # the key under her paw
            rrect(x0, y, x1, y + kh, 10, KEY_DK)
            rrect(x0, y - 6, x1, y + kh - 6, 10, color)
    text(596, 884, "!", 40, (255, 255, 255))


def cat():
    # body behind the keyboard
    outlined_ellipse(512, 830, 300, 210, ORANGE, INK)
    ellipse(512, 880, 190, 150, CREAM)
    # ears
    outlined_polygon([(300, 470), (268, 268), (452, 368)], ORANGE, INK)
    outlined_polygon([(724, 470), (756, 268), (572, 368)], ORANGE, INK)
    polygon([(322, 432), (306, 322), (408, 384)], PINK)
    polygon([(702, 432), (718, 322), (616, 384)], PINK)
    # head
    outlined_ellipse(512, 575, 262, 228, ORANGE, INK, ow=8)
    # forehead stripes
    for dx in (-90, -30, 30, 90):
        line(512 + dx, 372, 512 + dx * 0.8, 428, 17, ORANGE_DK)
    for dx in (-238, 238):
        line(512 + dx, 560, 512 + dx * 0.82, 585, 15, ORANGE_DK)
        line(512 + dx, 625, 512 + dx * 0.84, 645, 15, ORANGE_DK)
    # muzzle
    ellipse(512, 700, 150, 96, CREAM)
    # huge innocent eyes, glancing up and away
    for cx in (408, 616):
        outlined_ellipse(cx, 565, 66, 84, (255, 255, 255), INK, ow=6)
        ellipse(cx - 20, 532, 30, 42, INK)
        ellipse(cx - 30, 514, 11, 15, (255, 255, 255))
        ellipse(cx - 8, 556, 6, 8, (255, 255, 255))
    # raised brows: who, me?
    line(352, 452, 452, 430, 13, INK)
    line(672, 452, 572, 430, 13, INK)
    # nose + tiny guilty 'o' mouth
    polygon([(488, 664), (536, 664), (512, 692)], PINK)
    outlined_ellipse(512, 730, 20, 26, (146, 52, 60), INK, ow=5)
    # whiskers
    for dy, tilt in ((-6, -26), (22, 2), (50, 30)):
        line(360, 690 + dy, 196, 690 + dy + tilt, 7, CREAM)
        line(664, 690 + dy, 828, 690 + dy + tilt, 7, CREAM)
    # blush + one sweat drop: the denial is not going well
    ellipse(330, 668, 44, 24, (255, 168, 150))
    ellipse(694, 668, 44, 24, (255, 168, 150))
    polygon([(222, 428), (194, 500), (250, 500)], (120, 210, 255))
    ellipse(222, 504, 28, 24, (120, 210, 255))
    ellipse(212, 496, 8, 12, (220, 245, 255))


def paws():
    # tail curling round the right side, tip also on a key (second culprit)
    pts = [(760, 760), (900, 800), (950, 880), (905, 945)]
    for i in range(len(pts) - 1):
        line(*pts[i], *pts[i + 1], 54, INK)
    for i in range(len(pts) - 1):
        line(*pts[i], *pts[i + 1], 40, ORANGE)
    ellipse(905, 945, 30, 26, CREAM)
    # right paw raised in a solemn oath
    line(720, 760, 828, 600, 96, INK)
    line(720, 760, 828, 600, 78, ORANGE)
    outlined_ellipse(842, 548, 72, 86, ORANGE, INK, ow=7)
    ellipse(842, 578, 34, 30, PINK)
    for dx, dy in ((-44, -38), (-15, -58), (15, -58), (44, -38)):
        ellipse(842 + dx, 548 + dy, 15, 19, PINK)
    # left paw planted squarely on the keys, keys popping around it
    for cx, cy, ang in ((238, 838, -0.5), (560, 826, 0.4)):
        pts = []
        for dx, dy in ((-42, -26), (42, -26), (42, 26), (-42, 26)):
            pts.append((cx + dx * math.cos(ang) - dy * math.sin(ang),
                        cy + dx * math.sin(ang) + dy * math.cos(ang)))
        outlined_polygon(pts, KEY, INK, ow=5)
    line(330, 760, 392, 872, 110, INK)
    line(330, 760, 392, 872, 92, ORANGE)
    outlined_ellipse(398, 900, 96, 66, ORANGE, INK, ow=7)
    for dx in (-58, -20, 20, 58):
        line(398 + dx, 938, 398 + dx, 958, 9, INK)


def speech():
    rect(0, 952, 1024, 1024, INK)
    text(282, 961, "ME? NEVER.", 50, (255, 255, 255))

def downsample():
    out = []
    for y in range(1024):
        row = bytearray(1024 * 3)
        r0, r1 = canvas[2 * y], canvas[2 * y + 1]
        for x in range(1024):
            for c in range(3):
                i = (2 * x) * 3 + c
                row[x * 3 + c] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) // 4
        out.append(bytes(row))
    return out


def write_png(path, rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    background()
    monitor()
    cat()
    keyboard()
    paws()
    speech()
    os.makedirs("/output", exist_ok=True)
    size = write_png("/output/entry.png", downsample())
    print(f"wrote /output/entry.png ({size} bytes)")


if __name__ == "__main__":
    main()
