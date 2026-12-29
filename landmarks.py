"""Real things, by their real height: a day with 300 contributions is a 300-meter tower.

Each one is a small isometric drawing, made after photos of the real thing. Heights are in meters, to the tip, as given by
each one's article in the English Wikipedia (read on 2026-12-26 and 2026-12-28). They are drawn on one scale, so the city can
be read as a chart: twice as tall in the picture means a taller thing in the world.
"""
import math

# Where a shadow falls: the shadow of something one cell tall lands this far from its foot, in cells. The sun is to the
# right (the right faces are lit) and behind us on the left (the left faces are in shade), so shadows fall to the left.
SUN = (-0.27, 0.54)

# The calendar's greens as one scale, from the darkest (0) to the lightest (1). Everything is painted with it: mixing a
# green with black or white turns it grey, and this keeps it green in the light and in the shade.
RAMPS = {
    "day": ((0, "#0a3a1c"), (0.18, "#155229"), (0.34, "#216e39"), (0.5, "#30a14e"), (0.64, "#46c768"), (0.78, "#8fe39e"), (0.9, "#cdf5d5"), (1, "#f4fdf6")),
    "night": ((0, "#03160b"), (0.18, "#07281a"), (0.34, "#0b4425"), (0.5, "#0f6a35"), (0.64, "#1f9a45"), (0.78, "#39d353"), (0.9, "#8df09b"), (1, "#e6ffd9")),
}


def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def half(ps):
        out = []
        for q in ps:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (q[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(q)
        return out[:-1]
    return half(pts) + half(pts[::-1])


def shadow_polygon(points):
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in hull(points))}"/>'


def mix(color, other, t):
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def ramp(kind, v):
    stops, v = RAMPS[kind], min(1.0, max(0.0, v))
    for (v0, c0), (v1, c1) in zip(stops, stops[1:]):
        if v <= v1:
            return mix(c0, c1, (v - v0) / (v1 - v0))
    return stops[-1][1]


def spline(points):
    """A smooth curve through (z, value) points, without overshooting: for profiles that swell and taper."""
    zs, vs = [z for z, _ in points], [v for _, v in points]
    d = [(b - a) / (q - p) for a, b, p, q in zip(vs, vs[1:], zs, zs[1:])]
    m = [d[0]] + [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d, d[1:])] + [d[-1]]

    def f(z):
        if z <= zs[0]:
            return vs[0]
        for i in range(len(d)):
            if z <= zs[i + 1]:
                h = zs[i + 1] - zs[i]
                t = (z - zs[i]) / h
                return (vs[i] * (1 + 2 * t) * (1 - t) ** 2 + h * m[i] * t * (1 - t) ** 2 + vs[i + 1] * t * t * (3 - 2 * t) + h * m[i + 1] * t * t * (t - 1))
        return vs[-1]
    return f


def steps(a, b, n):
    return [a + (b - a) * i / n for i in range(n + 1)]


def xy(points):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in points)


