"""Real things, by their real height: a day with 300 contributions is a 300-meter tower.

Each one is a small isometric drawing made of tapered boxes and cones. Heights are in meters, to the tip, as given by
each one's article in the English Wikipedia (read on 2026-12-26). They are drawn on one scale, so the city can be read
as a chart: twice as tall in the picture means a taller thing in the world.
"""
import math

# Where a shadow falls: the shadow of something one cell tall lands this far from its foot, in cells. The sun is to the
# right (the right faces are lit) and behind us on the left (the left faces are in shade), so shadows fall to the left.
SUN = (-0.27, 0.54)


def hull(points):
    """The convex hull of points on screen, counter-clockwise: the shadow of a solid is the hull of its points' shadows."""
    pts = sorted(set((round(x, 1), round(y, 1)) for x, y in points))
    if len(pts) < 3:
        return pts

    def half(seq):
        out = []
        for q in seq:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (q[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0]) <= 0:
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


class Pen:
    """Draws one landmark inside its cell. Heights go from 0 (ground) to 1 (tip); widths are in cells from its centre."""

    def __init__(self, P, gx, gy, h, base, t, k=1, fog=0.0, shadows=None):
        self.P, self.cx, self.cy, self.h, self.base, self.t, self.k, self.s = P, gx + 0.5, gy + 0.5, h, base, t, k, []
        self.fog, self.shadows = fog, shadows      # how far back it is, and where its shadows go (None: no shadows)
        self.cell = cell = abs(P(1, 0)[0] - P(0, 0)[0]) * 2
        self.sx, self.sy = SUN[0] / cell, SUN[1] / cell
        self.night = bool(t["window_off"])
        self.dark, self.light = mix(base, "#000000", 0.45), mix(base, "#ffffff", 0.45)
        self.gold = "#e3b341" if self.night else "#bf8700"

    def green(self, c):
        """The colour as drawn: in the calendar's greens with `mono`, and a little faded into the background when far back,
        as the air does with a real city."""
        c = self.mono(c)
        if self.fog and c.startswith("#") and len(c) == 7:
            return mix(c, self.t["background"], self.fog)
        return c

    def mono(self, c):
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

    def ground(self, x, y, z):
        """Where the shadow of a point falls on the ground."""
        zz = self.h * z
        return self.P(self.cx + x * self.k + self.sx * zz, self.cy + y * self.k + self.sy * zz, 0)

    def cast(self, points):
        """The shadow of a solid, from its points (x, y, z)."""
        if self.shadows is not None:
            self.shadows.append(shadow_polygon([self.ground(*q) for q in points]))

    def cast_line(self, points, width):
        """The shadow of a thin thing: a mast, a cable, a branch."""
        if self.shadows is not None:
            pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (self.ground(*q) for q in points))
            self.shadows.append(f'<polyline points="{pts}" fill="none" stroke="#000000" stroke-width="{width}" stroke-linecap="round"/>')

    def shape(self, points, fill, opacity=None):
        extra = f' fill-opacity="{opacity}"' if opacity else ""
        self.s.append(f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}" fill="{self.green(fill)}"{extra}/>')

    def sheen(self, points, tall):
        """Tall glass and stone catch the sky: a light that fades down from the top of a face (`defs` holds the gradient)."""
        if tall * self.h > 30:
            self.s.append(f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}" fill="url(#cc-sheen)"/>')

    def line(self, a, b, color, width=0.6, opacity=None, dash=None):
        """A straight stroke between two points already on screen; `dash` breaks it, as lit windows in a column."""
        extra = (f' stroke-opacity="{opacity}"' if opacity else "") + (f' stroke-dasharray="{dash}"' if dash else "")
        self.s.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{self.green(color)}" stroke-width="{width}" stroke-linecap="round"{extra}/>')

    def curve(self, points, color, width=0.8, opacity=None, cast=False):
        """A stroke through points (x, y, z): cables, branches, ribs. Only a free-standing one (`cast`) throws a shadow."""
        if cast:
            self.cast_line(points, width)
        extra = f' stroke-opacity="{opacity}"' if opacity else ""
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (self.at(*q) for q in points))
        self.s.append(f'<polyline points="{pts}" fill="none" stroke="{self.green(color)}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"{extra}/>')

    def box(self, a0, a1, z0, z1, color=None, b0=None, b1=None, x=0, y=0, roof=True, edge=True):
        """A box that tapers from half-width a0 to a1 (b0 to b1 the other way), with its two visible faces and its roof.
        A thin light line on the corner that faces us gives it a crisp edge."""
        c = color or self.base
        b0, b1 = a0 if b0 is None else b0, a1 if b1 is None else b1
        A = lambda dx, dy, z: self.at(x + dx, y + dy, z)      # noqa: E731
        self.cast([(x + i * a0, y + j * b0, z0) for i, j in ((1, 1), (1, -1), (-1, 1), (-1, -1))]
                  + [(x + i * a1, y + j * b1, z1) for i, j in ((1, 1), (1, -1), (-1, 1), (-1, -1))])
        self.shape([A(a0, -b0, z0), A(a0, b0, z0), A(a1, b1, z1), A(a1, -b1, z1)], c)
        self.sheen([A(a0, -b0, z0), A(a0, b0, z0), A(a1, b1, z1), A(a1, -b1, z1)], z1 - z0)
        self.shape([A(-a0, b0, z0), A(a0, b0, z0), A(a1, b1, z1), A(-a1, b1, z1)], mix(c, "#000000", 0.25))
        if edge and (z1 - z0) * self.h > 4:
            self.line(A(a0, b0, z0), A(a1, b1, z1), mix(c, "#ffffff", 0.35), 0.5, 0.8)
        if roof and a1 > 0.01:
            self.shape([A(-a1, -b1, z1), A(a1, -b1, z1), A(a1, b1, z1), A(-a1, b1, z1)], mix(c, "#ffffff", 0.22))

    def prism(self, plan, z0, z1, color=None, roof=True, top=None):
        """A straight prism over a convex plan, [(x, y)] in cells from the centre, or with `top` (as many points) one that
        changes shape as it rises. Each face we see is shaded by where it looks: lit when it looks right, in shade when it
        looks left, as with the two faces of a box. Returns the faces we see, as (one end, the other end, how far it looks
        left: 0 to 1), at the bottom."""
        c, top = color or self.base, top or plan
        cx, cy = sum(x for x, _ in plan) / len(plan), sum(y for _, y in plan) / len(plan)
        self.cast([(x, y, z0) for x, y in plan] + [(x, y, z1) for x, y in top])
        seen = []
        for i, ((xa, ya), (xb, yb)) in enumerate(zip(plan, plan[1:] + plan[:1])):
            nx, ny = yb - ya, xa - xb
            if nx * ((xa + xb) / 2 - cx) + ny * ((ya + yb) / 2 - cy) < 0:
                nx, ny = -nx, -ny
            if nx + ny <= 1e-9:
                continue
            left = math.atan2(ny, nx) / (math.pi / 2)
            shade = mix(c, "#000000", 0.25 * min(1.3, left)) if left >= 0 else mix(c, "#ffffff", min(0.12, -left * 0.25))
            (xc, yc), (xd, yd) = top[i], top[(i + 1) % len(top)]
            self.shape([self.at(xa, ya, z0), self.at(xb, yb, z0), self.at(xd, yd, z1), self.at(xc, yc, z1)], shade)
            seen.append(((xa, ya), (xb, yb), left))
        if roof:
            self.shape([self.at(x, y, z1) for x, y in top], mix(c, "#ffffff", 0.22))
        return seen

    def detail(self, length, every=3.0, low=3, high=40):
        """How many lines fit along `length` cells on screen, one every `every` pixels: a small drawing gets fewer."""
        return max(low, min(high, int(length * self.k * self.cell * 0.7 / every)))

    def around(self, cx, r, z, a, y=0):
        """The point at angle `a` on a ring of radius r: 0 is the lit side, pi/2 the front, pi the shaded side."""
        X, Y = self.at(cx, y, z)
        w = r * self.k * abs(self.P(1, 0)[0] - self.P(0, 1)[0]) * 0.7071
        return X + w * math.cos(a), Y + w / 2 * math.sin(a)

    def cone(self, r0, r1, z0, z1, color=None, x=0, y=0, x1=None, roof=True, cast=True):
        """A round section from radius r0 to r1: lit on the right, in shade on the left. `x1` leans it."""
        c, n, x1 = color or self.base, 6, x if x1 is None else x1

        def ring(cx, r, z, a, b):
            return [self.around(cx, r, z, a + (b - a) * i / n, y) for i in range(n + 1)]
        half = math.pi / 2
        if cast:
            self.cast([(cx + r * math.cos(a), y + r * math.sin(a), z) for cx, r, z in ((x, r0, z0), (x1, r1, z1)) for a in (i * math.pi / 4 for i in range(8))])
        self.shape(ring(x, r0, z0, 0, half) + ring(x1, r1, z1, half, 0), c)
        self.sheen(ring(x, r0, z0, 0, half) + ring(x1, r1, z1, half, 0), z1 - z0)
        self.shape(ring(x, r0, z0, half, math.pi) + ring(x1, r1, z1, math.pi, half), mix(c, "#000000", 0.25))
        if roof and r1 > 0.01:
            self.shape(ring(x1, r1, z1, 0, 2 * math.pi) + ring(x1, r1, z1, math.pi, 2 * math.pi), mix(c, "#ffffff", 0.22))

    def ribs(self, r0, r1, z0, z1, n, color, x=0, y=0, x1=None, width=0.5, opacity=0.7):
        """Vertical lines spread over the visible half of a round section: columns, mullions, folds."""
        x1 = x if x1 is None else x1
        for i in range(1, n + 1):
            a = math.pi * i / (n + 1)
            self.line(self.around(x, r0, z0, a, y), self.around(x1, r1, z1, a, y), color, width, opacity)

    def spiral(self, r, z0, z1, pitch, color):
        """Bands that wind up a round section, like a barber's pole: `r` gives the radius at each height."""
        n = 10
        for k in range(-1, int((z1 - z0) / pitch) + 2):
            low = [(math.pi * i / n, z0 + pitch * (k + i / n / 2)) for i in range(n + 1)]
            band = low + [(a, z + pitch / 2) for a, z in reversed(low)]
            pts = [(a, min(z1, max(z0, z))) for a, z in band]
            if all(z in (z0, z1) for _, z in pts):
                continue
            self.shape([self.around(0, r(z), z, a) for a, z in pts], color)

    def blob(self, x, y, z, r, color, tall=0.06):
        """A rounded clump, for leaves: a short widening cone under a short narrowing one. Its tree casts one shadow for all."""
        self.cone(r * 0.45, r, z - tall * 0.55, z, mix(color, "#000000", 0.18), x=x, y=y, roof=False, cast=False)
        self.cone(r, r * 0.35, z, z + tall * 0.45, color, x=x, y=y, cast=False)

    def crown(self, clumps):
        """The shadow of a tree's foliage: one soft shape under all its clumps, (x, y, z, r)."""
        self.cast([(x + r * math.cos(a), y + r * math.sin(a), z) for x, y, z, r in clumps for a in (i * math.pi / 4 for i in range(8))])

    def mast(self, z0, z1, width=1.2, color=None, x=0, y=0, x1=None, y1=None):
        self.cast_line([(x, y, z0), (x if x1 is None else x1, y if y1 is None else y1, z1)], width)
        (ax, ay), (bx, by) = self.at(x, y, z0), self.at(x if x1 is None else x1, y if y1 is None else y1, z1)
        self.s.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{self.green(color or self.light)}" stroke-width="{width}" stroke-linecap="round"/>')

    def on(self, face, r, points, color, opacity=None):
        """A drawing on a face at half-width r: points are (along the face, height)."""
        self.shape([self.at(r, u, z) if face == "right" else self.at(u, r, z) for u, z in points], color, opacity)

    def lights(self, a0, a1, z0, z1, rows, columns=3):
        """Lit windows at night; by day, the lines of the facade (its piers between the windows)."""
        if not self.night:
            for k in range(1, columns):
                u0, u1 = a0 * (2 * k / columns - 1), a1 * (2 * k / columns - 1)
                self.line(self.at(a0, u0, z0), self.at(a1, u1, z1), self.light, 0.6, 0.55)
                self.line(self.at(u0, a0, z0), self.at(u1, a1, z1), self.light, 0.6, 0.35)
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


