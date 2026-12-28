"""Real things, by their real height: a day with 300 contributions is a 300-meter tower.

Each one is a small isometric drawing made of tapered boxes and cones. Heights are in meters, to the tip, as given by
each one's article in the English Wikipedia (read on 2026-12-26). They are drawn on one scale, so the city can be read
as a chart: twice as tall in the picture means a taller thing in the world.
"""
import math


def mix(color, other, t):
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


class Pen:
    """Draws one landmark inside its cell. Heights go from 0 (ground) to 1 (tip); widths are in cells from its centre."""

    def __init__(self, P, gx, gy, h, base, t, k=1):
        self.P, self.cx, self.cy, self.h, self.base, self.t, self.k, self.s = P, gx + 0.5, gy + 0.5, h, base, t, k, []
        self.night = bool(t["window_off"])
        self.dark, self.light = mix(base, "#000000", 0.45), mix(base, "#ffffff", 0.45)
        self.gold = "#e3b341" if self.night else "#bf8700"

    def green(self, c):
        """With the theme's `mono`, everything stays in the calendar's green: a colour that is not green becomes the day's
        green, as light or as dark as it was (white marble is pale green, a red bridge a deep one)."""
        if not self.t.get("mono") or not c.startswith("#") or len(c) != 7:
            return c
        r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
        if g - max(r, b) > 10:
            return c
        lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
        return mix(self.base, "#ffffff", min(0.8, (lum - 0.5) * 1.5)) if lum >= 0.5 else mix(self.base, "#000000", min(0.6, (0.5 - lum) * 1.5))

    def at(self, x, y, z):
        return self.P(self.cx + x * self.k, self.cy + y * self.k, self.h * z)

    def shape(self, points, fill, opacity=None):
        extra = f' fill-opacity="{opacity}"' if opacity else ""
        self.s.append(f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}" fill="{self.green(fill)}"{extra}/>')

    def box(self, a0, a1, z0, z1, color=None, b0=None, b1=None, x=0, y=0, roof=True):
        """A box that tapers from half-width a0 to a1 (b0 to b1 the other way), with its two visible faces and its roof."""
        c = color or self.base
        b0, b1 = a0 if b0 is None else b0, a1 if b1 is None else b1
        A = lambda dx, dy, z: self.at(x + dx, y + dy, z)      # noqa: E731
        self.shape([A(a0, -b0, z0), A(a0, b0, z0), A(a1, b1, z1), A(a1, -b1, z1)], c)
        self.shape([A(-a0, b0, z0), A(a0, b0, z0), A(a1, b1, z1), A(-a1, b1, z1)], mix(c, "#000000", 0.25))
        if roof and a1 > 0.01:
            self.shape([A(-a1, -b1, z1), A(a1, -b1, z1), A(a1, b1, z1), A(-a1, b1, z1)], mix(c, "#ffffff", 0.22))

    def cone(self, r0, r1, z0, z1, color=None, x=0, y=0, x1=None, roof=True):
        """A round section from radius r0 to r1: lit on the right, in shade on the left. `x1` leans it."""
        c, n, x1 = color or self.base, 6, x if x1 is None else x1

        def ring(cx, r, z, a, b):
            X, Y = self.at(cx, y, z)
            w = r * self.k * abs(self.P(1, 0)[0] - self.P(0, 1)[0]) * 0.7071
            return [(X + w * math.cos(a + (b - a) * i / n), Y + w / 2 * math.sin(a + (b - a) * i / n)) for i in range(n + 1)]
        half = math.pi / 2
        self.shape(ring(x, r0, z0, 0, half) + ring(x1, r1, z1, half, 0), c)
        self.shape(ring(x, r0, z0, half, math.pi) + ring(x1, r1, z1, math.pi, half), mix(c, "#000000", 0.25))
        if roof and r1 > 0.01:
            self.shape(ring(x1, r1, z1, 0, 2 * math.pi) + ring(x1, r1, z1, math.pi, 2 * math.pi), mix(c, "#ffffff", 0.22))

    def mast(self, z0, z1, width=1.2, color=None, x=0, y=0, x1=None, y1=None):
        (ax, ay), (bx, by) = self.at(x, y, z0), self.at(x if x1 is None else x1, y if y1 is None else y1, z1)
        self.s.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{self.green(color or self.light)}" stroke-width="{width}" stroke-linecap="round"/>')

    def on(self, face, r, points, color, opacity=None):
        """A drawing on a face at half-width r: points are (along the face, height)."""
        self.shape([self.at(r, u, z) if face == "right" else self.at(u, r, z) for u, z in points], color, opacity)

    def lights(self, a0, a1, z0, z1, rows, columns=3):
        """Lit windows, only at night."""
        if not self.night:
            return
        for i in range(rows):
            f = (i + 0.35) / rows
            z, a, d = z0 + (z1 - z0) * f, a0 + (a1 - a0) * f, (z1 - z0) / rows * 0.42
            for k in range(columns):
                u, w = a * (2 * (k + 0.5) / columns - 1), a * 0.55 / columns
                if (i * 7 + k * 3) % 5:
                    self.on("right", a, [(u - w, z), (u + w, z), (u + w, z + d), (u - w, z + d)], self.t["window"], 0.75)
                if (i * 5 + k) % 4:
                    self.on("left", a, [(u - w, z), (u + w, z), (u + w, z + d), (u - w, z + d)], self.t["window"], 0.45)