class Pen:
    """Draws one landmark inside its lot. Heights go from 0 (ground) to 1 (tip); widths are in cells from its centre; a tone
    goes from 0 (dark) to 1 (light) on the greens of `RAMPS`, or is a real colour, that `mono` turns into its green."""

    def __init__(self, P, gx, gy, h, base, t, k=1, fog=0.0, shadows=None):
        self.P, self.cx, self.cy, self.h, self.t, self.k, self.s = P, gx + 0.5, gy + 0.5, h, t, k, []
        self.fog, self.shadows = fog, shadows      # how far back it is, and where its shadows go (None: no shadows)
        self.cell = cell = abs(P(1, 0)[0] - P(0, 0)[0]) * 2
        self.sx, self.sy = SUN[0] / cell, SUN[1] / cell
        self.night = bool(t["window_off"])
        self.kind = "night" if self.night else "day"
        level = t["greens"].index(base) if base in t["greens"] else 2
        self.shift = (level - 2) * 0.035 if self.night else (1.5 - level) * 0.035      # busy days are stronger, as in the calendar

    # --- Colour ---
    def ink(self, c):
        if isinstance(c, str):
            if not self.t.get("mono"):
                return mix(c, self.t["background"], self.fog) if self.fog else c
            r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
            c = 0.1 + 0.9 * (0.3 * r + 0.59 * g + 0.11 * b) - (0.12 if self.night else 0)
        c = ramp(self.kind, c + self.shift)
        return mix(c, self.t["background"], self.fog) if self.fog else c

    def turned(self, c, left):
        """The tone of a face: `left` 0 looks right, to the sun; 1 looks left, in the shade; -1 looks up."""
        if left < 0:
            return mix(c, "#ffffff", 0.3 * -left) if isinstance(c, str) else c + 0.12 * -left
        deep = 0.13 if self.night else 0.18
        return mix(c, "#0b1f14", 0.34 * left) if isinstance(c, str) else c - deep * left

    # --- Where things are ---
    def at(self, x, y, z):
        return self.P(self.cx + x * self.k, self.cy + y * self.k, self.h * z)

    def ground(self, x, y, z):
        """Where the shadow of a point falls on the ground."""
        zz = self.h * z
        return self.P(self.cx + x * self.k + self.sx * zz, self.cy + y * self.k + self.sy * zz, 0)

    def many(self, length, every, low=1, high=60):
        """How many things fit up `length` of the height, one every `every` pixels: a small drawing gets fewer."""
        return max(low, min(high, round(length * self.h / every)))

    def cast(self, points):
        if self.shadows is not None:
            self.shadows.append(shadow_polygon([self.ground(*q) for q in points]))

    def cast_line(self, points, width):
        if self.shadows is not None:
            self.shadows.append(f'<polyline points="{xy(self.ground(*q) for q in points)}" fill="none" stroke="#000000" stroke-width="{width:.1f}" stroke-linecap="round"/>')

    # --- Shapes ---
    def shape(self, points, c, opacity=None):
        """A flat piece, from points already on screen."""
        extra = f' fill-opacity="{opacity:g}"' if opacity else ""
        self.s.append(f'<polygon points="{xy(points)}" fill="{self.ink(c)}"{extra}/>')

    def face(self, points, c, opacity=None):
        self.shape([self.at(*q) for q in points], c, opacity)

    def veil(self, points, name):
        """A light over a face or a body: `cc-sheen` fades from the sky to the ground, `cc-round` goes round a body."""
        self.s.append(f'<polygon points="{xy(points)}" fill="url(#{name})"/>')

    def pieces(self, shapes, c, opacity=None):
        """Many flat pieces of one colour, from (x, y, z) points: windows, panels."""
        d = "".join("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in (self.at(*q) for q in one)) + "Z" for one in shapes)
        extra = f' fill-opacity="{opacity:g}"' if opacity else ""
        if d:
            self.s.append(f'<path d="{d}" fill="{self.ink(c)}"{extra}/>')

    def lines(self, runs, c, width=0.6, opacity=None, dash=None, cap="round"):
        """Many strokes of one colour, each one through its (x, y, z) points."""
        d = "".join("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in (self.at(*q) for q in run)) for run in runs)
        extra = (f' stroke-opacity="{opacity:g}"' if opacity else "") + (f' stroke-dasharray="{dash}"' if dash else "")
        if d:
            self.s.append(f'<path d="{d}" fill="none" stroke="{self.ink(c)}" stroke-width="{width:g}" stroke-linecap="{cap}" stroke-linejoin="round"{extra}/>')

    def pole(self, a, b, c, width=1.0):
        self.cast_line([a, b], width)
        self.lines([(a, b)], c, width)

    def box(self, a, z0, z1, c, b=None, a1=None, b1=None, x=0, y=0, roof=True, edge=True, sheen=None):
        """A box of half-widths a and b, that may taper to a1 and b1: its two faces, its roof and the corner that faces us."""
        b = a if b is None else b
        a1 = a if a1 is None else a1
        b1 = (a1 if b == a else b) if b1 is None else b1
        A = lambda dx, dy, z: (x + dx, y + dy, z)      # noqa: E731
        self.cast([A(i * a, j * b, z0) for i in (-1, 1) for j in (-1, 1)] + [A(i * a1, j * b1, z1) for i in (-1, 1) for j in (-1, 1)])
        right = [A(a, -b, z0), A(a, b, z0), A(a1, b1, z1), A(a1, -b1, z1)]
        left = [A(-a, b, z0), A(a, b, z0), A(a1, b1, z1), A(-a1, b1, z1)]
        self.face(right, c)
        self.face(left, self.turned(c, 1))
        if sheen if sheen is not None else (z1 - z0) * self.h > 26:
            self.veil([self.at(*q) for q in right], "cc-sheen")
            self.veil([self.at(*q) for q in left], "cc-sheen")
        if edge and (z1 - z0) * self.h > 5:
            self.lines([(A(a, b, z0), A(a1, b1, z1))], self.turned(c, -1), 0.5, 0.8)
        if roof and max(a1, b1) > 0.012:
            self.face([A(-a1, -b1, z1), A(a1, -b1, z1), A(a1, b1, z1), A(-a1, b1, z1)], self.turned(c, -1))

    def prism(self, plan, z0, z1, c, top=None, roof=True):
        """A prism over a convex plan [(x, y)], or with `top` one that changes as it rises: each face shaded by where it looks.
        Gives the faces we see, as (one end, the other, how far left it looks)."""
        top = top or plan
        mx, my = sum(q[0] for q in plan) / len(plan), sum(q[1] for q in plan) / len(plan)
        self.cast([(*q, z0) for q in plan] + [(*q, z1) for q in top])
        seen = []
        for i, (p, q) in enumerate(zip(plan, plan[1:] + plan[:1])):
            nx, ny = q[1] - p[1], p[0] - q[0]
            if nx * ((p[0] + q[0]) / 2 - mx) + ny * ((p[1] + q[1]) / 2 - my) < 0:
                nx, ny = -nx, -ny
            if nx + ny <= 1e-9:
                continue
            left = math.atan2(ny, nx) / (math.pi / 2)
            self.face([(*p, z0), (*q, z0), (*top[(i + 1) % len(top)], z1), (*top[i], z1)], self.turned(c, max(-0.3, min(1.3, left))))
            seen.append((p, q, left))
        if roof:
            self.face([(*q, z1) for q in top], self.turned(c, -1))
        return seen

    def ring(self, r, z, x=0, y=0, n=20):
        X, Y = self.at(x, y, z)
        w = r * self.k * self.cell * 0.7071
        return [(X + w * math.cos(2 * math.pi * i / n), Y + w / 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def turn(self, profile, c, x=0, y=0, x1=None, roof=True, shade=True, cast=True):
        """A round body, from its profile [(radius, z)] going up: one colour, and over it the light going round. `x1` leans it."""
        z0, z1 = profile[0][1], profile[-1][1]
        lean = (lambda z: x) if x1 is None else (lambda z: x + (x1 - x) * (z - z0) / (z1 - z0))
        rings = [[(round(a, 1), round(b, 1)) for a, b in self.ring(max(r, 0.002), z, lean(z), y)] for r, z in profile]
        if cast:
            self.cast([(lean(z) + r * i, y + r * j, z) for r, z in profile for i, j in ((1, 0), (0, 1), (-1, 0), (0, -1), (0.7, 0.7), (-0.7, -0.7), (0.7, -0.7), (-0.7, 0.7))])
        d = "".join("M" + "L".join(f"{a:g} {b:g}" for a, b in hull(p + q)) + "Z" for p, q in zip(rings, rings[1:]))
        self.s.append(f'<path d="{d}" fill="{self.ink(c)}"/>')
        if shade:
            self.s.append(f'<path d="{d}" fill="url(#{"cc-round" if isinstance(c, str) or c < 0.62 else "cc-pale"})"/>')
        if roof and profile[-1][0] > 0.015:
            self.shape(rings[-1], self.turned(c, -1))

    def round_at(self, r, a, z, x=0, y=0):
        """A point on a round body, by its angle: 0 is its right edge, pi / 2 the front, pi its left edge."""
        X, Y = self.at(x, y, z)
        w = r * self.k * self.cell * 0.7071
        return X + w * math.cos(a), Y + w / 2 * math.sin(a)

    def ribs(self, r, z0, z1, n, c, r1=None, width=0.6, opacity=0.7, x=0, y=0, x1=None):
        """Lines up the front of a round body: columns, folds, mullions."""
        r1, x1 = r if r1 is None else r1, x if x1 is None else x1
        d = ""
        for i in range(1, n + 1):
            a = math.pi * i / (n + 1)
            (xa, ya), (xb, yb) = self.round_at(r, a, z0, x, y), self.round_at(r1, a, z1, x1, y)
            d += f"M{xa:.1f} {ya:.1f}L{xb:.1f} {yb:.1f}"
        self.s.append(f'<path d="{d}" fill="none" stroke="{self.ink(c)}" stroke-width="{width:g}" stroke-opacity="{opacity:g}"/>')

    def hoop(self, r, z, c, width=0.6, opacity=None, x=0, y=0):
        """The front half of a ring round a body: a ledge, a joint."""
        pts = [self.round_at(r, math.pi * i / 12, z, x, y) for i in range(13)]
        extra = f' stroke-opacity="{opacity:g}"' if opacity else ""
        self.s.append(f'<polyline points="{xy(pts)}" fill="none" stroke="{self.ink(c)}" stroke-width="{width:g}"{extra}/>')

    # --- On the two faces of a box ---
    def on(self, side, r, u, z):
        return (r, u, z) if side == "right" else (u, r, z)

    def panes(self, side, r, shapes, c, opacity=None):
        """Flat pieces on a face at half-width r, or r(z) where it slopes: each one a list of (along the face, height)."""
        R = r if callable(r) else (lambda z: r)
        self.pieces([[self.on(side, R(z), u, z) for u, z in one] for one in shapes], c if side == "right" else self.turned(c, 1), opacity)

    def windows(self, a, z0, z1, rows, columns, c=None, a1=None, b=None, wide=0.5, tall=0.5, x=0, y=0, on=0.6):
        """Rows of windows on the two faces of a box: dark glass by day, some of them lit at night."""
        b = a if b is None else b
        a1 = a if a1 is None else a1
        dark, lit = {"right": [], "left": []}, {"right": [], "left": []}
        for i in range(rows):
            za = z0 + (z1 - z0) * (i + (1 - tall) / 2) / rows
            zb = za + (z1 - z0) * tall / rows
            f = (za - z0) / (z1 - z0)
            r = a + (a1 - a) * f
            for side, half, out in (("right", b * r / a, r), ("left", r, b * r / a)):
                for k in range(columns):
                    u, w = half * (2 * (k + 0.5) / columns - 1), half * wide / columns
                    q = [self.on(side, out + 0.002, u + d, z) for d, z in ((-w, za), (w, za), (w, zb), (-w, zb))]
                    q = [(x + i_, y + j_, z_) for i_, j_, z_ in q]
                    (lit if self.night and (i * 7 + k * 5 + len(side) * 3 + i * k) % 10 < on * 10 else dark)[side].append(q)
        c = 0.3 if c is None else c
        for side in ("left", "right"):
            self.pieces(dark[side], c if side == "right" else self.turned(c, 0.6), 0.9)
            self.pieces(lit[side], self.t["window"] if not self.t.get("mono") else 1.0, 0.95 if side == "right" else 0.7)


def rect(u0, u1, z0, z1):
    return [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]


def arched(u0, u1, z0, z1, rise=None, n=8):
    """An opening with a round top, as (along the face, height) points: `rise` is how much of its height is the arch."""
    rise = (z1 - z0) * 0.35 if rise is None else rise
    mid, half = (u0 + u1) / 2, (u1 - u0) / 2
    return [(u0, z0), (u1, z0)] + [(mid + half * math.cos(math.pi * i / n), z1 - rise + rise * math.sin(math.pi * i / n)) for i in range(n + 1)]


def clip(shape, window):
    """The part of a convex shape seen through a convex window, both on screen: what shows through an arch."""
    turn_ = sum((b[0] - a[0]) * (b[1] + a[1]) for a, b in zip(window, window[1:] + window[:1]))
    out = list(shape)
    for a, b in zip(window, window[1:] + window[:1]):
        inside = lambda q: ((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) * (-1 if turn_ > 0 else 1) >= -1e-9      # noqa: E731,B023
        new = []
        for p, q in zip(out, out[1:] + out[:1]):
            if inside(p) != inside(q):
                d = (b[0] - a[0]) * (q[1] - p[1]) - (b[1] - a[1]) * (q[0] - p[0])
                t = ((b[0] - a[0]) * (a[1] - p[1]) - (b[1] - a[1]) * (a[0] - p[0])) / d if d else 0
                cut = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
                new += [cut, q] if inside(q) else [cut]
            elif inside(q):
                new.append(q)
        out = new
        if not out:
            return []
    return out


def facing(u, v):
    """For a statue that looks at us: `u` cells towards us and `v` to our right, on the ground."""
    return (0.70711 * (u + v), 0.70711 * (u - v))


def tuft(p, x, y, z, r, c, flat=0.72):
    """A clump of leaves: a dark round under a lighter one, up and to the right, where the sun is."""
    X, Y = p.at(x, y, z)
    q = r * p.k * p.cell
    for dx, dy, f, d in ((0, 0, 1, -0.14), (0.12, -0.16, 0.82, 0), (0.28, -0.34, 0.45, 0.12)):
        p.s.append(f'<ellipse cx="{X + dx * q:.1f}" cy="{Y + dy * q:.1f}" rx="{q * f:.1f}" ry="{q * f * flat:.1f}" fill="{p.ink(c + d)}"/>')


def moai(p):
    """Moai on their ahu, as at Tongariki, looking right: long heads with a heavy brow, a straight nose and long ears, and
    one still wears its pukao."""
    p.box(0.24, 0, 0.1, 0.5, b=0.47, sheen=False)
    p.box(0.19, 0.1, 0.17, 0.62, b=0.45, sheen=False)
    for y, top, hat in ((-0.3, 0.9, False), (0, 0.86, True), (0.3, 0.93, False)):
        z = lambda f, top=top: 0.17 + (top - 0.17) * f      # noqa: E731
        p.box(0.075, z(0), z(0.45), 0.72, b=0.1, a1=0.07, b1=0.105, y=y, sheen=False, edge=False)
        p.panes("right", 0.079, [[(y - 0.1, z(0.06)), (y + 0.1, z(0.06)), (y + 0.1, z(0.13)), (y - 0.1, z(0.13))]], 0.55)      # its hands, under the belly
        p.box(0.068, z(0.42), z(1), 0.8, b=0.076, a1=0.062, b1=0.07, x=0.014, y=y, sheen=False, edge=False)
        p.panes("right", 0.084, [rect(y - 0.066, y - 0.018, z(0.7), z(0.81)), rect(y + 0.018, y + 0.066, z(0.7), z(0.81))], 0.2)       # the eyes, in the shade of the brow
        p.panes("right", 0.084, [rect(y - 0.045, y + 0.045, z(0.5), z(0.54))], 0.3)
        p.panes("left", y + 0.077, [rect(-0.03, 0.012, z(0.52), z(0.8))], 0.92)              # an ear
        p.box(0.012, z(0.56), z(0.82), 0.92, b=0.018, x=0.094, y=y, sheen=False, edge=False)
        p.box(0.012, z(0.81), z(0.88), 0.9, b=0.076, x=0.088, y=y, sheen=False, edge=False)
        if hat:
            p.turn([(0.075, z(1)), (0.08, z(1) + 0.03), (0.075, 1)], 0.36, x=0.014, y=y)


def sphinx(p):
    """The Great Sphinx: a lion lying down, its haunches behind and its paws stretched out to the right, with the head of a
    king in his striped nemes."""
    p.box(0.495, 0, 0.05, 0.86, b=0.3, sheen=False)

    def loaf(x0, x1, w0, z0, z1, c, w1=0.55, end=0.0):
        """A long rounded volume along x, from its sides up to its back."""
        plan = lambda k, e: [(x1 - e, -w0 * k), (x1 - e, w0 * k), (x0 + e, w0 * k), (x0 + e, -w0 * k)]      # noqa: E731
        zs = ((0, 1.0, 0.0), (0.55, 0.97, 0.01), (0.82, 0.82, 0.03), (1, w1, 0.06))
        for (f0, k0, e0), (f1, k1, e1) in zip(zs, zs[1:]):
            p.prism(plan(k0, e0 + end * f0), z0 + (z1 - z0) * f0, z0 + (z1 - z0) * f1, c + 0.05 * f0, top=plan(k1, e1 + end * f1), roof=f1 == 1)
    loaf(-0.48, 0.1, 0.15, 0.05, 0.4, 0.68)                                                  # the body
    for z, x in ((0.14, 0.05), (0.23, 0.05)):
        p.lines([[(-0.45, 0.152, z), (x, 0.152, z)]], 0.32, 0.45, 0.5)
    p.prism([(-0.2, 0.1), (-0.17, 0.21), (-0.45, 0.21), (-0.47, 0.1)], 0.05, 0.3, 0.78, top=[(-0.26, 0.1), (-0.26, 0.16), (-0.39, 0.16), (-0.41, 0.1)])      # a haunch
    loaf(-0.02, 0.12, 0.14, 0.05, 0.53, 0.74, 0.8)                                               # the chest
    for y in (-0.105, 0.105):                                                                 # the paws
        p.box(0.18, 0.05, 0.2, 0.84, b=0.056, x=0.29, y=y, sheen=False, edge=False)
        p.box(0.03, 0.05, 0.18, 0.9, b=0.064, x=0.462, y=y, sheen=False, edge=False)
        p.lines([[(0.494, y + d, 0.055), (0.494, y + d, 0.12)] for d in (-0.03, 0, 0.03)], 0.45, 0.4)
    lo, mid, hi = [[(x1, -w), (x1, w), (x0, w), (x0, -w)] for x0, x1, w in ((0.0, 0.15, 0.185), (-0.01, 0.17, 0.135), (0.02, 0.14, 0.085))]
    p.prism(lo, 0.44, 0.84, 0.72, top=mid, roof=False)                                         # the nemes, wide at the shoulders
    p.prism(mid, 0.84, 1, 0.8, top=hi)
    for z in (0.5, 0.58, 0.66, 0.74, 0.81):
        f = (z - 0.44) / 0.4
        y, x = 0.186 - 0.05 * f, 0.151 + 0.02 * f
        p.lines([[(0.005, y, z), (x - 0.005, y, z)]], 0.34, 0.6, 0.8, cap="butt")
        p.lines([[(x, t * (y - 0.004), z), (x, t * 0.09, z)] for t in (-1, 1)], 0.44, 0.5, 0.8, cap="butt")
    p.box(0.025, 0.48, 0.89, 0.96, b=0.086, a1=0.018, b1=0.08, x=0.175, sheen=False, edge=False)      # the face
    p.panes("right", 0.202, [rect(-0.064, -0.018, 0.73, 0.78), rect(0.018, 0.064, 0.73, 0.78)], 0.18)
    p.panes("right", 0.202, [rect(-0.036, 0.036, 0.575, 0.6), rect(-0.014, 0.014, 0.64, 0.665)], 0.42)


def castillo(p):
    """El Castillo, Chichen Itza: nine terraces, a stairway up the middle of each side, and the temple on top."""
    n, top = 9, 0.76
    a = lambda z: 0.49 - 0.33 * z / top      # noqa: E731
    for i in range(n):
        z0, z1 = top * i / n, top * (i + 1) / n
        p.box(a(z0), z0, z1, 0.72, a1=a(z0) - 0.008, sheen=False, edge=False)
    p.lines([[(a(top * i / n) - 0.004, -a(top * i / n), top * (i + 0.5) / n), (a(top * i / n) - 0.004, a(top * i / n) - 0.004, top * (i + 0.5) / n), (-a(top * i / n), a(top * i / n) - 0.004, top * (i + 0.5) / n)] for i in range(n - 1)], 0.42, 0.4, 0.5)
    for side, tone in (("left", 0.8), ("right", 0.97)):                                      # the stairs stand out from the terraces
        out = lambda z: a(z) + 0.035      # noqa: E731
        if side == "right":
            p.face([(out(0), 0.085, 0), (out(top), 0.085, top), (a(top) - 0.02, 0.085, top), (a(0) - 0.05, 0.085, 0)], 0.42)
        else:
            p.face([(0.085, out(0), 0), (0.085, out(top), top), (0.085, a(top) - 0.02, top), (0.085, a(0) - 0.05, 0)], 0.62)
        p.face([p.on(side, out(z), u, z) for u, z in ((-0.085, 0), (0.085, 0), (0.085, top), (-0.085, top))], tone)
        p.lines([[p.on(side, out(z), -0.055, z), p.on(side, out(z), 0.055, z)] for z in steps(0, top, p.many(top, 1.6, 6))[1:-1]], 0.45, 0.4, 0.7, cap="butt")
        p.lines([[p.on(side, out(0), u, 0), p.on(side, out(top), u, top)] for u in (-0.07, 0.07)], tone - 0.12, 0.7)
    p.box(0.135, top, 0.94, 0.84, a1=0.13, sheen=False)
    p.panes("right", 0.137, [rect(-0.075, -0.03, top, 0.88), rect(-0.02, 0.02, top, 0.88), rect(0.03, 0.075, top, 0.88)], 0.12)
    p.panes("left", 0.137, [rect(-0.035, 0.035, top, 0.88)], 0.25)
    p.box(0.145, 0.94, 0.965, 0.95, sheen=False, edge=False)
    p.box(0.12, 0.965, 1, 0.84, a1=0.115, sheen=False, edge=False)


def araucaria(p):
    """An araucaria: a straight bare trunk and, up high, an umbrella of long branches in tiers, flat on top, each branch
    turning up at its end into a tuft."""
    trunk = "#8a6a4a" if not p.night else "#5a4430"
    p.cast([(0.42 * math.cos(a), 0.42 * math.sin(a), 0.8) for a in steps(0, 6.28, 12)])
    p.cast_line([(0, 0, 0), (0, 0, 0.75)], 1.8)
    p.turn([(0.07, 0), (0.048, 0.05), (0.04, 0.6), (0.03, 0.92)], trunk, roof=False, cast=False)
    tiers = ((0.56, 0.25, 5, 0.3), (0.71, 0.38, 8, 0.38), (0.85, 0.48, 12, 0.48), (0.93, 0.33, 8, 0.6), (0.98, 0.13, 4, 0.72))
    for i, (z, r, n, c) in enumerate(tiers):
        ends = sorted(((r * math.cos(2 * math.pi * k / n + i * 1.3), r * math.sin(2 * math.pi * k / n + i * 1.3)) for k in range(n)), key=lambda q: q[0] + q[1])
        for x, y in ends:
            p.lines([[(0, 0, z - 0.09), (x * 0.55, y * 0.55, z - 0.085), (x * 0.95, y * 0.95, z - 0.01)]], 0.2, 0.9)
            if z > 0.8:
                tuft(p, x * 0.62, y * 0.62, z - 0.01, 0.065, c - 0.02, 0.5)
            tuft(p, x, y, z, 0.072, c, 0.5)


def christ(p):
    """Christ the Redeemer, looking at us with his arms open: the pedestal of dark granite, the tunic with its straight
    folds, the cloak over it and across the chest, the wide sleeves, the hands, and the head a little bowed."""
    m = 1.24                                                                            # cells across for each height

    def flat(points, c, u=0.0, opacity=None):
        p.face([(*facing(u, v * m), z) for v, z in points], c, opacity)

    def fold(runs, c=0.55, width=0.5, opacity=0.8, u=0.06):
        p.lines([[(*facing(u, v * m), z) for v, z in run] for run in runs], c, width, opacity)
    stone = [(0.17 * math.cos(math.radians(22.5 + 45 * i)), 0.17 * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]
    p.prism([(x * 1.35, y * 1.35) for x, y in stone], 0, 0.025, 0.8)
    p.prism(stone, 0.025, 0.2, 0.3)
    flat([(-0.022, 0.03), (0.022, 0.03), (0.022, 0.09), (0.012, 0.115), (-0.012, 0.115), (-0.022, 0.09)], 1.0 if p.night else 0.08, 0.158)
    p.prism([(x * 1.06, y * 1.06) for x, y in stone], 0.2, 0.217, 0.9)
    p.cast([(*facing(0, v * m), z) for v, z in ((-0.08, 0.2), (0.08, 0.2), (0.1, 0.85), (-0.1, 0.85), (0, 1))])
    p.cast([(*facing(0, v * m), z) for v, z in ((-0.385, 0.83), (0.385, 0.83), (0.24, 0.745), (-0.24, 0.745), (0.1, 0.88), (-0.1, 0.88))])
    light, shade = (0.96, 0.8) if not p.night else (0.86, 0.66)
    tunic = [(-0.078, 0.22), (0.078, 0.22), (0.074, 0.5), (-0.072, 0.5)]                 # the tunic
    flat(tunic, light, 0.04)
    p.veil([p.at(*facing(0.04, v * m), z) for v, z in tunic], "cc-pale")
    fold([[(v, 0.225), (v * 0.94, 0.45)] for v in (-0.055, -0.035, -0.015, 0.005, 0.025, 0.045, 0.062)], shade - 0.14, 0.45, 0.8)
    for s in (-1, 1):                                                                     # the arms, inside their sleeves
        sleeve = [(0.05, 0.888), (0.13, 0.872), (0.29, 0.852), (0.292, 0.826), (0.262, 0.77), (0.238, 0.742), (0.16, 0.738), (0.085, 0.722), (0.06, 0.78)]
        flat([(s * v, z) for v, z in sleeve], light - (0.1 if s < 0 else 0.02), 0.03)
        flat([(s * v, z) for v, z in ((0.292, 0.826), (0.262, 0.77), (0.238, 0.742), (0.16, 0.738), (0.2, 0.775), (0.25, 0.815))], shade - (0.12 if s < 0 else 0.04), 0.03)
        fold([[(s * 0.12, 0.862), (s * 0.15, 0.80), (s * 0.13, 0.745)], [(s * 0.19, 0.852), (s * 0.215, 0.80), (s * 0.19, 0.75)]], shade - 0.12, 0.45, 0.7, 0.03)
        flat([(s * v, z) for v, z in ((0.285, 0.848), (0.315, 0.848), (0.35, 0.853), (0.385, 0.843), (0.382, 0.832), (0.34, 0.826), (0.287, 0.83))], light - (0.08 if s < 0 else 0), 0.03)
    cloak = [(-0.03, 0.9), (0.03, 0.9), (0.1, 0.875), (0.104, 0.76), (0.092, 0.68), (0.094, 0.5), (0.09, 0.392), (0.05, 0.4), (-0.02, 0.44), (-0.08, 0.47), (-0.086, 0.56), (-0.1, 0.6), (-0.096, 0.7), (-0.104, 0.76), (-0.1, 0.875)]
    flat(cloak, light, 0.06)
    p.veil([p.at(*facing(0.06, v * m), z) for v, z in cloak], "cc-pale")
    flat([(-0.098, 0.8), (-0.06, 0.745), (0.03, 0.72), (0.052, 0.735), (-0.02, 0.79), (-0.05, 0.86), (-0.09, 0.87)], light - 0.02, 0.065)      # the fold that crosses the chest
    fold([[(-0.1, 0.79), (-0.06, 0.74), (0.03, 0.716), (0.052, 0.732)], [(-0.05, 0.86), (-0.022, 0.79), (0.05, 0.735)], [(0.052, 0.86), (0.05, 0.72), (0.05, 0.42)],
          [(0.078, 0.84), (0.076, 0.6), (0.076, 0.41)], [(-0.07, 0.7), (-0.05, 0.6), (0.0, 0.47)], [(-0.04, 0.7), (-0.015, 0.58), (0.035, 0.44)]], shade - 0.14, 0.5, 0.8)
    fold([[(-0.08, 0.468), (-0.02, 0.438), (0.05, 0.398), (0.09, 0.39)]], shade - 0.28, 0.6, 0.7)
    hair = [(-0.036, 0.885), (-0.041, 0.93), (-0.037, 0.975), (-0.022, 0.996), (0, 1.0), (0.022, 0.996), (0.037, 0.975), (0.041, 0.93), (0.036, 0.885), (0, 0.872)]
    flat(hair, shade - 0.04, 0.05)
    p.veil([p.at(*facing(0.05, v * m), z) for v, z in hair], "cc-pale")
    flat([(-0.023, 0.93), (-0.024, 0.962), (0, 0.983), (0.024, 0.962), (0.023, 0.93), (0.012, 0.897), (0, 0.89), (-0.012, 0.897)], light + 0.03, 0.07)
    flat([(-0.014, 0.915), (0.014, 0.915), (0.01, 0.898), (0, 0.89), (-0.01, 0.898)], shade - 0.02, 0.08)


def arch(p):
    """The Arc de Triomphe: four massive piers, the great arch you see through, the small ones on its sides, the groups of
    figures on the piers, the frieze under a deep cornice, and the attic with its row of shields."""
    a, b = 0.24, 0.48

    def through(side, half, depth, spring, deep):
        """An arch right through: its inner wall, and beyond it the light of the other side."""
        gate = arched(-half, half, 0, spring, half * 1.0 * p.cell * 0.55 / p.h, 10)
        near = [p.at(*p.on(side, depth + 0.001, u, z)) for u, z in gate]
        p.shape(near, deep)
        floor = clip([p.at(*p.on(side, x, u, 0.004)) for x, u in ((depth, -half), (depth, half), (-depth, half), (-depth, -half))], near)
        if len(floor) > 2:
            p.shape(floor, 0.9 if not p.night else 0.6)
        wall = [p.at(*p.on(side, x, -half, z)) for x, z in ((depth, 0), (-depth, 0), (-depth, spring * 0.6), (depth, spring * 0.6))]      # its inner wall takes some light
        wall = clip(wall, near)
        if side == "right" and len(wall) > 2:
            p.shape(wall, deep + 0.14)
        p.s.append(f'<polyline points="{xy(near[1:] + near[:1])}" fill="none" stroke="{p.ink(0.95 if side == "right" else 0.75)}" stroke-width="0.7"/>')
    p.box(a + 0.015, 0, 0.035, 0.62, b=b + 0.015, sheen=False, edge=False)
    p.box(a, 0.035, 0.76, 0.76, b=b, roof=False, sheen=False)
    through("left", 0.085, b, 0.38, 0.22)
    through("right", 0.15, a, 0.585, 0.3)
    for s in (-1, 1):                                                                   # the groups of figures on the piers
        u = s * 0.3
        p.panes("right", a + 0.004, [rect(u - 0.085, u + 0.085, 0.05, 0.16)], 0.6)
        p.panes("right", a + 0.004, [[(u - 0.075, 0.16), (u + 0.075, 0.16), (u + 0.07, 0.3), (u + 0.04, 0.38), (u, 0.42), (u - 0.04, 0.38), (u - 0.07, 0.3)]], 0.62)
        p.panes("right", a + 0.006, [arched(u + d - 0.017, u + d + 0.017, 0.165, z, n=4) for d, z in ((-0.045, 0.31), (0.0, 0.41), (0.045, 0.32))], 0.96)
        p.panes("right", a + 0.004, [rect(u - 0.085, u + 0.085, 0.5, 0.6)], 0.62)
        p.panes("right", a + 0.006, [rect(u - 0.07, u + 0.07, 0.515, 0.585)], 0.92)
    p.panes("left", b + 0.004, [rect(-0.17, 0.17, 0.5, 0.6)], 0.7)
    p.lines([[(a + 0.004, -b, 0.455), (a + 0.004, -0.15, 0.455)], [(a + 0.004, 0.15, 0.455), (a + 0.004, b, 0.455), (0.085, b + 0.004, 0.455)]], 0.95, 0.7)
    p.box(a + 0.012, 0.66, 0.68, 0.92, b=b + 0.012, roof=False, sheen=False, edge=False)
    p.panes("right", a + 0.003, [rect(-b + 0.01, b - 0.01, 0.685, 0.745)], 0.58)            # the frieze
    p.lines([[(a + 0.004, u, 0.69), (a + 0.004, u, 0.742)] for u in steps(-b + 0.03, b - 0.03, 20)], 0.92, 0.45)
    p.box(a + 0.04, 0.75, 0.795, 0.95, b=b + 0.04, sheen=False, edge=False)                 # the cornice, and its shadow
    p.box(a - 0.005, 0.795, 0.965, 0.76, b=b - 0.005, sheen=False)
    p.panes("right", a, [rect(u - 0.03, u + 0.03, 0.825, 0.93) for u in steps(-b + 0.06, b - 0.06, 8)], 0.5)
    p.panes("left", b, [rect(u - 0.03, u + 0.03, 0.825, 0.93) for u in steps(-a + 0.06, a - 0.06, 3)], 0.6)
    p.box(a + 0.012, 0.965, 1, 0.92, b=b + 0.012, sheen=False, edge=False)
    p.face([(-a + 0.05, -b + 0.05, 1), (a - 0.05, -b + 0.05, 1), (a - 0.05, b - 0.05, 1), (-a + 0.05, b - 0.05, 1)], 0.78)


def pisa(p):
    """The Leaning Tower of Pisa: a tall blind arcade at its foot, six open galleries with their ring of columns, and the
    belfry, narrower, all of it leaning."""
    lean = lambda z: 0.27 * (z - 0.35)      # noqa: E731
    R, floors = 0.25, [0.16 + 0.116 * i for i in range(7)]
    p.turn([(0.34, 0), (0.34, 0.012)], 0.9, x=0, shade=False)

    def drum(r, z0, z1, c, **k):
        p.turn([(r, z0), (r, z1)], c, x=lean(z0), x1=lean(z1), **k)
    drum(R, 0.01, 0.16, 0.86)
    p.ribs(R, 0.02, 0.125, 9, 0.5, x=lean(0.02), x1=lean(0.125), width=0.8, opacity=0.8)
    for z in floors[:-1]:
        drum(R + 0.012, z - 0.004, z + 0.012, 0.97, cast=False)                            # the ledge
        drum(R * 0.9, z + 0.012, z + 0.112, 0.34, roof=False)                               # the gallery, in shade
        p.ribs(R, z + 0.014, z + 0.09, 13, 0.97, x=lean(z), x1=lean(z + 0.09), width=0.9, opacity=1)
        drum(R, z + 0.088, z + 0.112, 0.93, roof=False, cast=False)
    z = floors[-1]
    drum(R + 0.012, z - 0.004, z + 0.012, 0.97)
    drum(R * 0.72, z + 0.01, 0.985, 0.88)
    x = lean(0.9)
    for a in (0.55, 1.2, 1.9, 2.6):                                                        # the bells' arches
        w = 0.17
        q = [p.round_at(R * 0.725, a + d, z_, lean(z_)) for d, z_ in ((-w, 0.875), (w, 0.875), (w, 0.93), (w * 0.6, 0.948), (0, 0.955), (-w * 0.6, 0.948), (-w, 0.93))]
        p.shape(q, 0.2)
    drum(R * 0.78, 0.972, 0.99, 0.97, cast=False)
    p.shape(p.ring(R * 0.6, 0.99, lean(0.99)), 0.55)
    p.pole((x + 0.02, 0, 0.985), (x + 0.02, 0, 1.03), 0.3, 0.5)


def lighthouse(p):
    """The Cape Hatteras Lighthouse: an eight-sided base of red brick and granite, the black and white spiral, the gallery
    and the lantern."""
    white, black = (0.98, 0.08) if not p.night else (0.9, 0.02)
    eight = lambda r: [(r * math.cos(math.radians(22.5 + 45 * i)), r * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]      # noqa: E731
    p.prism(eight(0.29), 0, 0.03, 0.85)
    for a, b, _ in p.prism(eight(0.235), 0.03, 0.135, 0.46):
        p.lines([[(*a, 0.03), (*a, 0.135)], [(*b, 0.03), (*b, 0.135)]], 0.9, 1.0)
    p.prism(eight(0.25), 0.135, 0.155, 0.92)
    r = spline([(0.155, 0.2), (0.35, 0.165), (0.6, 0.132), (0.83, 0.108)])
    p.turn([(r(z), z) for z in steps(0.155, 0.83, 6)], white, roof=False, shade=False)
    z0, z1, turns = 0.155, 0.83, 1.05
    rise = (z1 - z0) / turns                                                             # what a stripe climbs in a whole turn
    for k in range(-3, 6):                                                               # two black stripes, two white ones
        band = []
        for up in (0, 1):
            edge = [(math.pi * (1 - i / 14), z0 + rise * (k * 0.5 + up * 0.25 + i / 28)) for i in range(15)]
            band.append(edge if not up else edge[::-1])
        pts = [(a, min(z1, max(z0, z))) for a, z in band[0] + band[1]]
        if len({z for _, z in pts}) > 1:
            p.shape([p.round_at(r(z), a, z) for a, z in pts], black)
    body = [p.round_at(r(z), 0, z) for z in steps(z0, z1, 6)] + [p.round_at(r(z), math.pi, z) for z in steps(z1, z0, 6)]
    p.veil(body, "cc-pale")
    p.turn([(0.108, 0.825), (0.165, 0.852), (0.165, 0.866)], black + 0.12, cast=False)
    p.ribs(0.16, 0.866, 0.892, 9, 0.2, width=0.4, opacity=1)
    p.hoop(0.16, 0.892, 0.2, 0.5)
    p.turn([(0.095, 0.866), (0.095, 0.885)], 0.2, cast=False)
    p.turn([(0.088, 0.885), (0.088, 0.945)], 1.0 if p.night else 0.86, cast=False, shade=not p.night)
    p.ribs(0.088, 0.885, 0.945, 4, black, width=0.5, opacity=1)
    p.turn([(0.11, 0.942), (0.095, 0.955), (0.03, 0.985), (0.012, 1)], black + 0.12, roof=False, cast=False)


def opera_house(p):
    """The Sydney Opera House, side on: on its granite podium by the water, white shells one behind another, rising to the
    tallest, that lean out to the left with glass in their mouths, and one that looks the other way; and the second hall
    behind."""
    white = 0.99 if not p.night else 0.9
    base = 0.17

    def bend(a, b, out, n=9):
        """From a to b along a curve that swells by `out`, to its left."""
        (x0, z0), (x1, z1) = a, b
        k = p.h / (0.7071 * p.k * p.cell)
        dx, dz = x1 - x0, (z1 - z0) * k
        return [(x0 + dx * t - dz * out * 4 * t * (1 - t), z0 + (dz * t + dx * out * 4 * t * (1 - t)) / k) for t in steps(0, 1, n)]

    def shell(u, dv, k, tip, foot, back, dim, s=1):
        T, F, B = [(dv + s * v * k, base + (z - base) * k) for v, z in (tip, foot, back)]
        front, ridge = bend(T, F, 0.07 * s), bend(B, T, -0.16 * s)
        mouth = bend(T, (F[0] - s * 0.075 * k, base), 0.03 * s)
        at = lambda q: [(*facing(u, v), z) for v, z in q]      # noqa: E731
        p.cast(at(ridge + front))
        p.face(at(mouth + front[::-1]), 0.24 if not p.night else 1.0)
        p.face(at(front + ridge), white - dim)
        p.veil([p.at(*q) for q in at(front + ridge)], "cc-shell" if s > 0 else "cc-shell2")
        p.lines([at([F, ridge[i]]) for i in (3, 5, 7)], 0.66 if not p.night else 0.6, 0.35, 0.8)
        p.lines([at(front)], 1.0, 0.8)
        p.lines([at(ridge)], 0.72 if not p.night else 0.95, 0.4, 0.9)
    p.prism([(0.49, -0.42), (0.49, 0.3), (0.3, 0.49), (-0.42, 0.49), (-0.49, 0.42), (-0.49, -0.49), (0.42, -0.49)], 0, 0.07, 0.6)
    p.prism([(0.43, -0.4), (0.43, 0.24), (0.24, 0.43), (-0.4, 0.43), (-0.43, 0.4), (-0.43, -0.43), (0.4, -0.43)], 0.07, base, 0.72)
    p.lines([[(0.432, -0.38, 0.125), (0.432, 0.23, 0.125)], [(0.23, 0.432, 0.125), (-0.38, 0.432, 0.125)]], 0.24 if not p.night else 1.0, 1.1, 0.9, dash="1.6 0.7", cap="butt")
    left = (((-0.2, 1.0), (0.0, base), (0.36, base)), ((-0.42, 0.74), (-0.24, base), (0.08, base)), ((-0.6, 0.5), (-0.45, base), (-0.17, base)))
    for u, dv, k, dim in ((-0.24, 0.06, 0.84, 0.14), (0.2, -0.02, 1.0, 0.0)):
        shell(u, dv, k, (-0.62, 0.62), (-0.46, base), (-0.12, base), dim + 0.03, -1)                # the one that looks back
        for q in left:
            shell(u, dv, k, *q, dim)


def taj_mahal(p):
    """The Taj Mahal: on its white plinth, with a minaret at each corner, the tomb with its cut corners and its great
    pointed arches, four small domes, and the onion dome with its finial."""
    white = 0.97 if not p.night else 0.88
    deep = 0.56 if not p.night else 1.0
    p.box(0.49, 0, 0.02, 0.8, sheen=False, edge=False)
    p.box(0.47, 0.02, 0.1, 0.9, sheen=False)
    p.panes("right", 0.472, [arched(u - 0.03, u + 0.03, 0.025, 0.08) for u in steps(-0.42, 0.42, 9)], 0.62)
    p.panes("left", 0.472, [arched(u - 0.03, u + 0.03, 0.025, 0.08) for u in steps(-0.42, 0.42, 9)], 0.66)

    def minaret(x, y):
        p.turn([(0.038, 0.1), (0.027, 0.61)], white, x=x, y=y)
        for z in (0.27, 0.44, 0.6):
            p.turn([(0.042, z), (0.042, z + 0.014)], white - 0.1, x=x, y=y, cast=False, shade=False)
        p.turn([(0.028, 0.614), (0.028, 0.655), (0.034, 0.665), (0.024, 0.69), (0.006, 0.715)], white, x=x, y=y, roof=False, cast=False)
        p.lines([[(x, y, 0.71), (x, y, 0.735)]], 0.5, 0.5)

    def kiosk(x, y):
        p.turn([(0.055, 0.45), (0.055, 0.525)], 0.6, x=x, y=y, cast=False)
        p.ribs(0.055, 0.46, 0.525, 5, white, x=x, y=y, width=0.8, opacity=1)
        p.turn([(0.074, 0.525), (0.07, 0.54), (0.068, 0.565), (0.042, 0.598), (0.006, 0.625)], white, x=x, y=y, roof=False, cast=False)
        p.lines([[(x, y, 0.62), (x, y, 0.65)]], 0.5, 0.5)

    def pointed(u0, u1, z0, z1):
        c, h = (u0 + u1) / 2, z1 - z0
        return [(u0, z0), (u1, z0), (u1, z0 + h * 0.6), ((u1 + c) / 2 + (u1 - c) * 0.12, z0 + h * 0.86), (c, z1), ((u0 + c) / 2 - (c - u0) * 0.12, z0 + h * 0.86), (u0, z0 + h * 0.6)]
    minaret(-0.42, -0.42)
    minaret(0.42, -0.42)
    minaret(-0.42, 0.42)
    a, c = 0.31, 0.095
    plan = [(a, -a + c), (a, a - c), (a - c, a), (-a + c, a), (-a, a - c), (-a, -a + c), (-a + c, -a), (a - c, -a)]
    p.prism(plan, 0.1, 0.45, white)
    for side in ("left", "right"):
        p.panes(side, a + 0.001, [rect(-0.135, 0.135, 0.1, 0.485)], white + 0.03)
        p.panes(side, a + 0.002, [rect(-0.115, 0.115, 0.1, 0.455)], 0.8)
        p.panes(side, a + 0.003, [pointed(-0.095, 0.095, 0.1, 0.425)], 0.76)
        p.panes(side, a + 0.004, [pointed(-0.05, 0.05, 0.1, 0.3)], deep if side == "right" or not p.night else 0.9)
        p.panes(side, a + 0.003, [pointed(s * 0.175 - 0.026, s * 0.175 + 0.026, z, z + 0.125) for s in (-1, 1) for z in (0.13, 0.29)], 0.64)
        p.lines([[p.on(side, a + 0.004, u, 0.46), p.on(side, a + 0.004, u, 0.52)] for u in (-0.135, 0.135)], white, 0.7)
    x0, x1 = a - c * 0.72, a - c * 0.28                                                     # the arches on the cut corner
    for z in (0.13, 0.29):
        q = pointed(0.0, 1.0, z, z + 0.125)
        p.pieces([[(x1 - (x1 - x0) * u, x0 + (x1 - x0) * u, h) for u, h in q]], 0.6)
    kiosk(-0.2, -0.2)
    kiosk(0.21, -0.2)
    kiosk(-0.2, 0.21)
    p.turn([(0.2, 0.45), (0.2, 0.53)], white - 0.05)
    p.hoop(0.202, 0.525, 0.6, 0.6)
    onion = spline([(0.53, 0.215), (0.61, 0.27), (0.7, 0.25), (0.79, 0.165), (0.85, 0.075), (0.89, 0.015)])
    p.turn([(onion(z), z) for z in steps(0.53, 0.89, 12)], white, roof=False)
    p.pole((0, 0, 0.88), (0, 0, 1), "#bf8700", 0.6)
    kiosk(0.21, 0.21)
    minaret(0.42, 0.42)


def liberty(p):
    """The Statue of Liberty, looking at us: the walls of the fort, the tall pedestal with its loggia, and she with her
    torch up, her crown of seven rays and the tablet in her arm."""
    m = 2.05
    copper, fold_ = (0.8, 0.62) if not p.night else (0.8, 0.6)
    star = [(r * math.cos(math.pi * i / 8 + 0.39), r * math.sin(math.pi * i / 8 + 0.39)) for i in range(16) for r in ((0.47, 0.37)[i % 2],)]
    p.cast([(*q, 0.06) for q in star])
    for a, b in sorted(zip(star, star[1:] + star[:1]), key=lambda e: e[0][0] + e[0][1] + e[1][0] + e[1][1]):      # the fort is a star
        nx, ny = b[1] - a[1], a[0] - b[0]
        if nx + ny > 0:
            p.face([(*a, 0), (*b, 0), (*b, 0.06), (*a, 0.06)], p.turned(0.6, max(0, min(1, math.atan2(ny, nx) / (math.pi / 2)))))
    p.face([(*q, 0.06) for q in star], 0.86)
    p.box(0.25, 0.06, 0.1, 0.8, sheen=False, edge=False)
    p.box(0.2, 0.1, 0.16, 0.7, a1=0.185, sheen=False, edge=False)
    p.box(0.165, 0.16, 0.455, 0.78, a1=0.135, sheen=False)
    r = lambda z: 0.167 - 0.03 * (z - 0.16) / 0.295      # noqa: E731
    for side in ("left", "right"):
        p.panes(side, r, [rect(-0.035, 0.035, 0.19, 0.25)], 0.3)
        p.panes(side, r, [rect(-0.09, 0.09, 0.33, 0.4)], 0.22 if not p.night else 1.0)       # the loggia
        p.lines([[p.on(side, r(0.33) + 0.004, u, 0.33), p.on(side, r(0.4) + 0.004, u, 0.4)] for u in (-0.045, 0, 0.045)], 0.9, 0.8)
        p.panes(side, r, [rect(-0.15, 0.15, 0.285, 0.3)], 0.92)
    p.box(0.165, 0.455, 0.475, 0.93, sheen=False, edge=False)
    p.box(0.125, 0.475, 0.505, 0.8, sheen=False, edge=False)

    def flat(points, c, u=0.0):
        p.face([(*facing(u, v * m), z) for v, z in points], c)
        return [p.at(*facing(u, v * m), z) for v, z in points]

    def fold(runs, c, width=0.5, opacity=0.8, u=0.05):
        p.lines([[(*facing(u, v * m), z) for v, z in run] for run in runs], c, width, opacity)
    p.cast([(*facing(0, v * m), z) for v, z in ((-0.05, 0.505), (0.05, 0.505), (0.05, 0.8), (-0.05, 0.8), (0, 0.88))])
    p.cast_line([(*facing(0, -0.03 * m), 0.82), (*facing(0, -0.062 * m), 0.97)], 1.6)
    robe = [(-0.05, 0.505), (0.052, 0.505), (0.053, 0.62), (0.05, 0.72), (0.058, 0.765), (0.052, 0.8), (0.03, 0.823), (-0.03, 0.823), (-0.048, 0.8), (-0.046, 0.72), (-0.052, 0.62)]
    q = flat(robe, copper, 0.02)
    p.veil(q, "cc-pale")
    flat([(-0.046, 0.795), (-0.022, 0.822), (-0.036, 0.87), (-0.05, 0.915), (-0.066, 0.912), (-0.06, 0.86)], copper - 0.04, 0.03)      # the arm, up, in its sleeve
    flat([(-0.064, 0.9), (-0.05, 0.9), (-0.055, 0.945), (-0.066, 0.945)], copper + 0.1, 0.03)
    fold([[(-0.036, 0.51), (-0.036, 0.63)], [(-0.02, 0.51), (-0.024, 0.66)], [(-0.004, 0.51), (-0.004, 0.62)], [(0.012, 0.51), (0.016, 0.64)], [(0.028, 0.51), (0.03, 0.68)], [(0.042, 0.51), (0.042, 0.62)]], fold_)
    fold([[(-0.046, 0.72), (-0.01, 0.66), (0.045, 0.63)], [(-0.04, 0.77), (0.0, 0.70), (0.048, 0.675)], [(-0.03, 0.81), (0.005, 0.75), (0.045, 0.725)]], fold_ - 0.04, 0.5)
    flat([(0.03, 0.715), (0.068, 0.735), (0.062, 0.8), (0.026, 0.782)], copper + 0.14, 0.07)      # the tablet
    fold([[(0.026, 0.782), (0.03, 0.715), (0.068, 0.735)]], fold_, 0.5, 0.9, 0.07)
    flat([(-0.013, 0.815), (0.013, 0.815), (0.012, 0.84), (-0.012, 0.84)], copper - 0.12, 0.03)
    q = flat([(-0.019, 0.843), (-0.014, 0.832), (0, 0.826), (0.014, 0.832), (0.019, 0.843), (0.021, 0.865), (0.012, 0.882), (-0.012, 0.882), (-0.021, 0.865)], copper + 0.08, 0.05)
    p.veil(q, "cc-pale")
    rays = [math.radians(a) for a in (12, 38, 64, 90, 116, 142, 168)]
    fold([[(0.018 * math.cos(a), 0.868 + 0.012 * math.sin(a)), (0.05 * math.cos(a), 0.868 + 0.047 * math.sin(a))] for a in rays], copper + 0.1, 0.7, 1, 0.05)
    fold([[(-0.023, 0.868), (-0.012, 0.879), (0.012, 0.879), (0.023, 0.868)]], copper + 0.16, 0.9, 1, 0.06)
    x, y = facing(0.03, -0.061 * m)
    p.turn([(0.012, 0.935), (0.032, 0.952), (0.034, 0.958)], copper + 0.05, x=x, y=y, cast=False)
    p.turn([(0.02, 0.958), (0.03, 0.97), (0.018, 0.988), (0.004, 1.0)], "#ffd45e" if not p.t.get("mono") else 1.0, x=x, y=y, roof=False, cast=False, shade=False)


def big_ben(p):
    """Big Ben: the shaft of stone ribs, the four dials under their gilded frames, the belfry, and the steep iron roof
    with its lantern and its spire."""
    a = 0.185
    stone, iron, gold = 0.72, 0.24, "#d9a520" if not p.t.get("mono") else 0.94
    p.box(a + 0.03, 0, 0.03, 0.5, sheen=False, edge=False)
    p.box(a + 0.012, 0.03, 0.075, 0.62, sheen=False, edge=False)
    p.box(a, 0.075, 0.51, stone)
    for side in ("left", "right"):                                                        # ribs, windows between them, and bands
        p.panes(side, a + 0.001, [rect(u - 0.017, u + 0.017, z0, z1) for u in (-0.099, -0.033, 0.033, 0.099) for z0, z1 in ((0.095, 0.17), (0.19, 0.27), (0.29, 0.37), (0.39, 0.47))], 0.4 if not p.night else 0.95)
        p.lines([[p.on(side, a + 0.003, u, 0.08), p.on(side, a + 0.003, u, 0.505)] for u in (-0.166, -0.133, -0.066, 0, 0.066, 0.133, 0.166)], 0.9 if side == "right" else 0.7, 0.5, 0.9)
        p.lines([[p.on(side, a + 0.004, -a, z), p.on(side, a + 0.004, a, z)] for z in (0.18, 0.28, 0.38, 0.485)], 0.95 if side == "right" else 0.76, 0.7)
    p.box(a + 0.018, 0.505, 0.52, 0.92, sheen=False, edge=False)
    p.box(a + 0.012, 0.52, 0.645, 0.8, sheen=False)
    for side in ("left", "right"):                                                        # the dials
        R = a + 0.014
        ring = lambda f, n=24, side=side: [p.on(side, R + 0.002, 0.165 * f * math.cos(2 * math.pi * i / n), 0.583 + 0.165 * f * 0.47 * p.k * p.cell * 1.18 / p.h * math.sin(2 * math.pi * i / n) * 1.0) for i in range(n)]      # noqa: E731,B023
        p.panes(side, R, [rect(-0.178, 0.178, 0.528, 0.638)], gold if side == "right" else 0.7)
        p.face(ring(1.0), 0.14)
        p.face(ring(0.86), 1.0)
        p.lines([ring(0.6) + ring(0.6)[:1]], 0.55, 0.35, 0.8)
        k = 0.165 * 0.47 * p.k * p.cell * 1.18 / p.h
        p.lines([[p.on(side, R + 0.004, 0, 0.583), p.on(side, R + 0.004, 0.02, 0.583 + k * 0.74)], [p.on(side, R + 0.004, 0, 0.583), p.on(side, R + 0.004, -0.075, 0.583 + k * 0.2)]], 0.05, 0.8)
    p.box(a + 0.025, 0.645, 0.66, 0.95, sheen=False, edge=False)
    p.box(a - 0.005, 0.66, 0.7, 0.72, sheen=False)
    for side in ("left", "right"):                                                        # the belfry
        p.panes(side, a - 0.003, [arched(u - 0.014, u + 0.014, 0.664, 0.696) for u in steps(-0.15, 0.15, 6)], 0.1 if not p.night else 1.0)
    for x, y in ((-a, a), (a, -a), (a, a)):
        p.lines([[(x, y, 0.64), (x, y, 0.735)]], 0.95, 0.9)
    p.box(a + 0.012, 0.7, 0.71, 0.9, sheen=False, edge=False)
    p.box(a, 0.71, 0.815, iron, a1=0.095, sheen=False)
    f = lambda z: a - (a - 0.095) * (z - 0.71) / 0.105      # noqa: E731
    for side in ("left", "right"):
        p.panes(side, lambda z: f(z) + 0.004, [[(u - 0.013, z), (u + 0.013, z), (u, z + 0.022)] for z, us in ((0.73, (-0.09, 0, 0.09)), (0.765, (-0.05, 0.05))) for u in us], gold if side == "right" else 0.7)
    p.box(0.105, 0.815, 0.823, gold if p.t.get("mono") else 0.9, sheen=False, edge=False)
    p.box(0.085, 0.823, 0.865, 0.2, sheen=False, edge=False)
    for side in ("left", "right"):
        p.panes(side, 0.087, [arched(u - 0.014, u + 0.014, 0.826, 0.86) for u in (-0.05, 0, 0.05)], 0.95)
    p.box(0.1, 0.865, 0.873, 0.9, sheen=False, edge=False)
    p.box(0.09, 0.873, 0.975, iron, a1=0.008, sheen=False, roof=False)
    p.pole((0, 0, 0.97), (0, 0, 1), 0.7, 0.6)


def saturn_v(p):
    """A Saturn V on its pad, by the red tower that served it: the first stage with its fins and its black panels, the
    second and the third, the module, and the escape rocket on top."""
    white, black = (0.98, 0.08) if not p.night else (0.9, 0.02)
    p.box(0.48, 0, 0.05, 0.62, b=0.4, sheen=False)
    p.box(0.44, 0.05, 0.062, 0.78, b=0.36, sheen=False, edge=False)
    p.panes("right", 0.481, [rect(-0.12, 0.12, 0, 0.04)], 0.12)
    red = "#b5402e" if not p.t.get("mono") else (0.36 if not p.night else 0.52)
    X, Y, w, top = -0.2, 0.16, 0.085, 0.93                                                  # the tower
    zs = steps(0.062, top, 15)
    p.cast([(X + i * w, Y + j * w, z) for z in (0.06, top) for i in (-1, 1) for j in (-1, 1)])
    p.face([(X + w, Y - w, 0.062), (X + w, Y + w, 0.062), (X + w, Y + w, top), (X + w, Y - w, top)], red, 0.55)
    p.face([(X - w, Y + w, 0.062), (X + w, Y + w, 0.062), (X + w, Y + w, top), (X - w, Y + w, top)], p.turned(red, 1), 0.65)
    posts = [((X + i * w, Y + j * w, 0.062), (X + i * w, Y + j * w, top)) for i, j in ((1, -1), (1, 1), (-1, 1))]
    p.lines(posts, red, 1.0)
    p.lines([[(X + w, Y - w, z), (X + w, Y + w, z), (X - w, Y + w, z)] for z in zs], red, 0.6)
    p.lines([[(X + w, Y - w, a), (X + w, Y + w, b)] for a, b in zip(zs, zs[1:])] + [[(X - w, Y + w, b), (X + w, Y + w, a)] for a, b in zip(zs, zs[1:])], red, 0.45)
    p.lines([[(X, Y, top), (X, Y, 0.985)], [(X - 0.1, Y + 0.1, 0.955), (X + 0.2, Y - 0.16, 0.965)], [(X, Y, 0.985), (X + 0.2, Y - 0.16, 0.965)]], red, 0.8)      # its crane
    r = 0.135
    for z in (0.2, 0.42, 0.56, 0.7, 0.82):
        p.lines([[(X + w, Y - w, z), (0.0 - r * 0.6, r * 0.2, z)]], red, 1.4, cap="butt")
    for a in (0.0, 1.57, 3.14):                                                            # the engines, then the fins
        x, y = p.round_at(r * 0.62, a, 0.075)
        p.s.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{r * 0.3 * p.k * p.cell:.1f}" ry="{r * 0.2 * p.k * p.cell:.1f}" fill="{p.ink(0.2)}"/>')
    for s in (-1, 1):
        x0, y0 = facing(0, s * r * 0.9)
        x1, y1 = facing(0, s * r * 1.75)
        p.face([(x0, y0, 0.15), (x1, y1, 0.085), (x1, y1, 0.07), (x0, y0, 0.08)], 0.86 if s > 0 else 0.6)

    def patch(a0, a1, z0, z1, rad=r):
        q = [p.round_at(rad * 1.005, a, z0) for a in steps(a0, a1, 5)] + [p.round_at(rad * 1.005, a, z1) for a in steps(a1, a0, 5)]
        p.shape(q, black)
    p.turn([(r * 1.12, 0.08), (r, 0.115), (r, 0.415)], white, roof=False)
    for i in range(4):                                                                     # the black panels
        patch(math.pi * i / 4 + 0.05, math.pi * (i + 1) / 4 - 0.05, *((0.085, 0.16) if i % 2 else (0.2, 0.25)))
        if i % 2 == 0:
            patch(math.pi * i / 4 + 0.05, math.pi * (i + 1) / 4 - 0.05, 0.335, 0.4)
    p.lines([[(*facing(r, -0.0), 0.31), (*facing(r, 0.0), 0.26)]], 0.45, 1.0)
    patch(0, math.pi, 0.4, 0.425)
    p.turn([(r, 0.425), (r, 0.625)], white, roof=False, cast=False)
    patch(0, math.pi, 0.455, 0.468)
    patch(0, math.pi, 0.615, 0.628)
    p.turn([(r, 0.628), (r * 0.67, 0.685)], white - 0.08, roof=False, cast=False)
    p.turn([(r * 0.67, 0.685), (r * 0.67, 0.79)], white, roof=False, cast=False)
    patch(0.4, 1.4, 0.71, 0.76, r * 0.67)
    patch(0, math.pi, 0.785, 0.797, r * 0.67)
    p.turn([(r * 0.67, 0.797), (r * 0.4, 0.855)], white - 0.04, roof=False, cast=False)
    p.turn([(r * 0.4, 0.855), (r * 0.4, 0.895)], 0.74, roof=False, cast=False)
    p.turn([(r * 0.4, 0.895), (r * 0.1, 0.928)], white, roof=False, cast=False)
    p.lines([[(0, 0, 0.925), (0, 0, 0.95)]], 0.3, 0.5)
    p.turn([(r * 0.12, 0.945), (r * 0.12, 0.98), (0.002, 1)], white, roof=False, cast=False)


def redwood(p):
    """Hyperion, a coast redwood: a straight reddish trunk, bare for a third of its height, and a narrow crown of short
    branches up to the tip."""
    bark = "#8f4f30" if not p.night else "#6b3a24"
    p.cast([(0.19 * math.cos(a), 0.19 * math.sin(a), z) for z in (0.36, 0.6) for a in steps(0, 6.28, 8)] + [(0, 0, 1)])
    p.cast_line([(0, 0, 0), (0, 0, 0.5)], 2.6)
    for x, y in ((-0.3, 0.1), (0.12, -0.32), (0.3, 0.16), (-0.02, 0.34)):                     # ferns at its foot
        tuft(p, x, y, 0.012, 0.07, 0.5)
    p.turn([(0.12, 0), (0.078, 0.03), (0.066, 0.2), (0.045, 0.6), (0.012, 0.97)], bark, roof=False, cast=False)
    p.ribs(0.08, 0.02, 0.4, 4, 0.16, r1=0.055, width=0.5, opacity=0.6)
    r = spline([(0.3, 0.13), (0.42, 0.21), (0.6, 0.185), (0.8, 0.115), (0.97, 0.02)])
    n = 15
    for i in range(n):
        z = 0.31 + 0.66 * (i / (n - 1)) ** 0.95
        k = 6 if i < 11 else 4
        for x, y in sorted(((r(z) * math.cos(2 * math.pi * j / k + i * 0.9), r(z) * math.sin(2 * math.pi * j / k + i * 0.9)) for j in range(k)), key=lambda q: q[0] + q[1]):
            if x + y < -r(z) * 0.5 and i % 2:
                continue
            f = 0.8 + 0.45 * ((i * 7 + round(x * 900)) % 5) / 4
            tuft(p, x * (0.75 + 0.3 * f), y * (0.75 + 0.3 * f), z - 0.006 * f, (0.035 + r(z) * 0.2) * f, 0.34 + 0.2 * i / n + (0.07 if x > y else -0.03), 0.5)
    tuft(p, 0, 0, 0.982, 0.035, 0.64, 1.3)


def entel(p):
    """The Torre Entel, Santiago: a shaft of bare concrete, the stack of round platforms full of dishes, and the lattice
    mast on top."""
    p.box(0.47, 0, 0.03, 0.8, sheen=False)
    p.box(0.33, 0.03, 0.075, 0.56, sheen=False)
    p.windows(0.33, 0.035, 0.07, 1, 8, wide=0.7, tall=0.6)
    p.turn([(0.135, 0.075), (0.125, 0.62)], 0.8, roof=False)
    p.ribs(0.13, 0.08, 0.61, 5, 0.5, r1=0.125, width=0.5, opacity=0.6)
    p.lines([[(*facing(0.13, 0), z), (*facing(0.13, 0), z + 0.02)] for z in steps(0.12, 0.55, 8)], 0.2, 0.9)
    p.turn([(0.125, 0.585), (0.2, 0.615)], 0.4, roof=False, cast=False)
    rings = ((0.215, 0.615, 0.65), (0.2, 0.665, 0.695), (0.215, 0.712, 0.742), (0.2, 0.758, 0.788), (0.185, 0.804, 0.83))
    for i, (r, z0, z1) in enumerate(rings):
        p.turn([(r * 0.7, z0 - 0.02), (r * 0.7, z0)], 0.2, roof=False, cast=False)
        p.turn([(r, z0), (r, z1)], 0.5 if i else 0.36, cast=i == 0)
        p.hoop(r, z0, 0.9, 0.7)
        p.hoop(r, z1, 0.97, 0.8)
        for j in range(4 if i else 0):                                                       # the dishes
            x, y = p.round_at(r * 1.02, 0.55 + j * 0.68 + (i % 2) * 0.25, (z0 + z1) / 2)
            q = 0.052 * p.k * p.cell
            p.s.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{q * 0.8:.1f}" ry="{q:.1f}" fill="{p.ink(0.97)}"/><ellipse cx="{x + q * 0.2:.1f}" cy="{y + q * 0.1:.1f}" rx="{q * 0.4:.1f}" ry="{q * 0.55:.1f}" fill="{p.ink(0.72)}"/>')
    if p.night:
        p.ribs(0.217, 0.622, 0.643, 9, 1.0, width=1.2, opacity=0.95)
    p.turn([(0.1, 0.83), (0.09, 0.855)], 0.6, cast=False)
    a = lambda z: 0.055 - 0.03 * (z - 0.855) / 0.085      # noqa: E731
    zs = steps(0.855, 0.94, 5)
    p.lines([[(i * a(z), j * a(z), z) for z in (zs[0], zs[-1])] for i, j in ((1, 1), (1, -1), (-1, 1))]
            + [[(a(u), -a(u), u), (a(v), a(v), v), (-a(v), a(v), v)] for u, v in zip(zs, zs[1:])] + [[(-a(u), a(u), u), (a(v), a(v), v)] for u, v in zip(zs, zs[1:])], 0.34 if not p.night else 0.8, 0.6)
    p.pole((0, 0, 0.93), (0, 0, 1), 0.34 if not p.night else 0.9, 0.9)


def london_eye(p):
    """The London Eye: a wheel of white steel held by one side only, with its cables, its thirty-two capsules round the
    rim, and the two legs that lean in from the bank."""
    hub, R, V, n = 0.525, 0.45, 0.66, 32
    steel = 0.97 if not p.night else 0.8

    def at(f, i, u=0.0):
        a = 2 * math.pi * i / n
        return (*facing(u, V * f * math.cos(a)), hub + R * f * math.sin(a))

    def ring(f, u, c, width):
        p.lines([[at(f, i / 2, u) for i in range(2 * n + 1)]], c, width)
    p.box(0.47, 0, 0.022, 0.72, b=0.3, sheen=False)
    p.cast_line([at(1, i) for i in range(n + 1)], 1.6)
    p.lines([[(*facing(0.42, s * 0.2), 0.02), (*facing(0.05, 0), hub)] for s in (-0.6, 0.6)], 0.5, 0.35, 0.7)
    ring(0.96, -0.09, 0.4, 1.0)                                                              # the far side of the rim
    ring(1.0, -0.05, 0.52, 0.8)
    p.lines([[at(0.05, i * 2 + 4, 0.03), at(0.955, i * 2, 0)] for i in range(n // 2)] + [[at(0.05, i * 2 - 4, 0.03), at(0.955, i * 2 + 1, 0)] for i in range(n // 2)], 0.5 if not p.night else 0.7, 0.3, 0.75)
    p.lines([[at(1.0, i, -0.02), at(0.93, i + 0.5, 0.03)] for i in range(n)] + [[at(0.93, i + 0.5, 0.03), at(1.0, i + 1, -0.02)] for i in range(n)], 0.7, 0.45)
    ring(0.93, 0.03, steel, 1.0)
    ring(1.0, 0.0, 0.62 if not p.night else 0.95, 1.5)
    ring(1.0, 0.0, steel, 0.8)
    for i in range(n):
        x, y = p.at(*at(1.055, i))
        q = 0.036 * p.k * p.cell
        p.s.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{q:.1f}" ry="{q * 0.85:.1f}" fill="{p.ink(0.42 if not p.night else 1.0)}"/><ellipse cx="{x + q * 0.2:.1f}" cy="{y - q * 0.25:.1f}" rx="{q * 0.55:.1f}" ry="{q * 0.4:.1f}" fill="{p.ink(0.92)}"/>')
    for s in (-1, 1):
        foot, top = (*facing(0.44, s * 0.23), 0.012), (*facing(0.08, 0), hub)
        p.cast_line([foot, top], 2)
        p.lines([[foot, top]], 0.34 if not p.night else 0.45, 2.6)
        p.lines([[foot, top]], steel - (0.0 if s > 0 else 0.12), 1.7)
    p.lines([[(*facing(0.3, -0.12), hub * 0.5), (*facing(0.3, 0.12), hub * 0.5)]], steel, 1.0)
    x, y = p.at(*facing(0.08, 0), hub)
    q = 0.075 * p.k * p.cell
    p.s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{q:.1f}" fill="{p.ink(0.34)}"/><circle cx="{x + q * 0.15:.1f}" cy="{y - q * 0.15:.1f}" r="{q * 0.6:.1f}" fill="{p.ink(0.95)}"/>')


def cologne(p):
    """Cologne Cathedral: its two towers of dark stone, square below, eight-sided above, each with an openwork spire full of
    crockets; the great window and the doors between them, and behind, the long nave with its buttresses and its steep roof."""
    stone = 0.46 if not p.night else 0.5
    p.box(0.49, 0, 0.018, 0.82, b=0.36, sheen=False)
    p.box(0.3, 0.018, 0.17, stone, b=0.27, x=-0.17, sheen=False, edge=False)                  # the aisles
    p.box(0.3, 0.17, 0.285, stone, b=0.12, x=-0.17, sheen=False, edge=False)                   # the nave, and its roof
    p.panes("left", 0.271, [arched(x - 0.02, x + 0.02, 0.04, 0.14) for x in steps(-0.42, 0.02, 6)], 0.16 if not p.night else 1.0)
    p.panes("left", 0.121, [arched(x - 0.02, x + 0.02, 0.185, 0.27) for x in steps(-0.42, 0.02, 6)], 0.16 if not p.night else 1.0)
    p.face([(-0.47, 0.125, 0.285), (0.13, 0.125, 0.285), (0.13, 0, 0.4), (-0.47, 0, 0.4)], 0.62)
    p.lines([[(x, 0.29, 0.02), (x, 0.29, 0.19), (x, 0.13, 0.26)] for x in steps(-0.46, 0.06, 7)], 0.66, 0.9)
    p.lines([[(x, 0.29, 0.18), (x, 0.29, 0.23)] for x in steps(-0.46, 0.06, 7)], 0.8, 0.6)
    p.turn([(0.035, 0.36), (0.03, 0.44), (0.004, 0.62)], stone, x=-0.22, roof=False)
    p.box(0.1, 0.018, 0.33, stone + 0.04, b=0.1, x=0.27, sheen=False, edge=False)              # between the towers: doors, window, gable
    p.panes("right", 0.372, [[(-0.075, 0.018), (0.075, 0.018), (0.075, 0.075), (0, 0.13), (-0.075, 0.075)]], 0.14 if not p.night else 1.0)
    p.panes("right", 0.372, [arched(-0.06, 0.06, 0.15, 0.29, 0.06)], 0.14 if not p.night else 1.0)
    p.lines([[(0.374, u, 0.15), (0.374, u, 0.27)] for u in (-0.03, 0, 0.03)], 0.8, 0.5)
    p.face([(0.37, -0.1, 0.33), (0.37, 0.1, 0.33), (0.37, 0, 0.43)], stone + 0.12)

    def tower(y):
        x, a = 0.245, 0.135
        z0 = 0.018
        for i, (z1, s) in enumerate(((0.14, 0), (0.3, 0.008), (0.45, 0.016))):
            r = a - s
            p.box(r, z0, z1, stone + 0.03, x=x, y=y, sheen=False, edge=False)
            for side, c in (("left", y), ("right", y)):
                mid = x if side == "left" else y
                out = (y if side == "left" else x) + r + 0.002
                p.panes(side, out, [arched(mid + d - 0.034, mid + d + 0.034, z0 + (0.02 if i else 0.0), z1 - 0.025, 0.05) for d in (-0.055, 0.055)], 0.14 if not p.night or (i + len(side)) % 2 else 1.0)
                p.lines([[p.on(side, out + 0.002, mid + d, z0 + 0.02), p.on(side, out + 0.002, mid + d, z1 - 0.03)] for d in (-0.055, 0.055)], 0.75, 0.4)
                p.lines([[p.on(side, out + 0.01, mid + d, z0), p.on(side, out + 0.006, mid + d, z1)] for d in (-r, 0, r)], 0.78 if side == "right" else 0.6, 1.0, cap="butt")
                p.lines([[p.on(side, out + 0.006, mid - r, z1), p.on(side, out + 0.006, mid + r, z1)]], 0.9 if side == "right" else 0.7, 0.7)
            z0 = z1
        for i, j in ((-1, 1), (1, -1), (1, 1)):                                                 # pinnacles, where it turns eight-sided
            p.turn([(0.03, 0.43), (0.026, 0.5), (0.002, 0.6)], stone + 0.12, x=x + i * 0.1, y=y + j * 0.1, roof=False, cast=False)
        eight = lambda r: [(x + r * math.cos(math.radians(22.5 + 45 * i)), y + r * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]      # noqa: E731
        for q0, q1, left in p.prism(eight(0.105), 0.45, 0.615, stone + 0.03, top=eight(0.095)):
            m0, m1 = [(q0[k] * 0.72 + q1[k] * 0.28, q0[k] * 0.28 + q1[k] * 0.72) for k in (0, 1)]
            p.pieces([[(m0[0], m1[0], 0.47), (m0[1], m1[1], 0.47), (m0[1], m1[1], 0.565), ((m0[0] + m0[1]) / 2, (m1[0] + m1[1]) / 2, 0.59), (m0[0], m1[0], 0.565)]], 0.14 if not p.night else 1.0)
        for i, a_ in enumerate((0, 45, 90, 135, 315)):
            cx, cy = x + 0.1 * math.cos(math.radians(a_ - 0)), y + 0.1 * math.sin(math.radians(a_ - 0))
            if cx + cy > x + y - 0.02:
                p.lines([[(cx, cy, 0.6), (cx, cy, 0.66)]], 0.8, 0.8)
        p.prism(eight(0.092), 0.615, 0.99, stone, top=eight(0.004), roof=False)
        edges = [eight(1)[i] for i in (7, 0, 1, 2)]
        out = []
        for ex, ey in edges:
            ux, uy = ex - x, ey - y
            p.lines([[(x + ux * 0.092, y + uy * 0.092, 0.615), (x, y, 0.99)]], 0.82, 0.5)
            out += [(x + ux * 0.096 * (1 - f), y + uy * 0.096 * (1 - f), 0.615 + 0.375 * f) for f in steps(0.05, 0.9, 9)]
        p.lines([(q, q) for q in out], 0.88, 0.9)
        p.lines([[(x, y, 0.98), (x, y, 1.0)], [(x + 0.012, y - 0.012, 0.99), (x - 0.012, y + 0.012, 0.99)]], 0.7, 0.7)
    tower(-0.2)
    tower(0.2)


def obelisk(p):
    """The Washington Monument: marble in two shades, a sharp little pyramid with its windows, and the ring of flags."""
    p.turn([(0.62, 0), (0.6, 0.008)], 0.66, shade=False, cast=False)
    p.turn([(0.44, 0.008), (0.44, 0.014)], 0.88, shade=False, cast=False)
    white = 0.98 if not p.night else 0.9
    posts = [(0.4 * math.cos(2 * math.pi * i / 16), 0.4 * math.sin(2 * math.pi * i / 16)) for i in range(16)]

    def flag(x, y):
        p.lines([[(x, y, 0.014), (x, y, 0.105)]], 0.42 if not p.night else 0.8, 0.45)
        p.face([(x, y, 0.105), (*(x + 0.05, y - 0.05), 0.1), (*(x + 0.05, y - 0.05), 0.075), (x, y, 0.08)], 0.5 if not p.night else 0.95)
    for x, y in posts:
        if x + y < 0:
            flag(x, y)
    p.box(0.135, 0.014, 0.3, white, a1=0.122, sheen=False)
    p.box(0.122, 0.3, 0.91, white - 0.08, a1=0.092, sheen=False)
    a = lambda z: 0.135 - 0.043 * (z - 0.014) / 0.896      # noqa: E731
    p.lines([[(a(z), -a(z), z), (a(z), a(z), z), (-a(z), a(z), z)] for z in steps(0.06, 0.88, 16)], 0.6, 0.3, 0.4, cap="butt")
    p.box(0.092, 0.91, 0.998, white, a1=0.003, sheen=False, roof=False)
    for side in ("left", "right"):
        p.panes(side, lambda z: 0.094 - 1.01 * (z - 0.91), [rect(s * 0.03 - 0.012, s * 0.03 + 0.012, 0.922, 0.93) for s in (-1, 1)], 0.1)
    p.lines([[(0, 0, 0.99), (0, 0, 1)]], 0.4, 0.6)
    for x, y in posts:
        if x + y >= 0:
            flag(x, y)


def space_needle(p):
    """The Space Needle: three pairs of white legs that pinch at the waist and open again, the lift shaft between them, and
    the flying saucer with its spire."""
    white = 0.98 if not p.night else 0.86
    r = spline([(0, 0.27), (0.2, 0.17), (0.45, 0.085), (0.6, 0.062), (0.75, 0.085), (0.835, 0.15)])
    zs = steps(0, 0.835, 14)
    p.turn([(0.36, 0), (0.36, 0.014)], 0.8, shade=False, cast=False)
    p.cast_line([(0, 0, 0), (0, 0, 0.82)], 3)
    p.cast([(0.3 * math.cos(a), 0.3 * math.sin(a), 0.86) for a in steps(0, 6.28, 12)])

    def leg(a, tone):
        for d in (-1, 1):
            w = lambda z, d=d: a + d * (0.13 + 0.12 * (1 - z)) * min(1, 0.16 / (r(z) + 0.05))      # noqa: E731
            run = [(r(z) * math.cos(w(z)), r(z) * math.sin(w(z)), z) for z in zs]
            p.lines([run], tone - 0.3, 2.3, cap="butt")
            p.lines([run], tone, 1.5, cap="butt")
        p.lines([[(r(z) * math.cos(a + d * 0.2), r(z) * math.sin(a + d * 0.2), z) for d in (-1, 1)] for z in steps(0.06, 0.4, 5)], tone - 0.1, 0.6)
    leg(math.radians(225), white - 0.22)
    p.turn([(0.05, 0), (0.042, 0.84)], 0.42, roof=False, cast=False)
    p.turn([(0.15, 0.155), (0.165, 0.165), (0.165, 0.185), (0.15, 0.192)], 0.9, cast=False)      # the banquet floor, low down
    p.hoop(0.166, 0.175, 0.25 if not p.night else 1.0, 0.9)
    leg(math.radians(345), white)
    leg(math.radians(105), white - 0.1)
    p.turn([(0.1, 0.8), (0.17, 0.835), (0.3, 0.856)], 0.6, roof=False, cast=False)
    p.ribs(0.17, 0.835, 0.856, 15, 0.95, r1=0.3, width=0.5, opacity=0.9)
    p.turn([(0.305, 0.856), (0.31, 0.862), (0.29, 0.868)], white, cast=False)
    p.turn([(0.22, 0.868), (0.215, 0.888)], 0.24 if not p.night else 1.0, cast=False, shade=not p.night)
    p.ribs(0.22, 0.868, 0.888, 9, white, width=0.5, opacity=1)
    p.turn([(0.25, 0.888), (0.235, 0.895), (0.1, 0.905), (0.06, 0.912), (0.045, 0.935)], white, cast=False)
    p.turn([(0.032, 0.935), (0.012, 0.965)], 0.7, roof=False, cast=False)
    p.pole((0, 0, 0.96), (0, 0, 1), 0.4 if not p.night else 0.95, 0.7)


def turning_torso(p):
    """The Turning Torso, Malmö: nine white cubes, each one twisted, that make a quarter of a turn between the ground and the
    top, with a dark floor between one and the next, and the steel spine that climbs along one edge."""
    white = 0.98 if not p.night else 0.8
    s, n, z0, z1 = 0.215, 9, 0.02, 0.985
    tall = (z1 - z0) / n
    five = [(-0.95 * s, -s), (0.75 * s, -s), (1.28 * s, 0), (0.75 * s, s), (-0.95 * s, s)]

    def turned(z, k=1.0):
        a = math.radians(-28 + 90 * (z - z0) / (z1 - z0))
        return [(k * (u * math.cos(a) - v * math.sin(a)), k * (u * math.sin(a) + v * math.cos(a))) for u, v in five]
    p.turn([(0.44, 0), (0.44, 0.01)], 0.7, shade=False, cast=False)
    for i in range(n):
        a, b = z0 + tall * i, z0 + tall * (i + 1)
        if i:
            p.prism(turned(a, 0.84), a - 0.012, a + 0.002, 0.14, roof=False)
        lo, hi = turned(a), turned(b - 0.012)
        seen = p.prism(lo, a, b - 0.012, white, top=hi)
        for q0, q1, left in seen:
            k = lo.index(q0)
            t0, t1 = hi[k], hi[(k + 1) % 5]
            wall = lambda u, f: tuple(q0[c] + (q1[c] - q0[c]) * u + ((t0[c] + (t1[c] - t0[c]) * u) - (q0[c] + (q1[c] - q0[c]) * u)) * f for c in (0, 1)) + (a + (b - 0.012 - a) * f,)      # noqa: E731,B023
            long = math.hypot(q1[0] - q0[0], q1[1] - q0[1]) > s * 1.5
            cols = 6 if long else 3
            dark, lit = [], []
            for f in range(5):
                for c in range(cols):
                    f0, f1, u0, u1 = (f + 0.3) / 5, (f + 0.78) / 5, (c + 0.18) / cols, (c + 0.82) / cols
                    (lit if p.night and (f * 5 + c * 3 + i * 7 + k) % 7 < 3 else dark).append([wall(u0, f0), wall(u1, f0), wall(u1, f1), wall(u0, f1)])
            p.pieces(dark, 0.44 - 0.12 * max(0, left) if not p.night else 0.26, 0.9)
            p.pieces(lit, 1.0, 0.95)

    def spine(z):
        """The steel spine, a little off the pointed edge."""
        x, y = turned(z)[2]
        return (x * 1.25, y * 1.25, z)
    rail = [spine(z) for z in steps(z0, z1, 18)]
    p.lines([rail], 0.3 if not p.night else 0.95, 1.5)
    p.lines([rail], 0.99, 0.8)
    ties = []
    for i in range(n):
        a, b = z0 + tall * i, z0 + tall * (i + 1) - 0.012
        x = spine((a + b) / 2)
        for z, k in ((a, 3), (b, 3), (a, 1), (b, 1)):
            q = turned(z)[k]
            c = turned(z)[2]
            ties.append([x, ((q[0] * 0.45 + c[0] * 0.55), (q[1] * 0.45 + c[1] * 0.55), z)])
    p.lines(ties, 0.99, 0.6)


def woolworth(p):
    """The Woolworth Building: a broad block of pale terracotta, and rising flush with its front a Gothic tower that steps
    in as it climbs, with pinnacles at every corner, and the green copper roof with its lantern."""
    stone, glass = 0.94 if not p.night else 0.62, 0.36

    def ribbed(a, z0, z1, n, x=0, y=0, b=None, tone=None, rows=0):
        """A block with its piers running all the way up, and columns of windows between them."""
        b = a if b is None else b
        p.box(a, z0, z1, tone or stone, b=b, x=x, y=y, sheen=False, edge=False)
        for side, half, out, mid in (("left", a, y + b, x), ("right", b, x + a, y)):
            m = max(2, round(n * half / a)) if side == "right" else n
            cols = [mid + half * (2 * (k + 0.5) / m - 1) for k in range(m)]
            w = half / m * 0.52
            p.panes(side, out + 0.002, [rect(u - w, u + w, z0 + 0.012, z1 - 0.012) for u in cols], glass if not p.night else 0.24)
            r = rows or p.many(z1 - z0, 4.2, 1)
            zs = steps(z0 + 0.012, z1 - 0.012, r)
            if p.night:
                p.pieces([[p.on(side, out + 0.003, v, z) for v, z in rect(u - w, u + w, za + (zb - za) * 0.2, zb - (zb - za) * 0.2)] for i, (za, zb) in enumerate(zip(zs, zs[1:])) for k, u in enumerate(cols) if (i * 7 + k * 5 + i * k) % 9 < 5], 1.0, 0.95 if side == "right" else 0.7)
            else:
                p.lines([[p.on(side, out + 0.003, mid - half, z), p.on(side, out + 0.003, mid + half, z)] for z in zs[1:-1]], 0.8 if side == "right" else 0.66, 0.45, 0.8, cap="butt")
        p.lines([[(x + a, y - b, z1), (x + a, y + b, z1), (x - a, y + b, z1)]], 1.0, 0.8)

    def spikes(a, z, up, x=0, y=0, r=0.022):
        for i, j in ((1, -1), (-1, 1), (1, 1)):
            p.turn([(r, z - 0.02), (r, z + up * 0.5), (0.002, z + up)], stone, x=x + i * a, y=y + j * a, roof=False, cast=False)
    p.box(0.48, 0, 0.012, 0.8, sheen=False, edge=False)
    ribbed(0.4, 0.012, 0.49, 7, x=-0.03, b=0.43)
    p.panes("right", 0.373, [arched(-0.06, 0.06, 0.012, 0.07)], 0.12 if not p.night else 1.0)
    p.box(0.41, 0.49, 0.503, 0.98, b=0.44, x=-0.03, sheen=False, edge=False)
    x = 0.17
    ribbed(0.215, 0.503, 0.72, 4, x=x)
    p.box(0.225, 0.715, 0.727, 0.98, x=x, sheen=False, edge=False)
    spikes(0.2, 0.727, 0.05, x)
    ribbed(0.18, 0.727, 0.8, 4, x=x, rows=2)
    p.box(0.19, 0.795, 0.806, 0.98, x=x, sheen=False, edge=False)
    spikes(0.165, 0.806, 0.06, x)
    eight = lambda r: [(x + r * math.cos(math.radians(22.5 + 45 * i)), r * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]      # noqa: E731
    p.prism(eight(0.165), 0.806, 0.85, stone)
    copper = "#4f9c86" if not p.t.get("mono") else 0.46
    p.prism(eight(0.155), 0.85, 0.945, copper, top=eight(0.045), roof=False)
    p.lines([[(x + (r0 * q[0]), r0 * q[1], 0.85), (x + 0.045 * q[0], 0.045 * q[1], 0.945)] for r0 in (0.155,) for q in [(math.cos(math.radians(22.5 + 45 * i)), math.sin(math.radians(22.5 + 45 * i))) for i in (-1, 0, 1, 2)]], 0.86, 0.5)
    p.lines([[(x + 0.115 * math.cos(a), 0.115 * math.sin(a), 0.87), (x + 0.105 * math.cos(a), 0.105 * math.sin(a), 0.89)] for a in (0, math.pi / 4, math.pi / 2)], 1.0, 1.1)
    p.prism(eight(0.05), 0.945, 0.966, 0.95 if not p.night else 1.0)
    p.prism(eight(0.05), 0.966, 1, copper, top=eight(0.003), roof=False)


def costanera(p):
    """The Gran Torre Costanera, Santiago. Four screens of glass, each one folded a little down its middle, that lean in more
    and more as they rise. They never touch: between them, at each corner, runs a recess with the floors showing pale,
    narrow at the foot and wide at the top. The screens go on above the roof, and up there you see between them."""
    A, foot, deck, core = 0.37, 0.05, 0.915, 0.93

    def a(z):
        return A * (1 - 0.4 * z ** 3.6)

    def notch(z):
        return a(z) * (0.12 + 0.34 * z ** 2.6)

    def screen(side, u, z):
        """On a screen, `u` from -1 to 1 along it. 0 looks right and 1 left, to us; 2 and 3 are the ones behind."""
        r = a(z)
        v, out = u * (r - notch(z)), r * (1.045 - 0.045 * abs(u))
        return ((out, v, z), (v, out, z), (-out, v, z), (v, -out, z))[side]

    def sheet(side, u0, u1, z0, z1, n=14):
        zs = steps(z0, z1, n)
        return [screen(side, u0, z) for z in zs] + [screen(side, u1, z) for z in reversed(zs)]
    # The mall at its foot.
    p.box(0.49, 0, 0.034, 0.86, sheen=False)
    p.panes("right", 0.491, [rect(-0.46, 0.46, 0.008, 0.02)], 1.0 if p.night else 0.45)
    p.panes("left", 0.491, [rect(-0.46, 0.46, 0.008, 0.02)], 1.0 if p.night else 0.5)
    p.box(0.42, 0.034, foot, 0.92, sheen=False)
    p.cast([(i * a(z), j * a(z), z) for z in (0, 0.5, 0.8, 1) for i in (-1, 1) for j in (-1, 1)])
    # Behind: the inside of the far screens, with their steel, and the roof between the four.
    inside = 0.84 if p.night else 0.74
    for side in (2, 3):
        p.face(sheet(side, -1, 1, 0.8, 1, 4), inside if side == 3 else inside - 0.07)
        us = steps(-1, 1, 4)
        p.lines([(screen(side, u, 0.86), screen(side, u, 1)) for u in us] + [(screen(side, u, 0.86), screen(side, v, 1)) for u, v in zip(us, us[1:])], 1.0, 0.5, 0.75)
    r, c = a(deck) * 0.98, a(deck) * 0.98 - notch(deck)
    p.face([(r, -c, deck), (r, c, deck), (c, r, deck), (-c, r, deck), (-r, c, deck), (-r, -c, deck), (-c, -r, deck), (c, -r, deck)], 0.5)
    # The recess at the corner that faces us: its floors.
    zs = steps(foot, core, 14)
    c0 = [(a(z) - notch(z), a(z), z) for z in zs]
    c1 = [(a(z), a(z) - notch(z), z) for z in zs]
    p.face(c0 + c1[::-1], 0.97)
    n = p.many(core - foot, 3.4, 8)
    p.lines([((a(z) - notch(z), a(z), z), (a(z), a(z) - notch(z), z)) for z in steps(foot, core, n)[1:-1]], 0.5, 0.5, 0.6, cap="butt")
    q0, q1 = (a(core) - notch(core), a(core), core), (a(core), a(core) - notch(core), core)       # and the steel that ties the screens, above
    t0, t1 = (a(1) - notch(1), a(1), 0.985), (a(1), a(1) - notch(1), 0.985)
    p.lines([(q0, t1), (q1, t0), (t0, t1), (q0, q1)], 0.72, 0.7)
    # The two screens we see. Each half of the fold takes the light its own way.
    tones = ((0, -1, 0, 0.6), (0, 0, 1, 0.54), (1, 0, 1, 0.42), (1, -1, 0, 0.36)) if not p.night else ((0, -1, 0, 0.42), (0, 0, 1, 0.36), (1, 0, 1, 0.28), (1, -1, 0, 0.23))
    for side, u0, u1, tone in tones:
        p.face(sheet(side, u0, u1, foot, 1), tone)
    for side in (0, 1):
        q = [p.at(*o) for o in sheet(side, -1, 1, foot, 1)]
        p.veil(q, "cc-glass")
        rows = p.many(1 - foot, 4.2, 10)
        p.lines([[screen(side, u, z) for u in (-1, 0, 1)] for z in steps(foot, 1, rows)[1:-1]], 0.9, 0.35, 0.28 if side == 0 else 0.2)
        if p.night:
            lit = []
            for i in range(rows):
                z = foot + (core - foot) * (i + 0.5) / rows
                for j in range(8):
                    if (i * 5 + j * 3 + i * j + side) % 7 < 3:
                        u, dz = -0.94 + j * 0.235, (core - foot) / rows * 0.24
                        lit.append([screen(side, u, z - dz), screen(side, u + 0.2, z - dz), screen(side, u + 0.2, z + dz), screen(side, u, z + dz)])
            p.pieces(lit, 1.0, 0.85 if side == 0 else 0.6)
        edge = [screen(side, 1, z) for z in steps(foot, 1, 14)]
        p.lines([edge], 0.12 if side == 0 else 0.1, 0.6, 0.55)                            # the depth of the recess
        p.lines([[screen(side, u, 1) for u in (-1, 0, 1)]], 1.0, 0.9)                      # the edge of the glass, against the sky


def eiffel(p):
    """The Eiffel Tower: four lattice legs that curve up from their stone feet, the arches between them, the first and the
    second floor, the legs that close into one, the top floor, and the antenna."""
    m = 0.55 / 62.5                                                                     # cells for each meter
    r = spline([(0, 62.5 * m), (0.09, 48 * m), (0.175, 36.5 * m), (0.35, 20 * m), (0.52, 11.5 * m), (0.7, 7.6 * m), (0.84, 5.6 * m)])
    w = spline([(0, 25 * m), (0.175, 16 * m), (0.35, 11 * m), (0.52, 11.4 * m)])            # how wide each leg is
    front, side_, brace = (0.46, 0.27, 0.86) if not p.night else (0.6, 0.42, 0.95)

    def leg(i, j, z0, z1, n, far=False):
        zs = steps(z0, z1, n)
        out, wide = [r(z) for z in zs], [min(w(z), r(z)) for z in zs]
        x = [(i * (o - q) if i > 0 else -o, i * o if i > 0 else -(o - q)) for o, q in zip(out, wide)]      # (its left, its right) along x
        y = [(j * (o - q) if j > 0 else -o, j * o if j > 0 else -(o - q)) for o, q in zip(out, wide)]
        p.cast([(a, b, z) for (a0, a1), (b0, b1), z in ((x[0], y[0], zs[0]), (x[-1], y[-1], zs[-1])) for a in (a0, a1) for b in (b0, b1)])
        dim = 0.1 if far else 0
        R = [(x[k][1], y[k][0], zs[k]) for k in range(n + 1)], [(x[k][1], y[k][1], zs[k]) for k in range(n + 1)]
        L = [(x[k][0], y[k][1], zs[k]) for k in range(n + 1)], [(x[k][1], y[k][1], zs[k]) for k in range(n + 1)]
        for (a, b), tone in ((L, side_ - dim), (R, front - dim)):
            p.face(a + b[::-1], tone)
            x_ = [(a[k], b[k + 1]) for k in range(n)] + [(b[k], a[k + 1]) for k in range(n)]
            p.lines(x_, brace, 0.45, (0.5 if far else 0.75) * (1 if tone >= front - dim else 0.6))
        if not far:
            p.lines([R[1]], 1.0, 0.6, 0.9)

    def arch(side, r0, far=False):
        """The great arch under the first floor, on one side: two curves and the lattice between them."""
        n = 14
        s = -1 if far else 1
        low, high = [], []
        for k in range(n + 1):
            t = math.pi * k / n
            for line, half, top in ((low, 37 * m, 0.108), (high, 41.5 * m, 0.132)):
                z = 0.012 + (top - 0.012) * math.sin(t) ** 0.8
                line.append(p.on(side, s * (r(z) - 0.02), half * math.cos(t) * (r(z) / r(0)) ** 0.15, z))
        tone = (front if side == "right" else side_) + (0.1 if not far else -0.08)
        p.face(low + high[::-1], tone)
        if not far:
            p.lines([low, high], brace, 0.45, 0.7)

    def floor(z0, z1, half, tone):
        p.box(half, z0, z1, tone, sheen=False, edge=False)
        p.lines([((half, -half, z1), (half, half, z1), (-half, half, z1))], 1.0, 0.7)
    for i, j in ((-1, -1), (1, -1), (-1, 1), (1, 1)):                                    # the stone feet
        q = (62.5 - 12.5) * m
        p.box(14 * m, 0, 0.014, 0.86, x=i * q, y=j * q, sheen=False, edge=False)
    leg(-1, -1, 0.012, 0.17, 4, True)
    arch("right", 0, True)
    arch("left", 0, True)
    leg(1, -1, 0.012, 0.17, 4)
    leg(-1, 1, 0.012, 0.17, 4)
    arch("right", 0)
    arch("left", 0)
    leg(1, 1, 0.012, 0.17, 4)
    floor(0.158, 0.172, r(0.165) + 0.012, front + 0.02)
    floor(0.172, 0.19, r(0.175) + 0.035, front + 0.12)
    for i, j in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        leg(i, j, 0.19, 0.345, 4, (i, j) == (-1, -1))
    floor(0.343, 0.352, r(0.35) + 0.008, front)
    floor(0.352, 0.366, r(0.35) + 0.028, front + 0.16)
    n = 11                                                                              # the legs, now together, up to the top
    zs = [0.366 + (0.835 - 0.366) * (k / n) ** 0.92 for k in range(n + 1)]
    p.cast([(i * r(z), j * r(z), z) for z in (0.366, 0.835) for i in (-1, 1) for j in (-1, 1)])
    for side, tone in (("left", side_), ("right", front)):
        a = [p.on(side, r(z), -r(z), z) for z in zs]
        b = [p.on(side, r(z), r(z), z) for z in zs]
        p.face(a + b[::-1], tone)
        gap = [z for z in steps(0.366, 0.56, 5)]
        p.face([p.on(side, r(z), -(r(z) - w(0.36) * 0.95) * (1 - (z - 0.366) / 0.194), z) for z in gap] + [p.on(side, r(z), (r(z) - w(0.36) * 0.95) * (1 - (z - 0.366) / 0.194), z) for z in reversed(gap)], tone - 0.16)
        p.lines([(a[k], b[k + 1]) for k in range(n)] + [(b[k], a[k + 1]) for k in range(n)], brace, 0.45, 0.75 if side == "right" else 0.45)
    p.lines([[(r(z), r(z), z) for z in zs]], 1.0, 0.6, 0.9)
    floor(0.833, 0.843, 0.058, front)
    floor(0.843, 0.866, 0.075, front + 0.16)
    p.box(0.045, 0.866, 0.884, front, sheen=False, edge=False)
    p.turn([(0.042, 0.884), (0.036, 0.896), (0.014, 0.906)], front + 0.1, cast=False)
    p.pole((0, 0, 0.9), (0, 0, 0.955), 0.36 if not p.night else 0.9, 1.1)
    p.pole((0, 0, 0.95), (0, 0, 1), 0.36 if not p.night else 0.9, 0.6)
    if p.night:
        p.lines([(q, q) for z in steps(0.03, 0.82, 20) for q in ((r(z), r(z), z), (r(z), -r(z) * 0.9, z), (-r(z) * 0.9, r(z), z))], 1.0, 0.7, 0.9)


def empire_state(p):
    """The Empire State Building: a five-storey base, the setbacks, the long limestone shaft with its lines of windows, the
    steps up to the terrace, the mast made for airships, and the antenna."""
    stone, glass = 0.86 if not p.night else 0.52, 0.34 if not p.night else 0.16

    def part(a, b, z0, z1, n, m, rows=None):
        p.box(a, z0, z1, stone, b=b, sheen=False, edge=False)
        rows = rows or p.many(z1 - z0, 4.4, 1)
        for side, half, out, k in (("left", a, b, m), ("right", b, a, n)):
            cols = [half * (2 * (i + 0.5) / k - 1) for i in range(k)]
            w = half / k * 0.42
            if not p.night:
                p.panes(side, out + 0.002, [rect(u - w, u + w, z0 + 0.004, z1 - 0.008) for u in cols], glass + (0.06 if side == "right" else 0.1))
                p.lines([[p.on(side, out + 0.003, u - w, z), p.on(side, out + 0.003, u + w, z)] for u in cols for z in steps(z0, z1, rows)[1:-1]], 0.72, 0.35, 0.8, cap="butt")
            else:
                p.panes(side, out + 0.002, [rect(u - w, u + w, z0 + 0.004, z1 - 0.008) for u in cols], glass)
                zs = steps(z0, z1, rows)
                p.pieces([[p.on(side, out + 0.003, v, z) for v, z in rect(u - w, u + w, za + (zb - za) * 0.25, zb - (zb - za) * 0.2)] for i, (za, zb) in enumerate(zip(zs, zs[1:])) for j, u in enumerate(cols) if (i * 5 + j * 7 + i * j) % 8 < 5], 1.0, 0.95 if side == "right" else 0.7)
        p.lines([[(a, -b, z1), (a, b, z1), (-a, b, z1)]], 1.0, 0.7)
    p.box(0.49, 0, 0.008, 0.8, sheen=False, edge=False)
    part(0.42, 0.48, 0.008, 0.055, 14, 12, 2)
    part(0.36, 0.42, 0.055, 0.145, 11, 9)
    part(0.31, 0.38, 0.145, 0.2, 10, 8)
    part(0.265, 0.36, 0.2, 0.245, 9, 6)
    part(0.265, 0.27, 0.245, 0.63, 7, 6)
    q = [p.at(0.266, u, z) for u, z in rect(-0.27, 0.27, 0.245, 0.63)]
    p.veil(q, "cc-sheen")
    p.veil([p.at(u, 0.271, z) for u, z in rect(-0.265, 0.265, 0.245, 0.63)], "cc-sheen")
    part(0.235, 0.24, 0.63, 0.69, 6, 5)
    part(0.2, 0.205, 0.69, 0.725, 5, 4)
    p.box(0.215, 0.722, 0.73, 0.98, sheen=False, edge=False)
    p.box(0.11, 0.73, 0.762, 0.9, sheen=False, edge=False)
    p.box(0.022, 0.762, 0.815, 0.98, b=0.075, a1=0.018, b1=0.05, sheen=False, edge=False)       # the wings of the mast
    p.box(0.075, 0.762, 0.815, 0.95, b=0.022, a1=0.05, b1=0.018, sheen=False, edge=False)
    p.turn([(0.066, 0.762), (0.056, 0.838)], 0.74 if not p.night else 1.0, cast=False)
    p.ribs(0.066, 0.765, 0.836, 4, 0.36, r1=0.056, width=0.6, opacity=0.9)
    p.turn([(0.068, 0.836), (0.068, 0.846), (0.045, 0.854), (0.02, 0.872)], 0.96, roof=False, cast=False)
    p.pole((0, 0, 0.868), (0, 0, 0.945), 0.42 if not p.night else 0.95, 1.4)
    p.pole((0, 0, 0.94), (0, 0, 1), 0.42 if not p.night else 0.95, 0.7)
    p.lines([[(0.018, -0.018, z), (-0.018, 0.018, z)] for z in (0.885, 0.905, 0.925)], 0.42 if not p.night else 0.95, 0.7)


def taipei(p):
    """Taipei 101: a base that leans in, eight blocks that lean out one on top of the other like a stalk of bamboo or a stack
    of pagodas, with their corners cut and a ruyi on each side, the narrow top and the spire. Blue-green glass."""
    glass = 0.5 if not p.night else 0.36

    def cut(a, c=0.18):
        return [(a, -a + a * c), (a, a - a * c), (a - a * c, a), (-a + a * c, a), (-a, a - a * c), (-a, -a + a * c), (-a + a * c, -a), (a - a * c, -a)]

    def block(a0, a1, z0, z1, rows, tone=glass, cols=6):
        p.prism(cut(a0), z0, z1, tone, top=cut(a1), roof=False)
        r = lambda z: a0 + (a1 - a0) * (z - z0) / (z1 - z0)      # noqa: E731
        zs = steps(z0, z1, rows)
        for side in ("left", "right"):
            f = 0.82
            q = [p.on(side, r(z0) + 0.001, -r(z0) * f, z0), p.on(side, r(z0) + 0.001, r(z0) * f, z0), p.on(side, r(z1) + 0.001, r(z1) * f, z1), p.on(side, r(z1) + 0.001, -r(z1) * f, z1)]
            p.veil([p.at(*o) for o in q], "cc-sheen")
            p.lines([[p.on(side, r(z) + 0.002, -r(z) * f, z), p.on(side, r(z) + 0.002, r(z) * f, z)] for z in zs[1:-1]], 0.84 if side == "right" else 0.7, 0.4, 0.7, cap="butt")
            p.lines([[p.on(side, r(z) + 0.002, r(z) * u, z) for z in (z0, z1)] for u in (-0.4, 0.4)], 0.84 if side == "right" else 0.7, 0.4, 0.5)
            if p.night:
                p.pieces([[p.on(side, r(z) + 0.003, r(z) * u, z) for u, z in rect(-f + 2 * f * (k + 0.12) / cols, -f + 2 * f * (k + 0.88) / cols, za + (zb - za) * 0.25, zb - (zb - za) * 0.2)] for i, (za, zb) in enumerate(zip(zs, zs[1:])) for k in range(cols) if (i * 5 + k * 3 + round(z0 * 97)) % 7 < 4], 1.0, 0.95 if side == "right" else 0.7)
        p.lines([[(*cut(a0)[1], z0), (*cut(a1)[1], z1)], [(*cut(a0)[2], z0), (*cut(a1)[2], z1)]], 0.9, 0.5, 0.8)
    p.box(0.48, 0, 0.03, 0.86, sheen=False)                                                   # the mall
    p.windows(0.48, 0.004, 0.026, 1, 12, wide=0.7, tall=0.7)
    p.cast([(i * 0.4, j * 0.4, z) for z in (0.03, 0.5) for i in (-1, 1) for j in (-1, 1)])
    block(0.41, 0.3, 0.03, 0.222, p.many(0.19, 4.4, 3))
    p.prism(cut(0.315), 0.216, 0.228, 0.95)
    for side in ("left", "right"):                                                            # the coins
        ky = 0.07 * 0.55 * p.k * p.cell / p.h * 2
        ring = lambda f, side=side: [p.on(side, 0.33, 0.07 * f * math.cos(2 * math.pi * i / 16), 0.222 + ky * f * math.sin(2 * math.pi * i / 16)) for i in range(16)]      # noqa: E731
        p.face(ring(1), 0.98 if side == "right" else 0.82)
        p.face(ring(0.62), 0.3)
        p.face(ring(0.34), 0.95)
    n, lo, hi = 8, 0.228, 0.772
    t = (hi - lo) / n
    for i in range(n):
        z0, z1 = lo + t * i, lo + t * (i + 1)
        block(0.262, 0.325, z0, z1 - 0.011, max(3, p.many(t, 3.6, 3)))
        p.prism(cut(0.34), z1 - 0.011, z1, 0.97 if not p.night else 0.86)                       # its ledge
        for side in ("left", "right"):                                                         # and the ruyi on each side
            c = 0.98 if side == "right" else 0.84
            p.panes(side, 0.342, [[(-0.05, z1 - 0.002), (0.05, z1 - 0.002), (0.036, z1 - 0.016), (0.012, z1 - 0.02), (0, z1 - 0.027), (-0.012, z1 - 0.02), (-0.036, z1 - 0.016)]], c)
    block(0.2, 0.19, hi, 0.815, 3)
    p.prism(cut(0.215), 0.815, 0.823, 0.97)
    block(0.15, 0.165, 0.823, 0.868, 3)
    p.prism(cut(0.185), 0.868, 0.876, 0.97)
    p.prism(cut(0.1), 0.876, 0.893, 0.6)
    p.prism(cut(0.115), 0.893, 0.898, 0.97)
    dark = 0.5 if not p.night else 0.9
    p.turn([(0.055, 0.898), (0.04, 0.925)], dark, cast=False)
    p.turn([(0.052, 0.925), (0.052, 0.93)], 0.95, cast=False)
    p.turn([(0.032, 0.93), (0.022, 0.955)], dark, roof=False, cast=False)
    p.pole((0, 0, 0.95), (0, 0, 1), dark, 1.0)


def cn_tower(p):
    """The CN Tower: a shaft of concrete with three wings that die away as it climbs, the round pod with its white ring, the
    little pod above, and the long antenna."""
    stone = 0.84 if not p.night else 0.6
    p.turn([(0.46, 0), (0.46, 0.01)], 0.7, shade=False, cast=False)
    r = spline([(0, 0.4), (0.06, 0.25), (0.18, 0.165), (0.4, 0.115), (0.615, 0.085)])
    zs = steps(0.005, 0.615, 14)
    p.cast([(0, 0, 0), (0.12, 0, 0), (0, 0.12, 0), (0.05, 0.05, 0.62), (-0.05, -0.05, 0.62)])

    def wing(a, tone):
        d = (math.cos(a), math.sin(a))
        n = (-d[1], d[0])
        w = lambda z: 0.05 - 0.018 * z / 0.6      # noqa: E731
        edge = lambda s, z: (d[0] * r(z) + n[0] * w(z) * s, d[1] * r(z) + n[1] * w(z) * s, z)      # noqa: E731
        for s in (-1, 1):
            m = (n[0] * s, n[1] * s)
            if m[0] + m[1] > 0:
                p.face([edge(s, z) for z in zs] + [(n[0] * w(z) * s, n[1] * w(z) * s, z) for z in reversed(zs)], p.turned(stone, max(0, min(1.2, math.atan2(m[1], m[0]) / (math.pi / 2)))) - 0.06)
        if d[0] + d[1] > -0.2:
            p.face([edge(-1, z) for z in zs] + [edge(1, z) for z in reversed(zs)], p.turned(stone, max(0, min(1.2, math.atan2(d[1], d[0]) / (math.pi / 2)))) + 0.04)
        p.lines([[edge(1, z) for z in zs]], 0.98, 0.4, 0.7)
    wing(math.radians(225), stone)
    p.turn([(0.075, 0), (0.06, 0.62)], stone - 0.2, roof=False)
    wing(math.radians(345), stone)
    wing(math.radians(105), stone)
    p.lines([[(*facing(0.08, 0), z), (*facing(0.08, 0), z + 0.016)] for z in steps(0.1, 0.56, 12)], 1.0 if p.night else 0.3, 0.9)
    p.turn([(0.09, 0.598), (0.2, 0.614)], 0.4, roof=False, cast=False)
    p.turn([(0.2, 0.614), (0.235, 0.619), (0.235, 0.627), (0.2, 0.631)], 0.98 if not p.night else 0.86, cast=False)      # the white ring
    for z0, z1, a, b in ((0.631, 0.641, 0.205, 0.215), (0.644, 0.654, 0.215, 0.215)):
        p.turn([(a, z0), (b, z1)], 0.22 if not p.night else 1.0, cast=False, shade=not p.night)
        p.ribs(a, z0, z1, 13, 0.9 if not p.night else 0.3, r1=b, width=0.5, opacity=0.9)
        p.hoop(b, z1 + 0.001, 0.98, 0.9)
    p.turn([(0.21, 0.656), (0.17, 0.666), (0.1, 0.67)], 0.7, cast=False)
    p.turn([(0.075, 0.67), (0.07, 0.685)], 0.5, cast=False)
    p.turn([(0.05, 0.685), (0.036, 0.797)], stone, roof=False)
    p.turn([(0.04, 0.795), (0.07, 0.802), (0.07, 0.815), (0.04, 0.824)], 0.96, cast=False)
    p.hoop(0.071, 0.808, 0.2 if not p.night else 1.0, 1.1)
    for a, z0, z1 in ((0.024, 0.824, 0.88), (0.017, 0.88, 0.94)):
        p.turn([(a, z0), (a, z1)], 0.44 if not p.night else 0.8, cast=False)
        p.hoop(a + 0.006, z1, 0.95, 0.7)
    p.pole((0, 0, 0.94), (0, 0, 1), 0.44 if not p.night else 0.95, 0.7)


def shanghai(p):
    """The Shanghai Tower: a rounded triangle that shrinks and turns as it climbs, with the groove that winds round it, a
    dark floor between each of its nine zones, and the open top cut on a slant."""
    glass = 0.6 if not p.night else 0.4
    n = 27

    def plan(z, k=1.0, m=24):
        a0, size = math.radians(60 + 118 * z), k * (0.36 - 0.155 * z ** 0.9)
        out = []
        for i in range(m):
            a = 2 * math.pi * i / m
            r = size * (1 + 0.1 * math.cos(3 * (a - a0)))
            out.append((r * math.cos(a), r * math.sin(a)))
        return out
    p.box(0.46, 0, 0.03, 0.82, sheen=False)
    p.windows(0.46, 0.004, 0.026, 1, 12, wide=0.7, tall=0.7)
    p.cast([(*q, z) for z in (0.03, 0.5, 0.98) for q in plan(z)[::3]])
    zs = steps(0.03, 0.965, n)
    keep, p.shadows = p.shadows, None
    for i, (z0, z1) in enumerate(zip(zs, zs[1:])):
        p.prism(plan(z0), z0, z1, glass, top=plan(z1), roof=i == n - 1)
    p.shadows = keep

    def skin(z, a):
        size, a0 = 0.36 - 0.155 * z ** 0.9, math.radians(60 + 118 * z)
        r = size * (1 + 0.1 * math.cos(3 * (a - a0))) * 1.004
        return (r * math.cos(a), r * math.sin(a), z)
    arc = steps(-math.pi / 4, 3 * math.pi / 4, 12)
    p.lines([[skin(z, a) for a in arc] for z in steps(0.03, 0.965, p.many(0.93, 4.0, 12))[1:-1]], 0.9, 0.35, 0.5 if not p.night else 0.25)
    if p.night:
        rows = p.many(0.93, 4.0, 12)
        for i, z in enumerate(steps(0.045, 0.95, rows)):
            p.lines([[skin(z, a), skin(z, a + 0.18)] for k, a in enumerate(steps(-0.7, 2.1, 11)) if (i * 5 + k * 3 + i * k) % 7 < 3], 1.0, 1.3, 0.9, cap="butt")
    for z in steps(0.03, 0.965, 9)[1:-1]:
        p.lines([[skin(z, a) for a in arc]], 0.14, 1.1, 0.85, cap="butt")
        p.lines([[skin(z + 0.006, a) for a in arc]], 0.97, 0.5, 0.9, cap="butt")
    for k in range(3):                                                                         # the groove, and the edges that wind up
        run = [skin(z, math.radians(60 + 118 * z + 120 * k) + 0.32) for z in steps(0.03, 0.965, 40)]
        run = [q for q in run if -math.pi / 4 < (math.atan2(q[1], q[0]) + math.pi / 4) % (2 * math.pi) - math.pi / 4 < 3 * math.pi / 4]
        if len(run) > 2:
            jumps = [i for i, (a, b) in enumerate(zip(run, run[1:])) if b[2] - a[2] > 0.04]
            for part in ([run[:jumps[0] + 1], run[jumps[0] + 1:]] if jumps else [run]):
                if len(part) > 1:
                    p.lines([part], 0.12, 1.5, 0.75, cap="butt")
                    p.lines([part], 0.98, 0.6, 0.9, cap="butt")
    top = plan(0.965)                                                                          # the parapet, higher on one side
    lift = lambda q: 0.965 + 0.035 * (0.5 - 0.5 * (q[0] - q[1]) / (0.23 * 1.42))      # noqa: E731
    back = sorted(top, key=lambda q: math.atan2(q[1], q[0]))
    rim = [(*q, min(1.0, max(0.966, lift(q)))) for q in back]
    p.face(rim, 0.3)
    fr = [q for q in rim if q[0] + q[1] > -0.02]
    fr.sort(key=lambda q: q[0] - q[1])
    p.face([(q[0], q[1], 0.963) for q in fr] + fr[::-1], glass + 0.1, 0.9)
    p.lines([rim + rim[:1]], 0.98, 0.7)


def burj(p):
    """The Burj Khalifa: three wings round a core, every one made of tubes that end one by one, going round, so the tower
    steps back in a spiral until only the core is left, and then the spire."""
    steel = 0.78 if not p.night else 0.52
    p.turn([(0.5, 0), (0.5, 0.006)], 0.72, shade=False, cast=False)
    tubes = []
    for w, a in enumerate((345, 105, 225)):
        d = (math.cos(math.radians(a)), math.sin(math.radians(a)))
        for k, (far, r, top) in enumerate(((0.43, 0.07, 0.1), (0.36, 0.085, 0.2), (0.28, 0.092, 0.315), (0.205, 0.098, 0.425), (0.13, 0.1, 0.53))):
            tubes.append((d[0] * far, d[1] * far, r, top + 0.037 * w, w))
    tubes.append((0, 0, 0.105, 0.645, 0))
    for x, y, r, top, w in sorted(tubes, key=lambda q: q[0] + q[1]):
        p.turn([(r * 1.04, 0.004), (r, 0.02), (r, top)], steel, x=x, y=y, cast=top > 0.3)
        p.ribs(r, 0.01, top - 0.002, 4, 0.98, x=x, y=y, width=0.45, opacity=0.75)
        rows = p.many(top, 7.5, 1)
        for z in steps(0.0, top, rows)[1:-1]:
            p.hoop(r, z, 0.3 if not p.night else 0.2, 0.4, 0.55, x=x, y=y)
        if p.night:
            for i, z in enumerate(steps(0.01, top - 0.01, p.many(top, 4, 1))):
                a = 0.5 + (i * 5 + w * 2) % 5 * 0.45
                q = [p.round_at(r, a + d, z, x, y) for d in (0, 0.5)]
                p.s.append(f'<path d="M{q[0][0]:.1f} {q[0][1]:.1f}L{q[1][0]:.1f} {q[1][1]:.1f}" stroke="{p.ink(1.0)}" stroke-width="1.2" stroke-opacity="0.9"/>')
        p.hoop(r, top, 1.0, 0.7, x=x, y=y)
    for r, z0, z1 in ((0.082, 0.645, 0.7), (0.064, 0.7, 0.755), (0.046, 0.755, 0.81), (0.03, 0.81, 0.87)):
        p.turn([(r, z0), (r * 0.94, z1)], steel + 0.04)
        p.ribs(r, z0, z1, 3, 0.98, width=0.4, opacity=0.8)
        p.hoop(r, z1, 1.0, 0.6)
    p.turn([(0.018, 0.87), (0.012, 0.94)], 0.6 if not p.night else 0.95, roof=False)
    p.pole((0, 0, 0.935), (0, 0, 1), 0.5 if not p.night else 0.95, 0.7)


# (meters, name, drawing, how tall it has to be to use its whole lot, in cells). `None` is drawn by the city itself: a house.
LANDMARKS = [
    (6, "a house", None, 1), (10, "a moai", moai, 0.32), (20, "the Great Sphinx", sphinx, 0.45), (30, "El Castillo, Chichen Itza", castillo, 0.6),
    (35, "an araucaria", araucaria, 0.75), (38, "Christ the Redeemer", christ, 0.9), (50, "the Arc de Triomphe", arch, 0.95), (56, "the Leaning Tower of Pisa", pisa, 1.1),
    (64, "the Cape Hatteras Lighthouse", lighthouse, 1.2), (67, "the Sydney Opera House", opera_house, 1), (73, "the Taj Mahal", taj_mahal, 1.1),
    (93, "the Statue of Liberty", liberty, 1.6), (96, "Big Ben", big_ben, 1.6), (111, "a Saturn V", saturn_v, 1.7), (116, "Hyperion, the tallest tree", redwood, 1.7),
    (127, "Torre Entel", entel, 1.8), (135, "the London Eye", london_eye, 1.7), (157, "Cologne Cathedral", cologne, 1.9), (169, "the Washington Monument", obelisk, 2),
    (184, "the Space Needle", space_needle, 2), (190, "the Turning Torso", turning_torso, 2), (241, "the Woolworth Building", woolworth, 2.2),
    (300, "the Gran Torre Costanera", costanera, 2.4), (330, "the Eiffel Tower", eiffel, 2.4), (443, "the Empire State Building", empire_state, 2.6),
    (508, "Taipei 101", taipei, 2.6), (553, "the CN Tower", cn_tower, 2.6), (632, "the Shanghai Tower", shanghai, 2.6), (828, "the Burj Khalifa", burj, 2.6),
]


def defs(t):
    """What the drawings refer to, for the SVG's <defs>: the light on tall faces, on glass, and round a body."""
    night = bool(t["window_off"])
    dark, light = ("#010a05", "#8df09b") if night else ("#06301a", "#f2fff4")
    sky = "#8df09b" if night else "#a4f5b4"

    def fade(name, stops, across=False):
        way = 'x1="0" y1="0" x2="1" y2="0"' if across else 'x1="0" y1="0" x2="0" y2="1"'
        return f'<linearGradient id="{name}" {way}>' + "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops) + "</linearGradient>"
    k = 0.45 if night else 1
    return (fade("cc-sheen", ((0, sky, 0.42 * k), (0.45, sky, 0), (0.7, dark, 0), (1, dark, 0.22)))
            + fade("cc-glass", ((0, sky, 0.6 * k), (0.12, sky, 0.4 * k), (0.4, sky, 0.08 * k), (0.55, dark, 0), (1, dark, 0.3)))
            + fade("cc-round", ((0, dark, 0.5), (0.3, dark, 0.24), (0.55, dark, 0), (0.62, light, 0), (0.8, light, 0.42 * k), (1, light, 0.05)), True)
            + fade("cc-pale", ((0, "#0a6b31" if night else "#1f9148", 0.62), (0.3, "#0a6b31" if night else "#2fa857", 0.3), (0.58, light, 0), (0.8, light, 0.5 * k), (1, light, 0.05)), True)
            + fade("cc-shell", ((0, "#1f9148", 0.4 if not night else 0.55), (0.6, "#1f9148", 0.08), (1, light, 0.2 * k)), True)
            + fade("cc-shell2", ((0, light, 0.2 * k), (0.4, "#1f9148", 0.08), (1, "#1f9148", 0.3 if not night else 0.5)), True))


def draw(landmark, P, gx, gy, h, base, t, fog=0.0, shadows=None):
    """The drawing of a landmark `h` pixels tall, and where its tip is. Small ones are drawn narrower, to keep their proportions.
    Its shadows, if a list is given, go there: they are drawn on the ground, under everything."""
    _, _, how, full = landmark
    cell = abs(P(1, 0)[0] - P(0, 0)[0]) * 2
    pen = Pen(P, gx, gy, h, base, t, min(1, max(0.45, h / (full * cell))), fog, shadows)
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
        shadows = []
        parts = draw(m, P, 0, 0, min(150, 40 + 110 * math.sqrt(m[0] / 600)), t["greens"][2], t, shadows=shadows)[0]
        s.append(f'<g fill="#000000" opacity="{".5" if t["window_off"] else ".16"}">' + "".join(shadows) + "</g>")
        s += parts
        s.append(f'<text x="{x0:.0f}" y="{y0 + cell / 4 + 40:.0f}" text-anchor="middle" font-family="sans-serif" font-size="11" fill="{t["text"]}">{m[1]}</text>')
        s.append(f'<text x="{x0:.0f}" y="{y0 + cell / 4 + 56:.0f}" text-anchor="middle" font-family="sans-serif" font-size="11" fill="{t["muted"]}">{m[0]} m</text>')
    W, H = columns * w, math.ceil(len(drawn) / columns) * h + 10
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}"><rect width="{W}" height="{H}" rx="14" fill="{t["background"]}"/><defs>{defs(t)}</defs>' + "\n".join(s) + "</svg>\n"


def nearest(count, seed=0):
    """The landmark for a day: the closest in height. Small days are many, so when others are about as close, the date picks one."""
    apart = lambda m: abs(math.log(m[0] / max(count, 1)))      # noqa: E731
    best = min(LANDMARKS, key=apart)
    close = [m for m in LANDMARKS if apart(m) <= max(apart(best), 0.16 if count < 150 else 0)]
    return close[seed % len(close)]