def rect(u0, u1, z0, z1):
    return [(u0, z0), (u1, z0), (u1, z1), (u0, z1)]


def arched(u0, u1, z0, z1, rise=None):
    """An opening with a round top, as (along the face, height) points."""
    rise = (u1 - u0) / 2 if rise is None else rise
    mid, half = (u0 + u1) / 2, (u1 - u0) / 2
    return [(u0, z0), (u1, z0)] + [(mid + half * math.cos(math.pi * i / 6), z1 - rise + rise * math.sin(math.pi * i / 6)) for i in range(7)]


def moai(p):
    stone = mix(p.base, "#000000", 0.3)
    p.box(0.34, 0.32, 0, 0.05, stone, 0.3, 0.28)       # the ahu, the platform it stands on
    p.box(0.3, 0.3, 0.05, 0.09, mix(stone, "#ffffff", 0.15), 0.26, 0.26)
    p.box(0.16, 0.16, 0.09, 0.47, None, 0.19, 0.2)     # the torso, with the arms down its sides and the hands meeting low
    for u in (-0.15, 0.15):
        p.on("right", 0.161, [(u - 0.025, 0.12), (u + 0.025, 0.12), (u + 0.02, 0.4), (u - 0.02, 0.4)], p.light, 0.45)
    p.on("right", 0.161, rect(-0.13, 0.13, 0.14, 0.17), p.light, 0.45)
    p.box(0.14, 0.14, 0.47, 0.92, mix(p.base, "#ffffff", 0.12), 0.15, 0.15)       # the long head
    for u in (-0.08, 0.08):
        p.on("right", 0.141, rect(u - 0.045, u + 0.045, 0.69, 0.75), p.dark, 0.8)    # deep eyes under the brow
    p.on("left", 0.151, rect(-0.05, 0.02, 0.58, 0.82), p.light, 0.6)                # a long ear
    p.on("right", 0.141, rect(-0.07, 0.07, 0.53, 0.55), p.dark, 0.7)                # the mouth
    p.box(0.02, 0.02, 0.75, 0.8, None, 0.14, 0.14, x=0.155)                         # the heavy brow
    p.box(0.035, 0.012, 0.58, 0.75, mix(p.base, "#ffffff", 0.2), 0.04, 0.025, x=0.165)  # the nose
    p.cone(0.1, 0.1, 0.92, 1, "#8e3b2b")                                            # the pukao, red stone


def sphinx(p):
    sand = mix(p.base, "#000000", 0.25)
    p.box(0.47, 0.47, 0, 0.03, sand, 0.24, 0.24)                                  # the floor of its enclosure
    p.box(0.3, 0.28, 0.03, 0.36, None, 0.15, 0.13, x=-0.15)                        # the lion's back, low at the rear
    p.box(0.08, 0.07, 0.03, 0.1, mix(p.base, "#000000", 0.1), 0.17, 0.15, x=-0.3)    # the haunch
    p.box(0.12, 0.1, 0.03, 0.54, None, 0.16, 0.14, x=0.1)                          # the chest
    p.box(0.1, 0.07, 0.5, 0.93, mix(p.base, "#ffffff", 0.12), 0.18, 0.09, x=0.15)   # the nemes, wide at the shoulders
    for z in (0.62, 0.7, 0.78):
        p.on("left", 0.18 - 0.09 * (z - 0.5) / 0.43 + 0.003, rect(0.07, 0.22, z, z + 0.03), p.dark, 0.35)  # its stripes
    p.box(0.07, 0.06, 0.6, 0.9, mix(p.base, "#ffffff", 0.22), 0.075, 0.065, x=0.21)  # the face
    p.on("right", 0.281, rect(-0.05, 0.05, 0.76, 0.79), p.dark, 0.8)
    p.on("right", 0.281, rect(-0.015, 0.015, 0.66, 0.76), p.light, 0.8)
    for y in (-0.09, 0.09):
        p.box(0.13, 0.12, 0.03, 0.12, None, 0.045, 0.04, x=0.33, y=y)              # the paws, stretched forward


def castillo(p):
    n = 9
    for i in range(n):
        a = 0.46 - 0.29 * i / n
        p.box(a, a - 0.02, 0.76 * i / n, 0.76 * (i + 1) / n)
    for face, u, c in (("right", 0, p.light), ("left", 0, mix(p.light, "#000000", 0.2))):   # the stairs, with their balustrades
        pts = [(u - 0.07, 0), (u + 0.07, 0), (u + 0.07, 0.76), (u - 0.07, 0.76)]
        p.shape([p.at(0.47 - 0.29 * z / 0.76, w, z) if face == "right" else p.at(w, 0.47 - 0.29 * z / 0.76, z) for w, z in pts], c)
        for w in (-0.07, 0.07):
            p.curve([(0.47 - 0.29 * z / 0.76, w, z) if face == "right" else (w, 0.47 - 0.29 * z / 0.76, z) for z in (0, 0.76)], p.dark, 0.7)
    p.box(0.13, 0.12, 0.76, 0.93, p.light)                                          # the temple on top
    p.on("right", 0.121, rect(-0.04, 0.04, 0.76, 0.88), p.dark)
    p.on("left", 0.121, rect(-0.04, 0.04, 0.76, 0.88), p.dark, 0.8)
    p.box(0.14, 0.13, 0.93, 0.96, mix(p.light, "#ffffff", 0.2))
    p.box(0.1, 0.06, 0.96, 1, p.light)


def araucaria(p):
    """Branches in whorls up a bare trunk, each one turning up at its end into a tuft: a dome on a pole."""
    leaf, trunk = p.t["tree"], p.t["trunk"]
    tufts = []
    for i, (z, r) in enumerate(((0.56, 0.3), (0.65, 0.35), (0.74, 0.33), (0.82, 0.27), (0.89, 0.19), (0.94, 0.1))):
        for k in range(5):
            a = 2 * math.pi * k / 5 + i * 0.7
            tufts.append((r * math.cos(a), r * math.sin(a), z))

    def branch(x, y, z):
        p.curve([(0, 0, z - 0.05), (x * 0.55, y * 0.55, z - 0.045), (x, y, z)], trunk, 1.1, cast=True)
        p.blob(x, y, z, 0.06, mix(leaf, "#ffffff", (z - 0.5) / 2.2), 0.045)
    p.crown([(x, y, z, 0.07) for x, y, z in tufts])
    back = [b for b in tufts if b[0] + b[1] < 0]
    for b in sorted(back, key=lambda b: b[0] + b[1]):
        branch(*b)
    p.cone(0.035, 0.018, 0, 0.97, trunk, roof=False)
    for b in sorted((b for b in tufts if b not in back), key=lambda b: b[0] + b[1]):
        branch(*b)
    p.blob(0, 0, 0.97, 0.07, mix(leaf, "#ffffff", 0.2), 0.05)