def moai(p):
    p.box(0.3, 0.3, 0, 0.08, mix(p.base, "#000000", 0.3), 0.3, 0.3)
    p.box(0.15, 0.19, 0.08, 0.5, None, 0.2, 0.22)
    p.box(0.13, 0.14, 0.5, 1, mix(p.base, "#ffffff", 0.12), 0.13, 0.15)
    p.on("right", 0.145, [(-0.13, 0.84), (0.13, 0.84), (0.13, 0.76), (-0.13, 0.76)], p.dark)
    p.on("right", 0.16, [(-0.035, 0.82), (0.035, 0.82), (0.055, 0.63), (-0.055, 0.63)], p.light)


def sphinx(p):
    p.box(0.42, 0.42, 0, 0.3, None, 0.17, 0.15)
    p.box(0.3, 0.26, 0.3, 0.55, None, 0.14, 0.1, x=-0.1)
    p.box(0.17, 0.11, 0.42, 1, mix(p.base, "#ffffff", 0.15), 0.17, 0.11, x=0.16)
    p.shape([p.at(0.3, -0.06, 0.92), p.at(0.3, 0.06, 0.92), p.at(0.31, 0.07, 0.62), p.at(0.31, -0.07, 0.62)], p.dark, 0.7)


def castillo(p):
    n = 7
    for i in range(n):
        a = 0.46 - 0.29 * i / n
        p.box(a, a - 0.02, 0.78 * i / n, 0.78 * (i + 1) / n)
    p.shape([p.at(0.47, -0.06, 0), p.at(0.47, 0.06, 0), p.at(0.18, 0.06, 0.78), p.at(0.18, -0.06, 0.78)], p.light)
    p.shape([p.at(-0.06, 0.47, 0), p.at(0.06, 0.47, 0), p.at(0.06, 0.18, 0.78), p.at(-0.06, 0.18, 0.78)], mix(p.light, "#000000", 0.2))
    p.box(0.12, 0.12, 0.78, 1, p.light)
    p.on("right", 0.121, [(-0.03, 0.78), (0.03, 0.78), (0.03, 0.93), (-0.03, 0.93)], p.dark)


def araucaria(p):
    p.mast(0, 0.8, 2, p.t["trunk"])
    for z, r in ((0.6, 0.24), (0.7, 0.34), (0.8, 0.3), (0.9, 0.18)):
        p.cone(r * 0.55, r, z, z + 0.05, mix(p.t["tree"], "#000000", 0.15), roof=False)
        p.cone(r, r * 0.5, z + 0.05, z + 0.1, mix(p.t["tree"], "#ffffff", (z - 0.5) / 2.5))


