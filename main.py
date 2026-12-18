#!/usr/bin/env python3
"""Retro-future mission patch for a night-shift AI operator.

Bold silhouette, high contrast, badge composition, no text: it should read
at thumbnail size. Standard library only; painted at 2x, downsampled to
1024x1024, PNG-encoded by hand.
"""
import math
import os
import struct
import zlib

EDGE = 1024
SS = 2


def paint(hexcode):
    return tuple(int(hexcode[i:i + 2], 16) for i in (1, 3, 5))


VOID = paint("#0b1026")
CARD = paint("#141b3d")
CREAM = paint("#f7ead2")
ORANGE = paint("#ff7a33")
ORANGE_D = paint("#d94f1e")
MAGENTA = paint("#e63d7e")
PURPLE = paint("#5b2a86")
INDIGO = paint("#232a6e")
CYAN = paint("#37e6e0")
CYAN_D = paint("#0e5a66")
SILHOUETTE = paint("#10131f")
GOLD = paint("#ffc94d")
WHITE = paint("#ffffff")


class Patch:
    """Rasteriser with an optional circular clip for the badge interior."""

    def __init__(self):
        self.side = EDGE * SS
        self.buf = bytearray(self.side * self.side * 3)
        self.clip = None  # (cx, cy, r) in output coordinates
        self._tables = {}

    def _span(self, y, x0, x1, colour, alpha=255):
        if y < 0 or y >= self.side:
            return
        if self.clip is not None:
            cx, cy, r = self.clip
            dy = (y / SS) - cy
            if abs(dy) > r:
                return
            half = math.sqrt(r * r - dy * dy)
            x0 = max(x0, int((cx - half) * SS))
            x1 = min(x1, int((cx + half) * SS))
        x0, x1 = max(0, x0), min(self.side - 1, x1)
        if x1 < x0:
            return
        i = (y * self.side + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.buf[i:i + n * 3] = bytes(colour) * n
            return
        key = (colour, alpha)
        tables = self._tables.get(key)
        if tables is None:
            a = alpha / 255.0
            tables = [bytes(int(v * (1 - a) + colour[ch] * a) for v in range(256))
                      for ch in range(3)]
            self._tables[key] = tables
        seg = bytes(self.buf[i:i + n * 3])
        out = bytearray(n * 3)
        for ch in range(3):
            out[ch::3] = seg[ch::3].translate(tables[ch])
        self.buf[i:i + n * 3] = out

    def gradient(self, top, bottom, y0=0, y1=EDGE):
        for yy in range(int(y0 * SS), int(y1 * SS)):
            t = (yy / SS - y0) / max(1, (y1 - y0))
            colour = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self._span(yy, 0, self.side - 1, colour)

    def rect(self, x, y, w, h, colour, alpha=255, radius=0):
        for yy in range(int(y * SS), int((y + h) * SS)):
            inset = 0.0
            if radius:
                cy = yy / SS
                edge = (y + radius) - cy if cy < y + radius else cy - (y + h - radius)
                if edge > 0:
                    inset = radius - math.sqrt(max(0.0, radius ** 2 - edge ** 2))
            self._span(yy, int((x + inset) * SS), int((x + w - inset) * SS) - 1,
                       colour, alpha)

    def ellipse(self, cx, cy, rx, ry, colour, alpha=255):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) <= 1:
                dx = rx * math.sqrt(1 - t * t)
                self._span(yy, int((cx - dx) * SS), int((cx + dx) * SS), colour, alpha)

    def disc(self, cx, cy, r, colour, alpha=255):
        self.ellipse(cx, cy, r, r, colour, alpha)

    def ring(self, cx, cy, r, width, colour, alpha=255):
        steps = max(24, int(math.tau * r))
        pts = [(cx + r * math.cos(i / steps * math.tau),
                cy + r * math.sin(i / steps * math.tau)) for i in range(steps + 1)]
        self.path(pts, width, colour, alpha)

    def polygon(self, points, colour, alpha=255):
        ys = [p[1] for p in points]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            cy, hits = yy / SS, []
            for i in range(len(points)):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % len(points)]
                if (y1 <= cy < y2) or (y2 <= cy < y1):
                    hits.append(x1 + (cy - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self._span(yy, int(hits[i] * SS), int(hits[i + 1] * SS), colour, alpha)

    def stroke(self, x1, y1, x2, y2, width, colour, alpha=255):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
        for i in range(steps + 1):
            t = i / steps
            self.disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, colour, alpha)

    def path(self, points, width, colour, alpha=255):
        for i in range(len(points) - 1):
            self.stroke(points[i][0], points[i][1], points[i + 1][0],
                        points[i + 1][1], width, colour, alpha)

    def arc(self, cx, cy, r, a0, a1, width, colour, alpha=255):
        steps = max(12, int(abs(a1 - a0) * r))
        self.path([(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
                    cy + r * math.sin(a0 + (a1 - a0) * i / steps))
                   for i in range(steps + 1)], width, colour, alpha)

    def sparkle(self, cx, cy, r, colour, alpha=255):
        pts = []
        for i in range(8):
            a = i / 8 * math.tau - math.pi / 2
            rr = r if i % 2 == 0 else r * 0.3
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        self.polygon(pts, colour, alpha)

    def save(self, path):
        raw = bytearray()
        for y in range(EDGE):
            raw.append(0)
            for x in range(EDGE):
                acc = [0, 0, 0]
                for dy in range(SS):
                    base = ((y * SS + dy) * self.side + x * SS) * 3
                    for dx in range(SS):
                        j = base + dx * 3
                        for ch in range(3):
                            acc[ch] += self.buf[j + ch]
                raw += bytes(v // (SS * SS) for v in acc)

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        blob = (b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", EDGE, EDGE, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(blob)


CX, CY = 512, 500
INNER_R = 348


def card(p):
    p.gradient(VOID, CARD)
    # sparse stars outside the badge
    for sx, sy, sr in [(86, 120, 13), (150, 250, 9), (930, 140, 12), (884, 268, 8),
                       (96, 820, 10), (928, 846, 13), (180, 928, 8), (846, 936, 9)]:
        p.sparkle(sx, sy, sr, CREAM, 190)
    for sx, sy in [(240, 90), (790, 84), (70, 520), (954, 540), (300, 952), (716, 958)]:
        p.disc(sx, sy, 5, CYAN, 200)
    # card frame with corner rivets
    p.rect(34, 34, 956, 956, CREAM, 0, radius=48)
    for (x0, y0, x1, y1) in [(82, 34, 942, 34), (82, 990, 942, 990),
                             (34, 82, 34, 942), (990, 82, 990, 942)]:
        p.stroke(x0, y0, x1, y1, 6, CREAM, 150)
    for rx, ry in [(66, 66), (958, 66), (66, 958), (958, 958)]:
        p.disc(rx, ry, 13, ORANGE)
        p.disc(rx, ry, 6, VOID)


def badge_rings(p):
    p.disc(CX, CY + 14, 408, paint("#000000"), 90)  # drop shadow
    p.disc(CX, CY, 408, ORANGE)
    p.disc(CX, CY, 374, CREAM)
    p.disc(CX, CY, INNER_R + 8, ORANGE_D)
    # stitched dots around the orange band
    for i in range(36):
        a = i / 36 * math.tau
        p.disc(CX + 391 * math.cos(a), CY + 391 * math.sin(a), 7, CREAM)
    # four star rivets on the cream ring
    for a in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4):
        p.sparkle(CX + 365 * math.cos(a), CY + 365 * math.sin(a), 17, ORANGE_D)


def sky(p):
    p.clip = (CX, CY, INNER_R)
    p.gradient(INDIGO, MAGENTA, CY - INNER_R, CY + 240)
    p.rect(0, CY + 240, EDGE, EDGE, PURPLE)
    # stars
    for sx, sy, sr in [(268, 300, 13), (330, 212, 9), (706, 226, 11),
                       (770, 330, 9), (238, 452, 8), (792, 470, 8)]:
        p.sparkle(sx, sy, sr, WHITE, 230)
    for sx, sy in [(300, 380), (420, 196), (616, 188), (736, 410), (262, 548), (766, 566)]:
        p.disc(sx, sy, 5, CYAN, 220)
    # ringed planet, upper right
    p.disc(724, 300, 44, CYAN_D)
    p.disc(710, 286, 34, CYAN, 150)
    p.arc(724, 300, 74, math.pi * 0.08, math.pi * 0.92, 11, GOLD)
    p.arc(724, 300, 74, math.pi * 1.08, math.pi * 1.92, 11, GOLD, 120)
    # crescent moon, upper left
    p.disc(292, 322, 40, GOLD)
    p.disc(272, 308, 36, INDIGO)
    # retro sun: striped disc behind the operator
    p.disc(CX, 500, 224, GOLD)
    p.disc(CX, 500, 224, ORANGE, 90)
    for i, (sy, thick) in enumerate([(548, 10), (584, 14), (626, 19), (674, 25)]):
        p.rect(CX - 230, sy, 460, thick, MAGENTA if i % 2 else PURPLE, 235)
    p.ring(CX, 500, 224, 7, ORANGE_D, 200)
    # a little satellite on its night orbit, trailing a dotted path
    for i in range(6):
        a = math.pi * (1.18 + i * 0.075)
        p.disc(CX + 300 * math.cos(a), CY + 300 * math.sin(a), 5, CREAM, 170)
    p.rect(302, 262, 44, 30, CREAM, radius=8)
    p.rect(252, 266, 44, 22, CYAN_D, radius=5)
    p.rect(352, 266, 44, 22, CYAN_D, radius=5)
    p.disc(324, 277, 9, MAGENTA)
    p.stroke(324, 262, 324, 236, 6, CREAM)
    p.disc(324, 230, 7, GOLD)
    # mountain silhouettes
    p.polygon([(150, 742), (286, 618), (392, 706), (470, 742)], paint("#1a1440"))
    p.polygon([(874, 742), (742, 612), (638, 700), (556, 742)], paint("#1a1440"))
    p.polygon([(286, 618), (322, 656), (286, 668), (254, 650)], CREAM, 220)
    p.polygon([(742, 612), (778, 650), (742, 662), (712, 644)], CREAM, 220)
    # synthwave grid floor
    p.rect(0, 742, EDGE, EDGE - 742, paint("#150f38"))
    for i in range(7):
        gy = 758 + i * i * 4 + i * 12
        if gy < 880:
            p.stroke(140, gy, 884, gy, 5, CYAN, 200)
    for i in range(-6, 7):
        p.stroke(CX + i * 44, 742, CX + i * 150, 884, 5, MAGENTA, 210)
    p.stroke(140, 742, 884, 742, 8, CYAN)


def operator(p):
    # shoulders / torso silhouette, clipped by the badge
    p.polygon([(318, 884), (372, 652), (442, 612), (582, 612), (652, 652),
               (706, 884)], SILHOUETTE)
    # collar trim
    p.polygon([(442, 612), (582, 612), (548, 676), (476, 676)], ORANGE)
    p.polygon([(468, 612), (556, 612), (536, 656), (488, 656)], SILHOUETTE)
    # chest core + status bars
    p.ring(CX, 756, 44, 10, ORANGE)
    p.disc(CX, 756, 30, CYAN)
    p.disc(CX, 756, 14, WHITE)
    for i, bw in enumerate([64, 44, 54]):
        p.rect(CX - bw // 2, 820 + i * 22, bw, 10, CYAN, 220, radius=5)
    # shoulder stripes
    p.stroke(392, 686, 452, 664, 14, MAGENTA)
    p.stroke(632, 686, 572, 664, 14, MAGENTA)
    # neck + head
    p.rect(476, 556, 72, 72, SILHOUETTE)
    p.rect(382, 288, 260, 264, SILHOUETTE, radius=78)
    # antenna with beacon
    p.stroke(448, 300, 408, 202, 13, SILHOUETTE)
    p.disc(404, 192, 21, MAGENTA)
    p.disc(404, 192, 10, WHITE)
    p.arc(404, 192, 38, math.pi * 1.1, math.pi * 1.9, 7, MAGENTA, 180)
    # headset band over the crown
    p.arc(CX, 428, 162, math.pi * 1.02, math.pi * 1.98, 27, ORANGE)
    # ear cups
    p.rect(332, 398, 58, 116, ORANGE, radius=26)
    p.rect(634, 398, 58, 116, ORANGE, radius=26)
    p.rect(346, 424, 30, 64, ORANGE_D, radius=14)
    p.rect(648, 424, 30, 64, ORANGE_D, radius=14)
    # glowing visor
    p.rect(412, 362, 200, 102, CYAN_D, radius=50)
    p.rect(424, 374, 176, 78, paint("#08303d"), radius=38)
    # eyes: two bright slits, wide awake on the night shift
    p.rect(452, 404, 44, 17, CYAN, radius=8)
    p.rect(528, 404, 44, 17, CYAN, radius=8)
    # voice waveform under the eyes (on comms, all night)
    wave = [(452, 440), (478, 440), (490, 424), (504, 452), (516, 434),
            (528, 440), (572, 440)]
    p.path(wave, 8, CYAN)
    # mouth grille
    for i in range(3):
        p.stroke(472, 502 + i * 17, 552, 502 + i * 17, 8, CYAN_D)
    # mic boom from the right ear cup to the grille
    p.path([(662, 506), (646, 552), (584, 540)], 14, ORANGE)
    p.disc(576, 538, 17, ORANGE_D)
    p.disc(576, 538, 8, CREAM)
    # cheek bolts
    p.disc(424, 516, 10, ORANGE)
    p.disc(600, 516, 10, ORANGE)
    p.clip = None
    # inner rim highlight over the scene edge
    p.ring(CX, CY, INNER_R + 2, 6, CREAM, 200)


def main():
    p = Patch()
    card(p)
    badge_rings(p)
    sky(p)
    operator(p)
    # twin chevrons pinned at the foot of the badge, like rank stripes
    for dy in (0, 30):
        p.path([(452, 884 + dy), (512, 922 + dy), (572, 884 + dy)], 17, GOLD)
    out = os.environ.get("MAKEFUN_OUTPUT_DIR")
    path = os.path.join(out, "entry.png") if out else "/output/entry.png"
    try:
        p.save(path)
    except OSError:
        p.save(os.path.join(os.getcwd(), "entry.png"))


if __name__ == "__main__":
    main()