def christ(p):
    """Christ the Redeemer, Rio de Janeiro: on its dark octagonal pedestal, with the chapel's door, a stone statue facing
    us with its arms open. A long cloak over a tunic with straight pleats, wide sleeves hanging from the arms, open hands,
    and the head with its hair down to the shoulders."""
    stone = "#4d403a"                                                                 # dark granite, and pale soapstone
    light = "#cfcbbf" if p.night else "#e2ded2"
    fold = mix(light, "#000000", 0.2)
    q = math.sqrt(0.5)

    def L(u, v):
        """From the statue's own directions to the ground's: u towards us, v towards its left hand, our right."""
        return (q * (u + v), q * (u - v))

    def ring(ru, rv, cu=0.0, n=16):
        return [L(cu + ru * math.cos(2 * math.pi * i / n), rv * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def round_at(ru, rv, t, z, cu=0.0):
        return p.at(*L(cu + ru * math.cos(t), rv * math.sin(t)), z)
    octagon = [(r * math.cos(math.radians(22.5 + 45 * i)), r * math.sin(math.radians(22.5 + 45 * i))) for r in (0.14,) for i in range(8)]
    p.prism(octagon, 0, 0.17, stone)                                                  # the pedestal, with the chapel's door
    (xa, ya), (xb, yb) = octagon[0], octagon[1]
    p.shape([p.at(xa + (xb - xa) * u * 1.002, ya + (yb - ya) * u * 1.002, z) for u, z in arched(0.36, 0.64, 0.0, 0.11)],
            p.t["window"] if p.night else mix(stone, "#000000", 0.4), 0.9)
    p.prism([(x * 1.1, y * 1.1) for x, y in octagon], 0.17, 0.188, mix(stone, "#ffffff", 0.35))
    p.prism([(x * 0.8, y * 0.8) for x, y in octagon], 0.188, 0.2, mix(stone, "#ffffff", 0.5))
    p.prism(ring(0.048, 0.056), 0.2, 0.46, light, roof=False, top=ring(0.05, 0.062))  # the tunic, and its pleats
    for k in range(-3, 4):
        t = k * 0.42
        p.line(round_at(0.048, 0.056, t, 0.205), round_at(0.05, 0.062, t, 0.455), fold, 0.5, 0.55)
    for z0, z1, a, b in ((0.44, 0.62, (0.064, 0.08), (0.06, 0.086)), (0.62, 0.79, (0.06, 0.086), (0.058, 0.1)),
                         (0.79, 0.83, (0.058, 0.1), (0.045, 0.098))):                 # the cloak, up to the shoulders
        p.prism(ring(*a), z0, z1, light, roof=z1 == 0.83, top=ring(*b))
    p.curve([(*L(0.064 * math.cos(t), 0.08 * math.sin(t)), 0.44) for t in (i * math.pi / 8 - math.pi / 2 for i in range(9))], fold, 0.7, 0.7)
    p.curve([(*L(0.058 * math.cos(t), 0.1 * math.sin(t)), z) for t, z in ((1.0, 0.79), (0.5, 0.72), (-0.1, 0.62), (-0.6, 0.52), (-0.9, 0.45))], fold, 0.8, 0.8)
    p.curve([(*L(0.062 * math.cos(t), 0.085 * math.sin(t)), z) for t, z in ((-0.25, 0.7), (-0.3, 0.58), (-0.35, 0.45))], fold, 0.6, 0.6)
    span, arm_u = 0.37, 0.026
    p.cast_line([(*L(0, -span), 0.81), (*L(0, span), 0.81)], 0.05 * p.k * p.cell)
    for side in (-1, 1):                                                              # the sleeves, hanging from the arms
        hem = [(0.07, 0.79), (0.235, 0.79), (0.215, 0.76), (0.16, 0.695), (0.11, 0.635), (0.08, 0.62), (0.068, 0.7)]
        p.shape([p.at(*L(arm_u * 0.6, side * v), z) for v, z in hem], mix(light, "#000000", 0.12 if side > 0 else 0.2))
        for v0, v1, z1 in ((0.1, 0.095, 0.64), (0.15, 0.13, 0.68), (0.2, 0.18, 0.74)):
            p.line(p.at(*L(arm_u * 0.6, side * v0), 0.79), p.at(*L(arm_u * 0.6, side * v1), z1), fold, 0.5, 0.6)
    arm = [(-span, 0.803, 0.827), (-0.2, 0.797, 0.833), (-0.06, 0.785, 0.842), (0.06, 0.785, 0.842), (0.2, 0.797, 0.833), (span, 0.803, 0.827)]
    p.shape([p.at(*L(arm_u, v), z1) for v, _, z1 in arm] + [p.at(*L(-arm_u, v), z1) for v, _, z1 in reversed(arm)], mix(light, "#ffffff", 0.25))
    p.shape([p.at(*L(arm_u, v), z0) for v, z0, _ in arm] + [p.at(*L(arm_u, v), z1) for v, _, z1 in reversed(arm)], mix(light, "#000000", 0.1))
    for side in (-1, 1):                                                              # the open hands
        p.shape([p.at(*L(0.004, side * v), z) for v, z in ((span - 0.005, 0.8), (span + 0.035, 0.805), (span + 0.04, 0.82), (span + 0.03, 0.83), (span - 0.005, 0.83))], light)
        p.line(p.at(*L(0.005, side * (span + 0.005)), 0.828), p.at(*L(0.005, side * (span + 0.012)), 0.845), light, 0.9)
    p.prism(ring(0.02, 0.022, n=10), 0.83, 0.86, light, roof=False)                   # the neck, the hair down to the shoulders, the head
    p.prism(ring(0.03, 0.041, -0.008, n=12), 0.835, 0.915, mix(light, "#000000", 0.14), roof=False, top=ring(0.033, 0.038, -0.006, n=12))
    for z0, z1, a, b in ((0.855, 0.91, 0.03, 0.035), (0.91, 0.94, 0.035, 0.03), (0.94, 0.958, 0.03, 0.016)):
        p.prism(ring(a * 0.95, a, n=14), z0, z1, light, roof=z1 == 0.958, top=ring(b * 0.95, b, n=14))
    p.shape([p.at(*L(0.03, v), z) for v, z in ((-0.012, 0.885), (0.012, 0.885), (0.009, 0.866), (0, 0.86), (-0.009, 0.866))], fold, 0.6)   # the beard


def arch(p):
    p.box(0.27, 0.27, 0, 0.6, None, 0.4, 0.4, roof=False)
    p.box(0.285, 0.285, 0.6, 0.64, p.light, 0.415, 0.415, roof=False)               # the first cornice
    p.box(0.27, 0.27, 0.64, 0.78, None, 0.4, 0.4, roof=False)
    p.box(0.28, 0.28, 0.78, 0.82, mix(p.base, "#ffffff", 0.2), 0.41, 0.41, roof=False)  # the frieze
    p.box(0.3, 0.3, 0.82, 0.86, p.light, 0.43, 0.43, roof=False)                    # the main cornice
    p.box(0.26, 0.26, 0.86, 1, None, 0.39, 0.39)                                    # the attic
    for u in (-0.3, -0.15, 0, 0.15, 0.3):
        p.on("right", 0.261, rect(u - 0.05, u + 0.05, 0.89, 0.97), p.dark, 0.35)
    opening = arched(-0.13, 0.13, 0, 0.58)                                          # the great arch on the long face
    p.on("right", 0.271, opening, p.dark)
    p.shape([p.at(u * 0.6, 0.4, z * 0.75) for u, z in opening], mix(p.dark, "#000000", 0.3))
    for u in (-0.29, 0.29):                                                         # the reliefs on its piers
        p.on("right", 0.272, rect(u - 0.06, u + 0.06, 0.12, 0.46), p.light, 0.45)
        p.on("right", 0.272, rect(u - 0.07, u + 0.07, 0.03, 0.06), p.light, 0.45)
    p.on("left", 0.401, arched(-0.08, 0.08, 0, 0.36), p.dark, 0.9)                  # the small arch on the short face
    p.on("left", 0.402, rect(-0.2, 0.2, 0.47, 0.55), p.light, 0.3)


def pisa(p):
    lean = lambda z: 0.17 * z      # noqa: E731
    floors = [(0, 0.16)] + [(0.16 + i * 0.118, 0.16 + (i + 1) * 0.118) for i in range(6)]
    column = mix(p.light, "#000000", 0.28)
    for i, (z0, z1) in enumerate(floors):
        p.cone(0.2, 0.2, z0, z1 - 0.02, p.light, x=lean(z0), x1=lean(z1 - 0.02), roof=False)
        if i:   # the open galleries: a shadow under each cornice, and the columns
            p.cone(0.201, 0.201, z1 - 0.05, z1 - 0.02, column, x=lean(z1 - 0.05), x1=lean(z1 - 0.02), roof=False)
            p.ribs(0.2, 0.2, z0 + 0.01, z1 - 0.04, 7, column, x=lean(z0 + 0.01), x1=lean(z1 - 0.04), width=0.7, opacity=0.8)
        else:
            p.ribs(0.2, 0.2, z0 + 0.02, z1 - 0.03, 5, column, x=lean(z0), x1=lean(z1), width=0.7, opacity=0.6)
        p.cone(0.218, 0.218, z1 - 0.02, z1, None, x=lean(z1 - 0.02), x1=lean(z1))
    p.cone(0.14, 0.14, 0.868, 0.975, p.light, x=lean(0.868), x1=lean(0.975), roof=False)   # the belfry
    p.ribs(0.14, 0.14, 0.88, 0.96, 4, column, x=lean(0.88), x1=lean(0.96), width=1, opacity=0.9)
    p.cone(0.155, 0.15, 0.975, 1, None, x=lean(0.975), x1=lean(1))


def lighthouse(p):
    """Cape Hatteras: a brick base, the black spiral on a white tower, a gallery and the lantern."""
    white, black = ("#e6edf3" if p.night else "#ffffff"), "#24292f"
    p.box(0.19, 0.17, 0, 0.07, mix(p.base, "#000000", 0.3))
    p.box(0.155, 0.15, 0.07, 0.1, p.dark)
    r = lambda z: 0.125 - 0.05 * (z - 0.1) / 0.72      # noqa: E731
    p.cone(r(0.1), r(0.82), 0.1, 0.82, white, roof=False)
    p.spiral(r, 0.1, 0.82, 0.3, black)
    p.cone(0.11, 0.11, 0.82, 0.845, p.dark)                                          # the gallery
    p.ribs(0.105, 0.105, 0.845, 0.87, 6, p.dark, width=0.6, opacity=0.9)
    p.cone(0.06, 0.06, 0.845, 0.93, p.gold, roof=False)                              # the lantern, with its frames
    p.ribs(0.06, 0.06, 0.845, 0.93, 3, p.dark, width=0.6, opacity=0.8)
    p.cone(0.075, 0.01, 0.93, 0.98, p.dark, roof=False)
    p.mast(0.98, 1, 1, p.dark)


def opera_house(p):
    white = "#e6edf3" if p.night else "#f6f8fa"
    granite = mix(p.base, "#000000", 0.12)
    p.box(0.46, 0.46, 0, 0.18, granite, 0.3, 0.3)                                    # the podium
    for k in range(1, 7):                                                            # its broad stairs
        z = 0.18 * k / 7
        p.line(p.at(0.46, -0.24, z), p.at(0.46, 0.24, z), mix(granite, "#ffffff", 0.35), 0.6, 0.7)
    n = 8
    for y in (-0.13, 0.15):
        for x, r, z in ((-0.42, 0.3, 0.66), (-0.24, 0.36, 1.0), (0.04, 0.3, 0.72)):
            back = [(x + r * (1 - math.cos(a * math.pi / 2 / n)), 0.18 + (z - 0.18) * math.sin(a * math.pi / 2 / n)) for a in range(n + 1)]
            front = [(x + r * (0.62 + 0.38 * (1 - a / n) ** 1.6), z - (z - 0.18) * a / n) for a in range(n + 1)]
            p.cast([(u, y + 0.1 * (z - v) / z + d, v) for u, v in back + front for d in (-0.1, 0.1)])
            p.shape([p.at(u, y + 0.1 * (z - v) / z, v) for u, v in back + front], mix(white, "#000000", 0.1))
            for f in (0.35, 0.65):                                                   # the tiles' chevron ribs
                pts = [back[round(f * n)], front[round((1 - f) * n * 0.6)]]
                p.curve([(u, y + 0.1 * (z - v) / z, v) for u, v in pts], mix(white, "#000000", 0.3), 0.5, 0.7)
            p.curve([(u, y + 0.1 * (z - v) / z, v) for u, v in back], white, 0.8)
            p.shape([p.at(u, y + 0.1 * (z - v) / z, v) for u, v in front] + [p.at(x + r * 0.62, y - 0.1, 0.18)], mix(p.base, "#000000", 0.25))
            p.shape([p.at(u, y + 0.1 * (z - v) / z, v) for u, v in front[n // 2:]] + [p.at(x + r * 0.62, y - 0.1, 0.18)], p.t["window"] if p.night else p.light, 0.5)


def taj_mahal(p):
    white = "#e6edf3" if p.night else "#f6f8fa"
    shade = mix(white, p.base, 0.18)
    p.box(0.47, 0.47, 0, 0.07, p.base)
    for k in (-0.3, 0, 0.3):                                                         # arches along the plinth
        p.on("right", 0.471, arched(k - 0.04, k + 0.04, 0.01, 0.06), p.dark, 0.5)
        p.on("left", 0.471, arched(k - 0.04, k + 0.04, 0.01, 0.06), p.dark, 0.4)

    def minaret(x, y):
        p.cone(0.028, 0.02, 0.07, 0.6, shade, x=x, y=y)
        for z in (0.24, 0.42):
            p.cone(0.04, 0.04, z, z + 0.015, white, x=x, y=y)
        p.cone(0.03, 0.004, 0.6, 0.67, white, x=x, y=y, roof=False)
    for x, y in ((-0.4, -0.4), (0.4, -0.4), (-0.4, 0.4)):
        minaret(x, y)
    p.box(0.24, 0.24, 0.07, 0.44, shade)
    for face in ("right", "left"):
        p.on(face, 0.241, rect(-0.12, 0.12, 0.07, 0.42), white, 0.6)                 # the iwan's frame
        p.on(face, 0.242, [(-0.09, 0.07), (0.09, 0.07), (0.09, 0.3), (0, 0.4), (-0.09, 0.3)], mix(shade, "#000000", 0.35))
        for u in (-0.19, 0.19):
            p.on(face, 0.242, [(u - 0.03, 0.1), (u + 0.03, 0.1), (u + 0.03, 0.2), (u, 0.24), (u - 0.03, 0.2)], mix(shade, "#000000", 0.25))
            p.on(face, 0.242, [(u - 0.03, 0.26), (u + 0.03, 0.26), (u + 0.03, 0.35), (u, 0.39), (u - 0.03, 0.35)], mix(shade, "#000000", 0.25))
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
    stone = mix(p.base, "#ffffff", 0.08)
    p.box(0.165, 0.16, 0, 0.04, p.dark)
    p.box(0.15, 0.15, 0.04, 0.56, stone)
    p.lights(0.15, 0.15, 0.06, 0.54, 7, 3)                                           # its gothic piers, or windows at night
    for face in ("right", "left"):
        for z in (0.2, 0.38):
            p.on(face, 0.151, rect(-0.15, 0.15, z, z + 0.012), p.light, 0.5)
    p.box(0.175, 0.175, 0.56, 0.73, p.light)
    for face in ("right", "left"):                                                   # the clock faces, with their hands
        ring = [(0.115 * math.cos(a * math.pi / 8), 0.645 + 0.062 * math.sin(a * math.pi / 8)) for a in range(16)]
        p.on(face, 0.178, ring, p.gold if p.night else "#ffffff")
        hands = [(0, 0.645), (0.05, 0.668), (0, 0.645), (-0.02, 0.6)]
        p.curve([(0.179, u, z) if face == "right" else (u, 0.179, z) for u, z in hands], p.dark, 0.6)
    p.box(0.165, 0.165, 0.73, 0.79, stone)                                           # the belfry
    for face in ("right", "left"):
        for u in (-0.08, 0, 0.08):
            p.on(face, 0.166, arched(u - 0.025, u + 0.025, 0.74, 0.785), p.dark)
    for x, y in ((-0.16, 0.16), (0.16, -0.16), (0.16, 0.16)):                       # pinnacles at the corners
        p.mast(0.73, 0.84, 1.1, p.light, x=x, y=y)
    p.box(0.175, 0.1, 0.79, 0.87, p.dark)
    p.box(0.1, 0.09, 0.87, 0.9, p.gold)
    p.box(0.09, 0.004, 0.9, 1, p.dark, roof=False)


def liberty(p):
    stone = mix(p.base, "#000000", 0.3)
    p.box(0.34, 0.32, 0, 0.06, stone)                                               # Fort Wood's walls
    p.box(0.2, 0.18, 0.06, 0.3, mix(stone, "#ffffff", 0.2))                         # the pedestal
    for face in ("right", "left"):
        p.on(face, 0.19 if face == "right" else 0.19, rect(-0.07, 0.07, 0.1, 0.26), stone, 0.6)
    p.box(0.19, 0.17, 0.3, 0.33, stone)
    p.box(0.16, 0.14, 0.33, 0.44, mix(stone, "#ffffff", 0.25))
    p.box(0.165, 0.165, 0.44, 0.46, stone)
    p.cone(0.11, 0.075, 0.46, 0.79, p.light)                                       # the robe, copper gone green
    p.ribs(0.11, 0.075, 0.47, 0.77, 5, mix(p.light, "#000000", 0.2), opacity=0.6)
    p.box(0.03, 0.025, 0.6, 0.72, mix(p.light, "#ffffff", 0.2), 0.06, 0.05, x=-0.02, y=0.1)   # the tablet
    p.mast(0.76, 0.93, 2.6, p.light, x=0.02, y=-0.05, x1=0.05, y1=-0.13)           # the raised arm
    p.cone(0.045, 0.04, 0.79, 0.87, p.light)                                       # the head
    for d in (-0.09, -0.045, 0, 0.045, 0.09):                                       # the crown's rays
        p.mast(0.86, 0.91, 0.8, p.light, y=d * 0.4, y1=d * 1.1, x1=0.03)
    p.cone(0.022, 0.03, 0.92, 0.95, p.light, x=0.05, y=-0.13)                       # the torch, and its flame
    p.cone(0.03, 0.004, 0.95, 1, p.gold, x=0.05, y=-0.13, roof=False)


def saturn_v(p):
    white, black = ("#e6edf3" if p.night else "#f6f8fa"), "#24292f"
    for x, y in ((-0.06, -0.06), (0.06, -0.06), (-0.06, 0.06), (0.06, 0.06)):     # the five F-1 engines
        p.cone(0.03, 0.05, 0.04, 0, black, x=x, y=y, roof=False)
    for x, y in ((0.16, 0), (0, 0.16), (-0.16, 0), (0, -0.16)):                     # the fins
        p.shape([p.at(x * 0.7, y * 0.7, 0.12), p.at(x * 1.4, y * 1.4, 0.02), p.at(x * 1.4, y * 1.4, 0.05), p.at(x * 0.7, y * 0.7, 0.04)], p.dark)
    p.cone(0.125, 0.125, 0.04, 0.38, white, roof=False)
    p.shape([p.around(0, 0.126, 0.06, a) for a in (0, 0.5, 1.0)] + [p.around(0, 0.126, 0.2, a) for a in (1.0, 0.5, 0)], black)   # the roll pattern
    p.shape([p.around(0, 0.126, 0.2, a) for a in (1.6, 2.1, 2.6)] + [p.around(0, 0.126, 0.34, a) for a in (2.6, 2.1, 1.6)], black)
    p.cone(0.127, 0.127, 0.34, 0.38, black, roof=False)
    p.cone(0.125, 0.125, 0.38, 0.6, white, roof=False)
    p.cone(0.127, 0.127, 0.4, 0.43, black, roof=False)
    p.cone(0.125, 0.085, 0.6, 0.66, black, roof=False)
    p.cone(0.085, 0.085, 0.66, 0.78, white, roof=False)
    p.cone(0.087, 0.087, 0.7, 0.72, black, roof=False)
    p.cone(0.085, 0.05, 0.78, 0.86, p.base, roof=False)
    p.cone(0.05, 0.02, 0.86, 0.91, white, roof=False)
    p.mast(0.91, 0.98, 1.2, black)                                                   # the escape tower
    p.cone(0.012, 0.002, 0.98, 1, white, roof=False)


def redwood(p):
    """A coast redwood: a straight trunk bare at its foot, and clumps of foliage up to a narrow, ragged crown."""
    bark, leaf = ("#8a4b2a" if p.night else "#a0522d"), p.t["tree"]
    clumps = []
    for i in range(13):
        z, a = 0.36 + i * 0.05, i * 2.4
        d, r = 0.07 * (1 - i / 16), 0.15 * (1 - i / 15) + 0.04
        clumps.append((d * math.cos(a), d * math.sin(a), z, r))
    p.crown(clumps)
    back = [c for c in clumps if c[0] + c[1] < 0]
    for x, y, z, r in back:
        p.blob(x, y, z, r, mix(leaf, "#000000", 0.12), 0.08)
    p.cone(0.065, 0.02, 0, 0.98, bark, roof=False)
    p.ribs(0.065, 0.04, 0, 0.45, 3, mix(bark, "#000000", 0.3), opacity=0.6)
    for x, y, z, r in clumps:
        if (x, y, z, r) not in back:
            p.blob(x, y, z, r, mix(leaf, "#ffffff", (z - 0.36) / 3), 0.08)
    p.blob(0, 0, 0.98, 0.04, mix(leaf, "#ffffff", 0.2), 0.04)


def entel(p):
    p.box(0.3, 0.3, 0, 0.05, p.dark)
    p.cone(0.15, 0.13, 0.05, 0.1, mix(p.base, "#ffffff", 0.1))
    p.cone(0.1, 0.09, 0.1, 0.62)
    p.ribs(0.1, 0.09, 0.1, 0.62, 3, p.light, opacity=0.4)
    for i in range(5):                                                               # the rings of dishes
        z = 0.6 + i * 0.055
        p.cone(0.21, 0.21, z, z + 0.035, p.light if i % 2 else p.base)
        if i % 2 == 0:
            p.ribs(0.21, 0.21, z, z + 0.035, 7, p.dark, width=0.8, opacity=0.6)
    p.cone(0.11, 0.1, 0.87, 0.9)
    p.mast(0.9, 1, 1.4)
    for z in (0.94, 0.97):
        p.mast(z, z, 3, p.light, x=-0.03, y=0.03, x1=0.03, y1=-0.03)


def london_eye(p):
    n = 32
    wheel = lambda r, i: p.at(0.46 * r * math.cos(2 * math.pi * i / n), -0.46 * r * math.cos(2 * math.pi * i / n), 0.54 + 0.46 * r * math.sin(2 * math.pi * i / n))      # noqa: E731
    p.cast_line([(0.46 * math.cos(2 * math.pi * i / n), -0.46 * math.cos(2 * math.pi * i / n), 0.54 + 0.46 * math.sin(2 * math.pi * i / n)) for i in range(n + 1)], 1.6)
    for x, y in ((-0.2, -0.05), (-0.05, -0.2)):                                       # the back stays
        p.mast(0, 0.54, 0.6, p.dark, x=x, y=y, x1=0, y1=0)
    for i in range(0, n // 2):
        a, b = wheel(0.95, i), wheel(0.95, i + n // 2)
        p.line(a, b, p.light, 0.4, 0.6)
    for i in range(n):
        p.shape([wheel(1, i), wheel(1, i + 1), wheel(0.95, i + 1), wheel(0.95, i)], p.base)
        p.shape([wheel(0.9, i), wheel(0.9, i + 1), wheel(0.88, i + 1), wheel(0.88, i)], p.base)
        p.line(wheel(0.88, i), wheel(1, i), p.base, 0.4, 0.8)
    for i in range(0, n, 1):                                                         # the 32 capsules, hanging outside the rim
        x, y = wheel(1.045, i)
        rx = max(1.0, p.h / 55)
        p.s.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rx:.1f}" ry="{rx * 0.7:.1f}" fill="{p.green(p.light)}"/>')
    hub = p.at(0, 0, 0.54)
    p.s.append(f'<circle cx="{hub[0]:.1f}" cy="{hub[1]:.1f}" r="{max(1.2, p.h / 40):.1f}" fill="{p.green(p.dark)}"/>')
    for x, y in ((0.3, 0.12), (0.12, 0.3)):                                          # the A-frame, on one side only
        p.mast(0, 0.54, 2.2, p.dark, x=x, y=y, x1=0, y1=0)
    p.mast(0.18, 0.18, 1.2, p.dark, x=0.2, y=0.08, x1=0.08, y1=0.2)


def pyramid(p):
    p.cast([(i * 0.47, j * 0.47, 0) for i, j in ((1, 1), (1, -1), (-1, 1), (-1, -1))] + [(0, 0, 1)])
    p.shape([p.at(0.47, -0.47, 0), p.at(0.47, 0.47, 0), p.at(0, 0, 1)], p.base)
    p.shape([p.at(-0.47, 0.47, 0), p.at(0.47, 0.47, 0), p.at(0, 0, 1)], mix(p.base, "#000000", 0.28))
    for k in range(1, 12):                                                           # its courses of stone
        f = 1 - k / 12
        a, b, c = p.at(0.47 * f, -0.47 * f, k / 12), p.at(0.47 * f, 0.47 * f, k / 12), p.at(-0.47 * f, 0.47 * f, k / 12)
        p.s.append(f'<polyline points="{a[0]:.1f},{a[1]:.1f} {b[0]:.1f},{b[1]:.1f} {c[0]:.1f},{c[1]:.1f}" fill="none" stroke="{p.t["lines"]}" stroke-width=".8"/>')
    p.line(p.at(0.47, 0.47, 0), p.at(0, 0, 1), mix(p.base, "#ffffff", 0.35), 0.7)
    p.shape([p.at(0.47, 0.02, 0), p.at(0.47, 0.1, 0), p.at(0.4, 0.085, 0.07), p.at(0.4, 0.015, 0.07)], p.dark, 0.7)   # the entrance
    p.shape([p.at(0.07, -0.07, 0.85), p.at(0.07, 0.07, 0.85), p.at(0, 0, 1)], mix(p.base, "#ffffff", 0.3))        # what is left of its casing


def obelisk(p):
    ring = [(0.36 * math.cos(2 * math.pi * i / 10), 0.36 * math.sin(2 * math.pi * i / 10)) for i in range(10)]

    def flag(x, y):                                                                  # the circle of flags at its foot
        p.mast(0, 0.11, 0.6, p.dark, x=x, y=y)
        p.shape([p.at(x, y, 0.11), p.at(x + 0.06, y - 0.06, 0.105), p.at(x + 0.06, y - 0.06, 0.08), p.at(x, y, 0.085)], p.light)
    for x, y in sorted(ring, key=lambda q: q[0] + q[1]):
        if x + y < 0:
            flag(x, y)
    p.box(0.1, 0.09, 0, 0.3, mix(p.light, "#ffffff", 0.18))                          # its marble changes colour a third of the way up
    p.box(0.09, 0.07, 0.3, 0.9, p.light, roof=False)
    for u in (-0.03, 0.03):
        p.on("right", 0.071, rect(u - 0.012, u + 0.012, 0.86, 0.875), p.dark)
    p.box(0.07, 0.004, 0.9, 1, mix(p.light, "#ffffff", 0.1), roof=False)
    for x, y in sorted(ring, key=lambda q: q[0] + q[1]):
        if x + y >= 0:
            flag(x, y)


def space_needle(p):
    for x, y in ((-0.17, 0.02), (0.02, -0.17), (0.13, 0.13)):                          # three pairs of legs, pinched at the waist
        for d in (-0.03, 0.03):
            ox, oy = d * y / 0.17, -d * x / 0.17
            p.mast(0, 0.5, 1.6, p.base, x=x + ox, y=y + oy, x1=x * 0.25 + ox * 0.5, y1=y * 0.25 + oy * 0.5)
            p.mast(0.5, 0.78, 1.6, p.base, x=x * 0.25 + ox * 0.5, y=y * 0.25 + oy * 0.5, x1=x * 0.75 + ox, y1=y * 0.75 + oy)
    p.cone(0.035, 0.035, 0, 0.8, p.dark)
    p.cone(0.14, 0.14, 0.16, 0.175, p.light, roof=False)                               # the halo
    p.cone(0.1, 0.27, 0.76, 0.81, roof=False)
    p.ribs(0.1, 0.27, 0.76, 0.81, 8, p.dark, opacity=0.5)
    p.cone(0.27, 0.27, 0.81, 0.835, p.t["window"] if p.night else p.dark, roof=False)   # the restaurant's glass
    p.ribs(0.27, 0.27, 0.81, 0.835, 9, p.light, opacity=0.6)
    p.cone(0.28, 0.25, 0.835, 0.85, p.light)
    p.cone(0.2, 0.06, 0.85, 0.9, mix(p.light, "#ffffff", 0.15))
    p.mast(0.9, 1, 1.5)


def turning_torso(p):
    """The Turning Torso, Malmö: nine blocks of five floors, each one turned a little more than the one below, so the white
    tower twists a quarter of a turn on its way up, its pointed side sweeping across; a steel spine climbs the flat side,
    following the twist."""
    white = "#e6edf3" if p.night else "#f6f8fa"
    steel = "#6e7681" if p.night else "#8c959f"
    glass = mix(p.base, "#000000", 0.3)
    s, n, bottom, top, start = 0.13, 9, 0.03, 0.985, -50
    tall = (top - bottom) / n
    p.box(0.22, 0.2, 0, bottom, mix(p.base, "#ffffff", 0.3), 0.2, 0.18)              # the low building at its foot
    shape = [(-s, -s), (0.3 * s, -s), (1.5 * s, 0), (0.3 * s, s), (-s, s)]            # five sides: the point, and the flat side for the spine

    def plan(a, k=1.0):
        c, si = math.cos(a), math.sin(a)
        return [(k * (u * c - v * si), k * (u * si + v * c)) for u, v in shape]

    def spine(z, side, out=0.045):
        """A point of the spine, outside the flat side and turning with the tower: side -1 and 1 are its two chords."""
        a = math.radians(start + 180 + 90 * (z - bottom) / (top - bottom))
        return ((s + out) * math.cos(a) - side * 0.04 * math.sin(a), (s + out) * math.sin(a) + side * 0.04 * math.cos(a), z)
    for k in range(n):
        z0, z1 = bottom + k * tall, bottom + (k + 1) * tall - 0.011
        a = math.radians(start + 90 * k / (n - 1))
        q = [z0, z0 + tall / 2, min(top - 0.015, z0 + tall)]                          # the spine, a piece for each block, behind it
        for side in (-1, 1):
            p.curve([spine(z, side) for z in q], steel, 1.0, cast=True)
        p.curve([spine(q[0], -1), spine(q[1], 1), spine(q[2], -1)], steel, 0.6)
        for (xa, ya), (xb, yb), left in p.prism(plan(a), z0, z1, white):                # a band of windows on each floor
            ua, ub = (xa + (xb - xa) * 0.07, ya + (yb - ya) * 0.07), (xb + (xa - xb) * 0.07, yb + (ya - yb) * 0.07)
            for f in range(5):
                q0, q1 = z0 + (z1 - z0) * (f + 0.25) / 5, z0 + (z1 - z0) * (f + 0.8) / 5
                lit = p.night and (k * 5 + f + int(left * 7)) % 3
                p.shape([p.at(*ua, q0), p.at(*ub, q0), p.at(*ub, q1), p.at(*ua, q1)], p.t["window"] if lit else glass,
                        round((0.85 if lit else 0.6) - 0.25 * max(0.0, left), 2))
        if k < n - 1:                                                                 # the recess between two blocks
            p.prism(plan(a + math.radians(5), 0.86), z1, z1 + 0.011, mix(white, "#000000", 0.3), roof=False)


def woolworth(p):
    """The Woolworth Building, New York, the «Cathedral of Commerce»: a wide block of white terracotta, and on it a Gothic
    tower that steps in twice, with turrets on its corners, a copper pyramid and a lantern on top. Tall piers run up every
    face, with the windows set back between them."""
    white = "#e6edf3" if p.night else "#f6f8fa"
    copper = "#5f9e8c" if p.night else "#6fae99"
    glass = mix(p.base, "#000000", 0.32)
    light = mix(white, "#ffffff", 0.5)

    def windows(a, z0, z1, rows):
        """Columns of windows between the piers, by day; lit windows at night."""
        if p.night:
            p.lights(a, a, z0, z1, rows, p.detail(2 * a, 4.0, 3, 9))
            return
        n = p.detail(2 * a, 3.2, 3, 12)
        for j in range(n):
            u, w = -a + (j + 0.5) * 2 * a / n, a / n * 0.42
            p.on("right", a + 0.001, rect(u - w, u + w, z0 + 0.01, z1 - 0.01), glass, 0.55)
            p.on("left", a + 0.001, rect(u - w, u + w, z0 + 0.01, z1 - 0.01), glass, 0.4)

    p.box(0.3, 0.3, 0, 0.42, white)                                                   # the block
    windows(0.3, 0.02, 0.4, 9)
    p.box(0.31, 0.31, 0.41, 0.425, light)                                             # its cornice
    p.box(0.16, 0.16, 0.425, 0.69, white)                                             # the tower
    windows(0.16, 0.43, 0.68, 7)
    p.box(0.165, 0.165, 0.68, 0.695, light)
    p.box(0.135, 0.135, 0.695, 0.79, white)                                           # first setback
    windows(0.135, 0.7, 0.78, 3)
    p.box(0.14, 0.14, 0.78, 0.79, light)
    p.box(0.11, 0.11, 0.79, 0.83, white)                                              # second setback
    for x, y in ((0.12, -0.12), (0.12, 0.12), (-0.12, 0.12)):                         # the turrets on its corners
        p.box(0.016, 0.016, 0.79, 0.85, white, x=x, y=y)
        p.box(0.016, 0.002, 0.85, 0.885, copper, x=x, y=y, roof=False)
    p.box(0.11, 0.035, 0.83, 0.93, copper, roof=False)                                # the copper pyramid
    for face in ("right", "left"):                                                   # with its dormers
        for u, z in ((-0.035, 0.86), (0.035, 0.86), (0, 0.895)):
            r = 0.11 - (0.11 - 0.035) * (z - 0.83) / 0.1
            p.on(face, r + 0.002, [(u - 0.012, z), (u + 0.012, z), (u + 0.012, z + 0.012), (u, z + 0.02), (u - 0.012, z + 0.012)], light, 0.9)
    p.box(0.035, 0.03, 0.93, 0.965, white)                                            # the lantern
    p.box(0.03, 0.002, 0.965, 1, copper, roof=False)


def eiffel(p):
    def r(z):
        return 0.43 * (1 - z) ** 2.6 + 0.02
    lattice = mix(p.base, "#ffffff", 0.35)

    def legs(z0, z1, n):
        for i in range(n):
            a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
            wa, wb = max(0.05, r(a) * 0.42), max(0.04, r(b) * 0.42)
            for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                qa, qb = r(a) - wa / 2, r(b) - wb / 2
                p.cast([(sx * qa + i * wa / 2, sy * qa + j * wa / 2, a) for i, j in ((1, 1), (1, -1), (-1, 1), (-1, -1))]
                       + [(sx * qb + i * wb / 2, sy * qb + j * wb / 2, b) for i, j in ((1, 1), (1, -1), (-1, 1), (-1, -1))])
                P = lambda dx, dy, z, q: p.at(sx * q + dx, sy * q + dy, z)      # noqa: E731,B023
                p.shape([P(wa / 2, -wa / 2, a, qa), P(wa / 2, wa / 2, a, qa), P(wb / 2, wb / 2, b, qb), P(wb / 2, -wb / 2, b, qb)], p.base)
                p.shape([P(-wa / 2, wa / 2, a, qa), P(wa / 2, wa / 2, a, qa), P(wb / 2, wb / 2, b, qb), P(-wb / 2, wb / 2, b, qb)], mix(p.base, "#000000", 0.25))
                p.line(P(wa / 2, -wa / 2, a, qa), P(wb / 2, wb / 2, b, qb), lattice, 0.4, 0.7)      # its lattice
                p.line(P(wa / 2, wa / 2, a, qa), P(wb / 2, -wb / 2, b, qb), lattice, 0.4, 0.7)
    legs(0, 0.17, 3)
    for face in ("right", "left"):                                                    # the great arches between the legs
        pts = []
        for i in range(13):
            u = (i - 6) / 6
            z = 0.025 + 0.13 * (1 - u * u) ** 0.6
            q = r(z) * 0.97
            pts.append((q, u * q * 0.62, z) if face == "right" else (u * q * 0.62, q, z))
        p.curve(pts, p.base if face == "right" else mix(p.base, "#000000", 0.25), 1.6)
    p.box(r(0.17) + 0.03, r(0.2) + 0.03, 0.17, 0.2, p.light)
    legs(0.2, 0.35, 3)
    p.box(r(0.35) + 0.025, r(0.38) + 0.025, 0.35, 0.375, p.light)
    for i in range(8):
        a, b = 0.375 + 0.505 * i / 8, 0.375 + 0.505 * (i + 1) / 8
        p.box(r(a), r(b), a, b, roof=False, edge=False)
        p.on("right", r(a), [(-r(a), a), (r(b), b), (r(b) * 0.8, b), (-r(a) * 0.8, a)], lattice, 0.5)
    p.box(0.045, 0.045, 0.88, 0.91, p.light)
    p.box(0.03, 0.02, 0.91, 0.94)
    p.mast(0.94, 1, 1.3)


def empire_state(p):
    steps = ((0.37, 0, 0.08, 2), (0.31, 0.08, 0.13, 1), (0.27, 0.13, 0.28, 3), (0.24, 0.28, 0.33, 1), (0.22, 0.33, 0.66, 7),
             (0.19, 0.66, 0.71, 1), (0.17, 0.71, 0.8, 2))
    for a, z0, z1, rows in steps:
        p.box(a, a, z0, z1)
        p.lights(a, a, z0, z1, rows, 5 if a > 0.25 else 3)
    p.box(0.1, 0.09, 0.8, 0.84, p.light)                                             # the crown, the mooring mast and the antenna
    p.lights(0.1, 0.09, 0.8, 0.84, 1, 3)
    p.cone(0.06, 0.045, 0.84, 0.88, p.light)
    p.cone(0.03, 0.02, 0.88, 0.91, p.light)
    p.mast(0.91, 1, 1.6)


def taipei(p):
    p.box(0.3, 0.19, 0, 0.23)
    p.lights(0.3, 0.19, 0.02, 0.22, 4)
    for i in range(8):
        z0 = 0.23 + i * 0.075
        p.box(0.155, 0.205, z0, z0 + 0.07)
        p.lights(0.155, 0.2, z0, z0 + 0.07, 1)
        p.box(0.21, 0.21, z0 + 0.066, z0 + 0.075, p.light)
        for x, y in ((0.205, 0.205),):                                                # the ruyi on its corners
            p.mast(z0 + 0.06, z0 + 0.09, 1.1, p.light, x=x, y=y, x1=x * 1.12, y1=y * 1.12)
    for face in ("right", "left"):                                                    # the coins at its foot
        p.on(face, 0.2 + 0.001 if face == "right" else 0.2, [(0.06 * math.cos(a * math.pi / 6), 0.2 + 0.03 * math.sin(a * math.pi / 6)) for a in range(12)], p.light, 0.7)
    p.box(0.12, 0.1, 0.83, 0.88)
    p.box(0.06, 0.05, 0.88, 0.92, p.light)
    p.mast(0.92, 1, 1.6)


def cn_tower(p):
    p.cone(0.15, 0.075, 0, 0.16, roof=False)                                         # its flared foot
    p.ribs(0.15, 0.075, 0, 0.16, 3, p.dark, opacity=0.5)
    p.cone(0.075, 0.05, 0.16, 0.62, roof=False)
    p.ribs(0.075, 0.05, 0.16, 0.62, 2, p.light, opacity=0.5)
    p.cone(0.07, 0.19, 0.6, 0.625, p.dark, roof=False)                               # the main pod
    p.cone(0.19, 0.19, 0.625, 0.645, p.t["window"] if p.night else p.light, roof=False)
    p.ribs(0.19, 0.19, 0.625, 0.645, 9, p.dark, opacity=0.5)
    p.cone(0.19, 0.1, 0.645, 0.67, p.light)
    p.cone(0.045, 0.035, 0.67, 0.8, roof=False)
    p.cone(0.06, 0.06, 0.8, 0.815, p.light)                                          # the SkyPod
    p.mast(0.815, 1, 1.8)


def shanghai(p):
    n = 16
    for i in range(n):
        a, b = i / n, (i + 1) / n
        p.cone(0.28 - 0.12 * a, 0.28 - 0.12 * b, a * 0.97, b * 0.97, roof=i == n - 1)
        if p.night:
            p.cone(0.281 - 0.12 * a, 0.281 - 0.12 * a, a * 0.97 + 0.012, a * 0.97 + 0.024, p.t["window"], roof=False)
        elif i % 2 == 1:   # the sky lobbies between its zones
            p.cone(0.281 - 0.12 * b, 0.281 - 0.12 * b, b * 0.97 - 0.008, b * 0.97, p.light, roof=False)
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
        else:
            p.ribs(r, r, 0, z1, 2, p.light, x=x, y=y, opacity=0.45)
    for r, z0, z1 in ((0.1, 0.54, 0.63), (0.078, 0.63, 0.71), (0.055, 0.71, 0.78), (0.032, 0.78, 0.85)):
        p.cone(r, r, z0, z1)
        p.ribs(r, r, z0, z1, 2, p.light, opacity=0.45)
    p.mast(0.85, 1, 1.8)


def costanera(p):
    """The Gran Torre Costanera, Santiago, on the Costanera Center mall: a glass tower with rounded corners, straight up for
    a third of its height and then curving inwards to a flat top, still wide. A light stripe runs down the middle of
    each facade. Its glass catches the sky, and at night its floors light up. At the top the glass goes on above the
    last floor, and through it the white frame of the crown shows."""
    roof_z, base_z = 0.885, 0.062

    def a(z):
        f = max(0.0, (z - 0.36) / 0.64)
        return 0.27 - 0.1 * f ** 1.6

    def plan(z):
        """The floor at height z, all round: the flat sides are 0 (right), 2 (left), 4 and 6 (behind), the corners between."""
        r = a(z)
        c = r * 0.3
        return [(r, -r + c), (r, r - c), (r - c, r), (-r + c, r), (-r, r - c), (-r, -r + c), (-r + c, -r), (r - c, -r)]

    def faces(z):
        """The faces we see, from right to left: the right side, the rounded corner in two strips, the left side."""
        q = plan(z)
        r, c = a(z), a(z) * 0.3
        mid = (r - c * 0.3, r - c * 0.3)
        return [(q[0], q[1]), (q[1], mid), (mid, q[2]), (q[2], q[3])]

    def on(k, u, z, side=None):
        (xa, ya), (xb, yb) = faces(z)[k] if side is None else (plan(z)[side], plan(z)[(side + 1) % 8])
        return p.at(xa + (xb - xa) * u, ya + (yb - ya) * u, z)

    def piece(k, u0, u1, z0, z1, side=None, steps=6):
        """A piece of a face, following its curve: from u0 to u1 along it, and from z0 up to z1."""
        zs = [z0 + (z1 - z0) * i / steps for i in range(steps + 1)]
        return [on(k, u0, z, side) for z in zs] + [on(k, u1, z, side) for z in reversed(zs)]

    def slant(k, low, high, width, steps=4):
        """A band of sky reflected across a face, rising from `low` at its start to `high` at its end."""
        us = [i / steps for i in range(steps + 1)]
        return [on(k, u, low + (high - low) * u) for u in us] + [on(k, u, low + (high - low) * u + width) for u in reversed(us)]
    glass = mix(p.base, "#000000", 0.22) if p.night else mix(p.base, "#ffffff", 0.24)
    colors = (glass, mix(glass, "#000000", 0.08), mix(glass, "#000000", 0.17), mix(glass, "#000000", 0.27))
    frame = mix(glass, "#ffffff", 0.45)
    lit = p.t["window"]

    # The mall: two wide floors of shops, and a narrower one on top.
    mall = mix(p.base, "#ffffff", 0.5)
    shops = lit if p.night else mix(p.base, "#000000", 0.3)
    p.box(0.48, 0.48, 0, 0.034, mall, 0.47, 0.47)
    for z0, z1 in ((0.006, 0.014), (0.021, 0.029)):
        p.on("right", 0.481, rect(-0.44, 0.44, z0, z1), shops, 0.75)
        p.on("left", 0.471, rect(-0.45, 0.45, z0, z1), shops, 0.5)
    p.box(0.4, 0.4, 0.034, base_z, mix(mall, "#ffffff", 0.2), 0.39, 0.39)
    p.on("right", 0.401, rect(-0.36, 0.36, 0.041, 0.054), shops, 0.65)
    p.on("left", 0.391, rect(-0.37, 0.37, 0.041, 0.054), shops, 0.45)

    # The tower.
    zs = [base_z + (roof_z - base_z) * i / 24 for i in range(25)]
    p.cast([(x, y, z) for z in (base_z, 0.42, 0.7, 1) for x, y in plan(z)])
    for k, color in enumerate(colors):                                               # each face in one piece, so no seams show
        p.shape(piece(k, 0, 1, base_z, roof_z, steps=24), color)
        if k < 2:
            p.sheen(piece(k, 0, 1, base_z, roof_z, steps=24), roof_z - base_z)
    if not p.night:                                                                  # the sky, caught in the glass
        p.shape(slant(0, 0.52, 0.28, 0.13), "#ffffff", 0.13)
        p.shape(slant(0, 0.69, 0.45, 0.035), "#ffffff", 0.2)
        p.shape(slant(1, 0.28, 0.27, 0.13), "#ffffff", 0.1)
        p.shape(slant(3, 0.3, 0.48, 0.11), "#ffffff", 0.06)
    floors = max(10, min(62, int((roof_z - base_z) * p.h / 3.2)))
    tall = (roof_z - base_z) / floors
    columns = p.detail(2 * a(base_z) * 0.7, 3.0, 4, 14)
    for i in range(1, floors):                                                       # a fine line at every floor
        z = base_z + i * tall
        q = faces(z)
        p.curve([(x, y, z) for x, y in (q[0][0], q[0][1], q[1][1], q[2][1], q[3][1])], frame, 0.35, 0.28 if p.night else 0.22)
    for k, op in ((0, 0.32), (3, 0.22)):                                             # and the mullions, up its curve
        for j in range(1, columns):
            p.curve([(*[a + (b - a) * j / columns for a, b in zip(*faces(z)[k])], z) for z in zs[::3] + [roof_z]], frame, 0.4, op)
    p.curve([(*faces(z)[1][1], z) for z in zs[::3] + [roof_z]], mix(glass, "#ffffff", 0.6), 0.8, 0.8)   # the corner catches the light
    for k, op in ((0, 0.8), (3, 0.5)):                                               # the light stripe down the middle of each facade
        p.shape(piece(k, 0.455, 0.545, base_z, roof_z, steps=12), lit if p.night else mix(glass, "#ffffff", 0.6), op * (0.6 if p.night else 1))
    if p.night:                                                                      # lit floors, in broken rows
        gap = 2 * a(base_z) * 0.7 * p.k * p.cell * 0.7 / columns
        for i in range(floors):
            z = base_z + (i + 0.5) * tall
            for k, op in ((0, 0.75), (3, 0.5)):
                if (i * 7 + k * 3) % 5 < 2:
                    continue
                pattern = ((2, 2), (1, 3), (3, 1, 1, 4), (1, 2), (2, 5))[(i * 3 + k) % 5]
                p.line(on(k, 0.04, z), on(k, 0.96, z), lit, max(0.5, tall * p.h * 0.42), op, dash=" ".join(f"{gap * v:.1f}" for v in pattern))

    # The crown: above the last floor the glass goes on to the top, open to the sky, and through it shows the white frame:
    # first what is behind (the roof, the back walls from inside), then the glass in front, then the frame on it.
    white = "#ffffff" if not p.night else lit
    back = mix(glass, "#ffffff", 0.45)
    p.shape([p.at(x, y, roof_z) for x, y in plan(roof_z)], mix(glass, "#ffffff", 0.3))
    for side in (3, 4, 5, 6, 7):
        p.shape(piece(0, 0, 1, roof_z, 1, side, 3), lit if p.night else back, 0.5 if p.night else 0.9)
        posts = 4 if side % 2 == 0 else 1
        for j in range(posts):
            u0, u1 = j / posts, (j + 1) / posts
            p.line(on(0, u0, roof_z, side), on(0, u1, 1, side), white, 0.4, 0.5)
            p.line(on(0, u0, 1, side), on(0, u1, roof_z, side), white, 0.4, 0.5)
    for k, color in enumerate(colors):
        p.shape(piece(k, 0, 1, roof_z, 1, steps=3), mix(color, "#ffffff", 0.08), 0.8 if p.night else 0.85)
    for k, op in ((0, 0.9), (3, 0.7)):                                               # its frame, faint through the glass, and white in the stripe
        for j in range(4):
            u0, u1 = j / 4, (j + 1) / 4
            p.line(on(k, u0, roof_z), on(k, u1, 1), white, 0.45, op * 0.35)
            p.line(on(k, u0, 1), on(k, u1, roof_z), white, 0.45, op * 0.35)
        p.shape(piece(k, 0.455, 0.545, roof_z, 1, steps=3), white, op * 0.9)
        rungs = max(2, int((1 - roof_z) * p.h / 4))
        for j in range(rungs + 1):
            z = roof_z + (1 - roof_z) * j / rungs
            p.line(on(k, 0.44, z), on(k, 0.56, z), white, 0.5, op)
    for k in (1, 2):
        p.line(on(k, 0, roof_z), on(k, 0, 1), white, 0.5, 0.7)
    p.curve([(x, y, roof_z) for x, y in (faces(roof_z)[0][0], faces(roof_z)[0][1], faces(roof_z)[1][1], faces(roof_z)[2][1], faces(roof_z)[3][1])],
            mix(glass, "#000000", 0.2), 1.0, 0.8)                                    # the last floor
    top = faces(1)
    p.curve([(x, y, 1) for x, y in (top[0][0], top[0][1], top[1][1], top[2][1], top[3][1])], mix(glass, "#ffffff", 0.75), 1.0)


# (meters, name, drawing, its width over its height). `None` is drawn by the city itself: a house.
LANDMARKS = [
    (6, "a house", None, 1), (10, "a moai", moai, 0.6), (20, "the Great Sphinx", sphinx, 2.4), (30, "El Castillo, Chichen Itza", castillo, 1.8), (35, "an araucaria", araucaria, 0.5),
    (38, "Christ the Redeemer", christ, 0.74), (50, "the Arc de Triomphe", arch, 0.9), (56, "the Leaning Tower of Pisa", pisa, 0.29), (64, "the Cape Hatteras Lighthouse", lighthouse, 0.2),
    (67, "the Sydney Opera House", opera_house, 1.8), (73, "the Taj Mahal", taj_mahal, 1.3), (93, "the Statue of Liberty", liberty, 0.5), (96, "Big Ben", big_ben, 0.16), (111, "a Saturn V", saturn_v, 0.12),
    (116, "Hyperion, the tallest tree", redwood, 0.2), (127, "Torre Entel", entel, 0.2), (135, "the London Eye", london_eye, 0.9), (139, "the Great Pyramid", pyramid, 1.66), (169, "the Washington Monument", obelisk, 0.1),
    (184, "the Space Needle", space_needle, 0.23), (190, "the Turning Torso", turning_torso, 0.16), (241, "the Woolworth Building", woolworth, 0.25), (300, "the Gran Torre Costanera", costanera, 0.16),
    (330, "the Eiffel Tower", eiffel, 0.38), (443, "the Empire State Building", empire_state, 0.29), (508, "Taipei 101", taipei, 0.13), (553, "the CN Tower", cn_tower, 0.12), (632, "the Shanghai Tower", shanghai, 0.13),
    (828, "the Burj Khalifa", burj, 0.17),
]
WIDEST = {moai: 0.3, sphinx: 0.42, castillo: 0.46, araucaria: 0.34, christ: 0.4, arch: 0.43, pisa: 0.21, lighthouse: 0.17, opera_house: 0.46, taj_mahal: 0.47, liberty: 0.33, big_ben: 0.175, saturn_v: 0.13, redwood: 0.19,
          entel: 0.3, london_eye: 0.46, pyramid: 0.47, obelisk: 0.1, space_needle: 0.27, turning_torso: 0.17, woolworth: 0.31, eiffel: 0.45, empire_state: 0.36, taipei: 0.3, cn_tower: 0.19, shanghai: 0.28, burj: 0.45, costanera: 0.28}


def defs(t):
    """What the drawings refer to, for the SVG's <defs>: the sheen on tall faces, softer at night."""
    color, opacity = ("#aff5b4", ".16") if t["window_off"] else ("#dcf7e0", ".32")      # a green light, so the glass stays green
    return (f'<linearGradient id="cc-sheen" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{color}" stop-opacity="{opacity}"/>'
            f'<stop offset=".6" stop-color="{color}" stop-opacity="0"/></linearGradient>')


def draw(landmark, P, gx, gy, h, base, t, fog=0.0, shadows=None):
    """The drawing of a landmark `h` pixels tall, and where its tip is. Small ones are drawn narrower, to keep their proportions.
    Its shadows, if a list is given, go there: they are drawn on the ground, under everything."""
    _, _, how, ratio = landmark
    cell = abs(P(1, 0)[0] - P(0, 0)[0]) * 2
    right = 1.22 * cell * WIDEST[how] / ratio      # the height, in pixels, at which its widths are right
    pen = Pen(P, gx, gy, h, base, t, min(1, max(0.45, h / right)), fog, shadows)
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