def christ(p):
    p.box(0.16, 0.12, 0, 0.21, p.dark)
    p.cone(0.1, 0.085, 0.21, 0.78, p.light)
    p.box(0.05, 0.05, 0.74, 0.86, p.light, 0.4, 0.4)
    p.cone(0.05, 0.04, 0.86, 1, p.light)


def arch(p):
    p.box(0.27, 0.27, 0, 0.84, None, 0.4, 0.4)
    opening = [(-0.13, 0), (0.13, 0), (0.13, 0.4), (0.09, 0.53), (0, 0.6), (-0.09, 0.53), (-0.13, 0.4)]
    p.on("right", 0.27, opening, p.dark)
    p.shape([p.at(u * 0.6, 0.4, z * 0.75) for u, z in opening], mix(p.dark, "#000000", 0.3))
    p.box(0.3, 0.3, 0.84, 0.88, p.light, 0.43, 0.43)
    p.box(0.26, 0.26, 0.88, 1, None, 0.39, 0.39)


def pisa(p):
    lean = lambda z: 0.17 * z      # noqa: E731
    for i in range(7):
        z0, z1 = i * 0.127, (i + 1) * 0.127
        p.cone(0.2, 0.2, z0, z1 - 0.02, p.light, x=lean(z0), x1=lean(z1), roof=False)
        p.cone(0.215, 0.215, z1 - 0.025, z1, None, x=lean(z1))
    p.cone(0.14, 0.14, 0.889, 1, p.light, x=lean(0.889), x1=lean(1))


def lighthouse(p):
    white = "#e6edf3" if p.night else "#ffffff"
    p.box(0.17, 0.15, 0, 0.1, p.dark)
    n = 9
    for i in range(n):
        a, b = i / n, (i + 1) / n
        p.cone(0.125 - 0.05 * a, 0.125 - 0.05 * b, 0.1 + 0.72 * a, 0.1 + 0.72 * b, "#24292f" if i % 2 else white, roof=False)
    p.cone(0.11, 0.11, 0.82, 0.85, p.dark)
    p.cone(0.06, 0.06, 0.85, 0.93, p.gold)
    p.cone(0.075, 0.01, 0.93, 1, p.dark, roof=False)


def opera_house(p):
    white = "#e6edf3" if p.night else "#f6f8fa"
    p.box(0.46, 0.46, 0, 0.18, None, 0.3, 0.3)
    n = 8
    for y in (-0.13, 0.15):
        for x, r, z in ((-0.42, 0.3, 0.66), (-0.24, 0.36, 1.0), (0.04, 0.3, 0.72)):
            back = [(x + r * (1 - math.cos(a * math.pi / 2 / n)), 0.18 + (z - 0.18) * math.sin(a * math.pi / 2 / n)) for a in range(n + 1)]
            front = [(x + r * (0.62 + 0.38 * (1 - a / n) ** 1.6), z - (z - 0.18) * a / n) for a in range(n + 1)]
            p.shape([p.at(u, y + 0.1 * (z - v) / z, v) for u, v in back + front], mix(white, "#000000", 0.14))
            p.shape([p.at(u, y + 0.1 * (z - v) / z, v) for u, v in front] + [p.at(x + r * 0.62, y - 0.1, 0.18)], mix(p.base, "#000000", 0.2))


def taj_mahal(p):
    white = "#e6edf3" if p.night else "#f6f8fa"
    shade = mix(white, p.base, 0.18)
    p.box(0.47, 0.47, 0, 0.07, p.base)

    def minaret(x, y):
        p.cone(0.028, 0.02, 0.07, 0.6, shade, x=x, y=y)
        p.cone(0.03, 0.004, 0.6, 0.67, white, x=x, y=y, roof=False)
    for x, y in ((-0.4, -0.4), (0.4, -0.4), (-0.4, 0.4)):
        minaret(x, y)
    p.box(0.24, 0.24, 0.07, 0.44, shade)
    for face in ("right", "left"):
        p.on(face, 0.241, [(-0.09, 0.07), (0.09, 0.07), (0.09, 0.3), (0, 0.4), (-0.09, 0.3)], mix(shade, "#000000", 0.35))
    for x, y in ((-0.15, -0.15), (0.17, -0.15), (-0.15, 0.17)):
        p.cone(0.055, 0.055, 0.44, 0.5, shade, x=x, y=y, roof=False)
        p.cone(0.06, 0.004, 0.5, 0.6, white, x=x, y=y, roof=False)
    p.cone(0.12, 0.12, 0.44, 0.56, shade, roof=False)
    for r0, r1, z0, z1 in ((0.12, 0.155, 0.56, 0.64), (0.155, 0.14, 0.64, 0.74), (0.14, 0.07, 0.74, 0.85), (0.07, 0.01, 0.85, 0.92)):
        p.cone(r0, r1, z0, z1, white, roof=False)
    p.mast(0.92, 1, 1, p.gold)
    p.cone(0.055, 0.055, 0.44, 0.5, shade, x=0.17, y=0.17, roof=False)
    p.cone(0.06, 0.004, 0.5, 0.6, white, x=0.17, y=0.17, roof=False)
    minaret(0.4, 0.4)


def big_ben(p):
    p.box(0.15, 0.15, 0, 0.56)
    p.lights(0.15, 0.15, 0.04, 0.54, 7, 2)
    p.box(0.175, 0.175, 0.56, 0.73, p.light)
    for face in ("right", "left"):
        ring = [(0.115 * math.cos(a * math.pi / 5), 0.645 + 0.062 * math.sin(a * math.pi / 5)) for a in range(10)]
        p.on(face, 0.178, ring, p.gold if p.night else "#ffffff")
    p.box(0.175, 0.1, 0.73, 0.82, p.dark)
    p.box(0.1, 0.09, 0.82, 0.86, p.gold)
    p.box(0.09, 0.004, 0.86, 1, p.dark, roof=False)


def liberty(p):
    p.box(0.33, 0.3, 0, 0.1, p.dark)
    p.box(0.17, 0.13, 0.1, 0.48, mix(p.base, "#ffffff", 0.1))
    p.cone(0.13, 0.07, 0.48, 0.78, p.light)
    p.mast(0.74, 0.94, 2.4, p.light, x=0.02, y=-0.05, x1=0.05, y1=-0.13)
    p.cone(0.045, 0.045, 0.79, 0.86, p.light)
    for d in (-0.09, -0.045, 0, 0.045, 0.09):
        p.mast(0.85, 0.895, 0.7, p.light, y=d * 0.4, y1=d)
    p.cone(0.035, 0.012, 0.93, 1, p.gold, x=0.05, y=-0.13)


def saturn_v(p):
    white = "#e6edf3" if p.night else "#f6f8fa"
    for x, y in ((0.16, 0), (0, 0.16)):
        p.shape([p.at(x * 0.6, y * 0.6, 0.1), p.at(x * 1.5, y * 1.5, 0), p.at(x * 0.6, y * 0.6, 0)], p.dark)
    p.cone(0.125, 0.125, 0, 0.38, white, roof=False)
    p.cone(0.127, 0.127, 0.3, 0.35, "#24292f", roof=False)
    p.cone(0.125, 0.125, 0.38, 0.6, white, roof=False)
    p.cone(0.127, 0.127, 0.4, 0.43, "#24292f", roof=False)
    p.cone(0.125, 0.085, 0.6, 0.66, "#24292f", roof=False)
    p.cone(0.085, 0.085, 0.66, 0.78, white, roof=False)
    p.cone(0.085, 0.05, 0.78, 0.86, p.base, roof=False)
    p.cone(0.05, 0.012, 0.86, 0.92, white, roof=False)
    p.mast(0.92, 1, 1.2, white)


def redwood(p):
    p.cone(0.06, 0.035, 0, 0.5, "#8a4b2a" if p.night else "#a0522d", roof=False)
    for i in range(7):
        z = 0.3 + i * 0.1
        p.cone(0.19 - i * 0.022, 0.03, z, z + 0.13 if i < 6 else 1, mix(p.t["tree"], "#000000", 0.18 - i * 0.03), roof=False)


def entel(p):
    p.box(0.3, 0.3, 0, 0.07, p.dark)
    p.cone(0.1, 0.09, 0.07, 0.62)
    for i in range(5):
        z = 0.6 + i * 0.055
        p.cone(0.21, 0.21, z, z + 0.035, p.light if i % 2 else p.base)
    p.cone(0.11, 0.1, 0.87, 0.9)
    p.mast(0.9, 1, 1.4)


def london_eye(p):
    n = 24
    wheel = lambda r, i: p.at(0.46 * r * math.cos(2 * math.pi * i / n), -0.46 * r * math.cos(2 * math.pi * i / n), 0.54 + 0.46 * r * math.sin(2 * math.pi * i / n))      # noqa: E731
    for i in range(0, n // 2):
        a, b = wheel(0.95, i), wheel(0.95, i + n // 2)
        p.s.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{p.light}" stroke-width=".5" stroke-opacity=".7"/>')
    for i in range(n):
        p.shape([wheel(1, i), wheel(1, i + 1), wheel(0.93, i + 1), wheel(0.93, i)], p.base)
    for i in range(0, n, 2):
        x, y = wheel(1.03, i)
        p.s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{max(0.9, p.h / 45):.1f}" fill="{p.light}"/>')
    for x, y in ((0.3, 0.12), (0.12, 0.3)):
        p.mast(0, 0.54, 2.2, p.dark, x=x, y=y, x1=0, y1=0)


def pyramid(p):
    p.shape([p.at(0.47, -0.47, 0), p.at(0.47, 0.47, 0), p.at(0, 0, 1)], p.base)
    p.shape([p.at(-0.47, 0.47, 0), p.at(0.47, 0.47, 0), p.at(0, 0, 1)], mix(p.base, "#000000", 0.28))
    for k in range(1, 9):
        f = 1 - k / 9
        a, b, c = p.at(0.47 * f, -0.47 * f, k / 9), p.at(0.47 * f, 0.47 * f, k / 9), p.at(-0.47 * f, 0.47 * f, k / 9)
        p.s.append(f'<polyline points="{a[0]:.1f},{a[1]:.1f} {b[0]:.1f},{b[1]:.1f} {c[0]:.1f},{c[1]:.1f}" fill="none" stroke="{p.t["lines"]}" stroke-width=".8"/>')


def obelisk(p):
    p.box(0.1, 0.07, 0, 0.9, p.light)
    p.box(0.07, 0.004, 0.9, 1, p.light, roof=False)


def space_needle(p):
    for x, y in ((-0.17, 0.02), (0.02, -0.17), (0.13, 0.13)):
        p.mast(0, 0.55, 2.2, p.base, x=x, y=y, x1=x * 0.25, y1=y * 0.25)
        p.mast(0.55, 0.8, 2.2, p.base, x=x * 0.25, y=y * 0.25, x1=x * 0.7, y1=y * 0.7)
    p.cone(0.03, 0.03, 0, 0.8, p.dark)
    p.cone(0.1, 0.27, 0.77, 0.82, roof=False)
    p.cone(0.27, 0.25, 0.82, 0.84, p.light)
    p.cone(0.2, 0.05, 0.85, 0.9, p.light)
    p.mast(0.9, 1, 1.5)


def gateway(p):
    n, half = 22, 0.48
    curve = [(-half + 2 * half * i / n, 1 - (math.cosh(3 * (2 * i / n - 1)) - 1) / (math.cosh(3) - 1)) for i in range(n + 1)]
    outer = [p.at(u * 0.7, -u * 0.7, z) for u, z in curve]
    inner = [p.at(u * 0.58, -u * 0.58, z * 0.93) for u, z in curve]
    p.shape(outer + inner[::-1], p.light)
    p.shape([(x + 2, y + 1) for x, y in inner] + inner[::-1], p.dark)


def golden_gate(p):
    red = "#c0452c" if p.night else "#d1492e"
    p.box(0.1, 0.1, 0, 0.06, p.dark, 0.36, 0.36)
    p.box(0.07, 0.045, 0.06, 1, red, 0.07, 0.045, y=-0.25)
    for z0, z1 in ((0.28, 0.33), (0.5, 0.56), (0.7, 0.76), (0.88, 0.95)):
        p.box(0.04, 0.04, z0, z1, red, 0.22, 0.22)
    p.box(0.07, 0.045, 0.06, 1, red, 0.07, 0.045, y=0.25)


def eiffel(p):
    def r(z):
        return 0.43 * (1 - z) ** 2.6 + 0.02

    def legs(z0, z1, n):
        for i in range(n):
            a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
            wa, wb = max(0.05, r(a) * 0.42), max(0.04, r(b) * 0.42)
            for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                qa, qb = r(a) - wa / 2, r(b) - wb / 2
                P = lambda dx, dy, z, q: p.at(sx * q + dx, sy * q + dy, z)      # noqa: E731,B023
                p.shape([P(wa / 2, -wa / 2, a, qa), P(wa / 2, wa / 2, a, qa), P(wb / 2, wb / 2, b, qb), P(wb / 2, -wb / 2, b, qb)], p.base)
                p.shape([P(-wa / 2, wa / 2, a, qa), P(wa / 2, wa / 2, a, qa), P(wb / 2, wb / 2, b, qb), P(-wb / 2, wb / 2, b, qb)], mix(p.base, "#000000", 0.25))
    legs(0, 0.17, 3)
    p.box(r(0.17) + 0.03, r(0.2) + 0.03, 0.17, 0.2, p.light)
    legs(0.2, 0.35, 3)
    p.box(r(0.35) + 0.025, r(0.38) + 0.025, 0.35, 0.375, p.light)
    for i in range(8):
        a, b = 0.375 + 0.505 * i / 8, 0.375 + 0.505 * (i + 1) / 8
        p.box(r(a), r(b), a, b, roof=False)
    p.box(0.045, 0.045, 0.88, 0.91, p.light)
    p.box(0.03, 0.02, 0.91, 0.94)
    p.mast(0.94, 1, 1.3)


def empire_state(p):
    for a, z0, z1, rows in ((0.36, 0, 0.1, 2), (0.27, 0.1, 0.3, 4), (0.22, 0.3, 0.66, 8), (0.17, 0.66, 0.8, 3)):
        p.box(a, a, z0, z1)
        p.lights(a, a, z0, z1, rows)
        if not p.night:
            for u in (-0.4, 0, 0.4):
                p.on("right", a, [(a * u - 0.012, z0), (a * u + 0.012, z0), (a * u + 0.012, z1), (a * u - 0.012, z1)], p.light, 0.5)
    p.box(0.1, 0.09, 0.8, 0.84, p.light)
    p.cone(0.055, 0.04, 0.84, 0.88, p.light)
    p.mast(0.88, 1, 1.6)


def taipei(p):
    p.box(0.3, 0.19, 0, 0.23)
    p.lights(0.3, 0.19, 0.02, 0.22, 4)
    for i in range(8):
        z0 = 0.23 + i * 0.075
        p.box(0.155, 0.205, z0, z0 + 0.07)
        p.lights(0.155, 0.2, z0, z0 + 0.07, 1)
        p.box(0.21, 0.21, z0 + 0.066, z0 + 0.075, p.light)
    p.box(0.12, 0.1, 0.83, 0.88)
    p.box(0.06, 0.05, 0.88, 0.92, p.light)
    p.mast(0.92, 1, 1.6)


def cn_tower(p):
    p.cone(0.19, 0.075, 0, 0.18, roof=False)
    p.cone(0.075, 0.05, 0.18, 0.62, roof=False)
    p.cone(0.07, 0.19, 0.6, 0.625, p.dark, roof=False)
    p.cone(0.19, 0.19, 0.625, 0.645, p.light, roof=False)
    p.cone(0.19, 0.1, 0.645, 0.67, p.light)
    p.cone(0.045, 0.035, 0.67, 0.8, roof=False)
    p.cone(0.06, 0.06, 0.8, 0.815, p.light)
    p.mast(0.815, 1, 1.8)


def shanghai(p):
    n = 16
    for i in range(n):
        a, b = i / n, (i + 1) / n
        p.cone(0.28 - 0.12 * a, 0.28 - 0.12 * b, a * 0.97, b * 0.97, roof=i == n - 1)
        if p.night:
            p.cone(0.281 - 0.12 * a, 0.281 - 0.12 * a, a * 0.97 + 0.012, a * 0.97 + 0.024, p.t["window"], roof=False)
    notch = [(0.8 - 1.5 * i / 20, i / 20) for i in range(21)]
    for (u0, z0), (u1, z1) in zip(notch, notch[1:]):
        r0, r1 = 0.28 - 0.12 * z0, 0.28 - 0.12 * z1
        p.mast(z0 * 0.97, z1 * 0.97, 1.6, p.dark, x=r0 * math.cos(u0 + 0.785), y=r0 * math.sin(u0 + 0.785), x1=r1 * math.cos(u1 + 0.785), y1=r1 * math.sin(u1 + 0.785))
    p.box(0.12, 0.05, 0.965, 1, p.light, x=-0.02, y=-0.02)


def burj(p):
    parts = [(0, 0, 0.125, 0.54, 0)]
    for k, (x, y) in enumerate(((0.36, 0.0), (-0.18, 0.27), (-0.16, -0.27))):      # three wings, each one stepping down as it leaves the core
        parts += [(x * f, y * f, r, z - 0.03 * k, k + 1) for f, r, z in ((0.28, 0.12, 0.44), (0.55, 0.115, 0.31), (0.82, 0.11, 0.19), (1.02, 0.08, 0.09))]
    for x, y, r, z1, k in sorted(parts, key=lambda a: a[0] + a[1]):
        p.cone(r, r, 0, z1, mix(p.base, "#ffffff", (0, 0.1, 0, 0.06)[k]), x=x, y=y)
        if p.night:
            for i in range(1, int(z1 / 0.045)):
                p.cone(r + 0.001, r + 0.001, i * 0.045, i * 0.045 + 0.008, p.t["window"], x=x, y=y, roof=False)
    for r, z0, z1 in ((0.1, 0.54, 0.63), (0.078, 0.63, 0.71), (0.055, 0.71, 0.78), (0.032, 0.78, 0.85)):
        p.cone(r, r, z0, z1)
    p.mast(0.85, 1, 1.8)


# (meters, name, drawing, its width over its height). `None` is drawn by the city itself: a house, or the Gran Torre Costanera.
LANDMARKS = [
    (6, "a house", None, 1), (10, "a moai", moai, 0.6), (20, "the Great Sphinx", sphinx, 2.4), (30, "El Castillo, Chichen Itza", castillo, 1.8), (35, "an araucaria", araucaria, 0.5),
    (38, "Christ the Redeemer", christ, 0.74), (50, "the Arc de Triomphe", arch, 0.9), (56, "the Leaning Tower of Pisa", pisa, 0.29), (64, "the Cape Hatteras Lighthouse", lighthouse, 0.2),
    (67, "the Sydney Opera House", opera_house, 1.8), (73, "the Taj Mahal", taj_mahal, 1.3), (93, "the Statue of Liberty", liberty, 0.5), (96, "Big Ben", big_ben, 0.16), (111, "a Saturn V", saturn_v, 0.12),
    (116, "Hyperion, the tallest tree", redwood, 0.2), (127, "Torre Entel", entel, 0.2), (135, "the London Eye", london_eye, 0.9), (139, "the Great Pyramid", pyramid, 1.66), (169, "the Washington Monument", obelisk, 0.1),
    (184, "the Space Needle", space_needle, 0.23), (192, "the Gateway Arch", gateway, 1), (227, "a Golden Gate tower", golden_gate, 0.17), (300, "the Gran Torre Costanera", None, 0.16),
    (330, "the Eiffel Tower", eiffel, 0.38), (443, "the Empire State Building", empire_state, 0.29), (508, "Taipei 101", taipei, 0.13), (553, "the CN Tower", cn_tower, 0.12), (632, "the Shanghai Tower", shanghai, 0.13),
    (828, "the Burj Khalifa", burj, 0.17),
]
WIDEST = {moai: 0.3, sphinx: 0.42, castillo: 0.46, araucaria: 0.34, christ: 0.4, arch: 0.43, pisa: 0.21, lighthouse: 0.17, opera_house: 0.46, taj_mahal: 0.47, liberty: 0.33, big_ben: 0.175, saturn_v: 0.13, redwood: 0.19,
          entel: 0.3, london_eye: 0.46, pyramid: 0.47, obelisk: 0.1, space_needle: 0.27, gateway: 0.48, golden_gate: 0.36, eiffel: 0.45, empire_state: 0.36, taipei: 0.3, cn_tower: 0.19, shanghai: 0.28, burj: 0.45}


def draw(landmark, P, gx, gy, h, base, t):
    """The drawing of a landmark `h` pixels tall, and where its tip is. Small ones are drawn narrower, to keep their proportions."""
    _, _, how, ratio = landmark
    cell = abs(P(1, 0)[0] - P(0, 0)[0]) * 2
    right = 1.22 * cell * WIDEST[how] / ratio      # the height, in pixels, at which its widths are right
    pen = Pen(P, gx, gy, h, base, t, min(1, max(0.45, h / right)))
    how(pen)
    return pen.s, pen.at(0, 0, 1)


def sheet(themes, theme, columns=7, cell=96):
    """Every landmark side by side, with its name and height, for the README. Not on one scale: each one is as big as it reads best."""
    t, w, h, s = themes[theme], 170, 230, []
    drawn = [m for m in LANDMARKS if m[2]]
    for i, m in enumerate(drawn):
        x0, y0 = (i % columns) * w + w / 2, (i // columns) * h + h - 68 - cell / 4

        def P(x, y, z=0, x0=x0, y0=y0):
            return x0 + (x - y) * cell / 2, y0 + (x + y) * cell / 4 - z
        s.append('<polygon points="%s" fill="%s"/>' % (" ".join(f"{a:.1f},{b:.1f}" for a, b in (P(0, 0), P(1, 0), P(1, 1), P(0, 1))), t["ground"][0]))
        s += draw(m, P, 0, 0, min(150, 40 + 110 * math.sqrt(m[0] / 600)), t["greens"][2], t)[0]
        s.append(f'<text x="{x0:.0f}" y="{y0 + cell / 4 + 40:.0f}" text-anchor="middle" font-family="sans-serif" font-size="11" fill="{t["text"]}">{m[1]}</text>')
        s.append(f'<text x="{x0:.0f}" y="{y0 + cell / 4 + 56:.0f}" text-anchor="middle" font-family="sans-serif" font-size="11" fill="{t["muted"]}">{m[0]} m</text>')
    W, H = columns * w, math.ceil(len(drawn) / columns) * h + 10
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><rect width="{W}" height="{H}" rx="14" fill="{t["background"]}"/>' + "\n".join(s) + "</svg>\n"


def nearest(count, seed=0):
    """The landmark for a day: the closest in height. Small days are many, so when others are about as close, the date picks one."""
    apart = lambda m: abs(math.log(m[0] / max(count, 1)))      # noqa: E731
    best = min(LANDMARKS, key=apart)
    close = [m for m in LANDMARKS if apart(m) <= max(apart(best), 0.16 if count < 150 else 0)]
    return close[seed % len(close)]
