"""The months layout: the last N months as a town, one neighbourhood per month.

Each month is laid out like a page of a wall calendar: a street of seven lots for every week, Sunday to Saturday, and
the month's name with its total on a square at its entrance. Avenues run between the months. Time goes left to right
and away from you: the oldest month is in front on the left, this month at the back on the right, where its towers hide
nothing. Today has a crane, and the days still to come this month are lots marked out and waiting.
"""
import datetime as dt
import math

import city as C
import landmarks

LOT, STREET, AVENUE, RING, SQUARE, WALK = 1.0, 0.62, 1.3, 0.9, 1.05, 0.1   # in cells
LIFT = 1.8                                                                  # the kerb, in pixels
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December"]


def months_back(today, n):
    """The first day of each of the last n months, oldest first; the last one is this month."""
    y, m, out = today.year, today.month, []
    for _ in range(n):
        out.append(dt.date(y, m, 1))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return out[::-1]


def month_end(first):
    return (first.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)


def column(d):
    return (d.weekday() + 1) % 7          # Sunday first, as on GitHub


class Town:
    """Where everything goes, in cells: x to the right and towards you, y to the left and towards you."""

    def __init__(self, today, n):
        self.firsts = months_back(today, n)
        self.cols = n if n <= 3 else math.ceil(math.sqrt(n))
        self.rows = math.ceil(n / self.cols)
        self.weeks = [(column(f) + month_end(f).day + 6) // 7 for f in self.firsts]
        self.depth = [max(self.weeks[i] for i in range(n) if i // self.cols == r) for r in range(self.rows)]
        self.top = {}
        y = RING
        for r in reversed(range(self.rows)):              # row 0 is the front one: the oldest months
            self.top[r] = y
            y += self.block_depth(r)
            if r:
                y += AVENUE
        self.X = 2 * RING + self.cols * 7 + (self.cols - 1) * AVENUE
        self.Y = y + RING

    def block_depth(self, r):
        d = self.depth[r]
        return d * LOT + (d - 1) * STREET + STREET + SQUARE

    def origin(self, i):
        return RING + (i % self.cols) * (7 + AVENUE), self.top[i // self.cols]

    def index(self, d):
        return next(i for i, f in enumerate(self.firsts) if (f.year, f.month) == (d.year, d.month))

    def lot(self, d):
        """The back corner of a day's lot."""
        i = self.index(d)
        ox, oy = self.origin(i)
        w = (column(self.firsts[i]) + d.day - 1) // 7
        j = self.depth[i // self.cols] - self.weeks[i] + w   # as on a wall calendar: the first week at the back, the last
        return ox + column(d), oy + j * (LOT + STREET)       # one in front, by the month's square

    def square(self, i):
        """The month's square, in front of its first week: x0, y0, x1, y1."""
        ox, oy = self.origin(i)
        d = self.depth[i // self.cols]
        y0 = oy + d * LOT + (d - 1) * STREET + STREET
        return ox, y0, ox + 7, y0 + SQUARE

    def avenues(self):
        """The middle line of every avenue and of the ring road: ('x', y) runs along x, ('y', x) along y."""
        out = [("x", RING / 2), ("x", self.Y - RING / 2), ("y", RING / 2), ("y", self.X - RING / 2)]
        for c in range(1, self.cols):
            out.append(("y", RING + c * 7 + (c - 0.5) * AVENUE))
        for r in range(1, self.rows):
            out.append(("x", self.top[r - 1] - AVENUE / 2))
        return out


class Lifted:
    """The projection with the kerb's height added, so houses and landmarks stand on their lots."""

    def __init__(self, iso, lift):
        self.w, self.h, self.iso, self.lift = iso.w, iso.h, iso, lift

    def p(self, x, y, z=0):
        return self.iso.p(x, y, z + self.lift)


def poly(P, pts, fill, extra=""):
    return C.polygon([P(*q) for q in pts], fill, extra)


def rect(x0, y0, x1, y1, z=0):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


def chamfer(x0, y0, x1, y1, k, z=0):
    """A rectangle with cut corners, which reads as a rounded one."""
    return [(x0 + k, y0, z), (x1 - k, y0, z), (x1, y0 + k, z), (x1, y1 - k, z), (x1 - k, y1, z), (x0 + k, y1, z),
            (x0, y1 - k, z), (x0, y0 + k, z)]


def palette(t):
    night = bool(t["window_off"])
    g = t["ground"][0]
    if night:
        return dict(asphalt="#0f141b", walk=C.mix(g, "#ffffff", 0.07), kerb="#0a0e13", lot=C.mix(g, "#ffffff", 0.03),
                    line=C.mix(g, "#ffffff", 0.28), side=("#0b0f14", "#090c10"),
                    grass=t["grass"], shore=C.mix(t["grass"], "#000000", 0.35), steel="#c9d1d9",
                    square=C.mix(g, "#ffffff", 0.1), dash=C.mix(g, "#ffffff", 0.4), park="#141920", stall=C.mix(g, "#ffffff", 0.22))
    return dict(asphalt="#cdd4db", walk="#eef1f4", kerb="#b4bdc7", lot="#fbfcfd", line="#ffffff", side=("#c3cbd3", "#b3bcc6"), grass=t["grass"], shore=C.mix(t["grass"], "#000000", 0.12),
                steel="#3d444d", square="#f3f5f7", dash="#8c959f", park="#dde2e7", stall="#ffffff")


def tree_defs(iso, t):
    """Trees, cars and street lamps are drawn once here and placed with <use>."""
    w = iso.w
    night = bool(t["window_off"])
    leaf = t["tree"]
    dark, light = C.mix(leaf, "#000000", 0.3), C.mix(leaf, "#ffffff", 0.25 if night else 0.3)
    trunk = t["trunk"]
    r = w * 0.13
    s = [f'<g id="cc-tree"><line x1="0" y1="0" x2="0" y2="{-r * 1.4:.1f}" stroke="{trunk}" stroke-width="1.3"/>'
         f'<circle cx="0" cy="{-r * 1.9:.1f}" r="{r:.1f}" fill="{dark}"/>'
         f'<circle cx="{-r * 0.18:.1f}" cy="{-r * 2.05:.1f}" r="{r * 0.8:.1f}" fill="{leaf}"/>'
         f'<circle cx="{r * 0.3:.1f}" cy="{-r * 2.3:.1f}" r="{r * 0.42:.1f}" fill="{light}"/></g>']
    q = r * 0.72
    s.append(f'<g id="cc-small"><line x1="0" y1="0" x2="0" y2="{-q * 1.3:.1f}" stroke="{trunk}" stroke-width="1.1"/>'
             f'<circle cx="0" cy="{-q * 1.9:.1f}" r="{q:.1f}" fill="{dark}"/>'
             f'<circle cx="{-q * 0.18:.1f}" cy="{-q * 2.05:.1f}" r="{q * 0.8:.1f}" fill="{leaf}"/>'
             f'<circle cx="{q * 0.3:.1f}" cy="{-q * 2.3:.1f}" r="{q * 0.42:.1f}" fill="{light}"/></g>')
    k = r * 0.7
    s.append(f'<g id="cc-shrub"><circle cx="0" cy="{-k * 0.8:.1f}" r="{k:.1f}" fill="{dark}"/>'
             f'<circle cx="{-k * 0.15:.1f}" cy="{-k:.1f}" r="{k * 0.75:.1f}" fill="{leaf}"/></g>')
    c = w * 0.1                                                   # a conifer: two stacked triangles
    s.append(f'<g id="cc-pine"><line x1="0" y1="0" x2="0" y2="{-c:.1f}" stroke="{trunk}" stroke-width="1.2"/>'
             f'<polygon points="{-c:.1f},{-c * 0.8:.1f} {c:.1f},{-c * 0.8:.1f} 0,{-c * 3.4:.1f}" fill="{dark}"/>'
             f'<polygon points="0,{-c * 0.8:.1f} {c:.1f},{-c * 0.8:.1f} 0,{-c * 3.4:.1f}" fill="{leaf}"/></g>')
    # Cars, along x and along y: a body and a cabin, with lights at night.
    for axis in "xy":
        P = lambda x, y, z=0: ((x - y) * w / 2, (x + y) * w / 4 - z)   # noqa: E731
        L, W2, H = 0.17, 0.075, 3.2
        if axis == "y":
            body = [(-W2, -L), (W2, -L), (W2, L), (-W2, L)]
        else:
            body = [(-L, -W2), (L, -W2), (L, W2), (-L, W2)]
        bx0, by0 = min(p[0] for p in body), min(p[1] for p in body)
        bx1, by1 = max(p[0] for p in body), max(p[1] for p in body)
        # Cars are grey, never green: green is for the days.
        for name, paint in (("a", "#ffffff" if not night else "#8b949e"), ("b", "#d0d7de" if not night else "#6e7681"),
                            ("c", "#6e7681" if not night else "#484f58")):
            right, left, roof = paint, C.mix(paint, "#000000", 0.25), C.mix(paint, "#ffffff", 0.15)
            parts = [C.polygon([P(bx1, by0), P(bx1, by1), P(bx1, by1, H), P(bx1, by0, H)], right),
                     C.polygon([P(bx0, by1), P(bx1, by1), P(bx1, by1, H), P(bx0, by1, H)], left),
                     C.polygon([P(bx0, by0, H), P(bx1, by0, H), P(bx1, by1, H), P(bx0, by1, H)], roof)]
            if axis == "x":
                cx0, cx1, cy0, cy1 = bx0 + 0.07, bx1 - 0.08, by0 + 0.01, by1 - 0.01
            else:
                cx0, cx1, cy0, cy1 = bx0 + 0.01, bx1 - 0.01, by0 + 0.07, by1 - 0.08
            glass = "#c9d1d9" if not night else "#30363d"
            parts += [C.polygon([P(cx1, cy0, H), P(cx1, cy1, H), P(cx1, cy1, H + 2.2), P(cx1, cy0, H + 2.2)], glass),
                      C.polygon([P(cx0, cy1, H), P(cx1, cy1, H), P(cx1, cy1, H + 2.2), P(cx0, cy1, H + 2.2)], C.mix(glass, "#000000", 0.2)),
                      C.polygon([P(cx0, cy0, H + 2.2), P(cx1, cy0, H + 2.2), P(cx1, cy1, H + 2.2), P(cx0, cy1, H + 2.2)], roof)]
            if night:                                               # headlights at the front, which is towards us
                fx, fy = (P(bx1, (by0 + by1) / 2, 1.6) if axis == "x" else P((bx0 + bx1) / 2, by1, 1.6))
                parts.append(f'<circle cx="{fx:.1f}" cy="{fy:.1f}" r="1.1" fill="#f0f6fc"/>')
            s.append(f'<g id="cc-car{axis}{name}">' + "".join(parts) + "</g>")
    lamp = C.mix(t["ground"][0], "#ffffff" if night else "#000000", 0.35)
    s.append(f'<g id="cc-lamp"><line x1="0" y1="0" x2="0" y2="-11" stroke="{lamp}" stroke-width="0.9"/>'
             f'<line x1="0" y1="-11" x2="2.5" y2="-10" stroke="{lamp}" stroke-width="0.9"/>'
             + (f'<circle cx="2.6" cy="-9.6" r="1.3" fill="{t["window"]}"/>' if night else "") + "</g>")
    if not night:
        s.append('<radialGradient id="cc-glow"><stop offset="0" stop-color="#dafbe1" stop-opacity=".9"/>'
                 '<stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>')
    if night:
        s.append('<radialGradient id="cc-pool"><stop offset="0" stop-color="#e6ffd9" stop-opacity=".3"/>'
                 '<stop offset="1" stop-color="#e6ffd9" stop-opacity="0"/></radialGradient>')
    return "".join(s)


def use(name, X, Y):
    return f'<use href="#{name}" x="{X:.1f}" y="{Y:.1f}"/>'


def crane(P, x, y, h, color, night):
    """A tower crane at (x, y), `h` pixels to the jib: a lattice mast, a jib over the lot with its trolley, hook and a
    beam hanging from it, the counter-jib with its weight, and the peak with its ties."""
    s = []
    a = 0.075                                               # half the width of the mast
    thin, thick = 0.55, 1.1
    n = max(4, int(h / 6))
    # The two faces we see, each with its X bracing.
    for (ax, ay), (bx, by) in (((x + a, y - a), (x + a, y + a)), ((x - a, y + a), (x + a, y + a))):
        for k in range(n):
            z0, z1 = h * k / n, h * (k + 1) / n
            s.append(C.line(P(ax, ay, z0), P(bx, by, z1), color, thin))
            s.append(C.line(P(bx, by, z0), P(ax, ay, z1), color, thin))
    for cx, cy in ((x + a, y - a), (x + a, y + a), (x - a, y + a)):
        s.append(C.line(P(cx, cy, 0), P(cx, cy, h), color, thick))
    # The jib (along x, over the lot) and the counter-jib: a flat truss of two chords with a zigzag between them.
    jib, back, rise = 1.75, 0.6, 4.5
    s.append(C.line(P(x - back, y, h), P(x + jib, y, h), color, thick))
    s.append(C.line(P(x - back, y, h + rise), P(x + jib, y, h + rise * 0.3), color, thin * 1.4))
    steps = 12
    for k in range(steps):
        u0, u1 = -back + (jib + back) * k / steps, -back + (jib + back) * (k + 1) / steps
        z = lambda u: h + rise * (1 - 0.7 * max(0.0, u) / jib) if u > 0 else h + rise      # noqa: E731
        s.append(C.line(P(x + u0, y, h), P(x + u1, y, z(u1)), color, thin))
    # The counterweight, a dark block at the back end.
    wx = x - back
    s.append(C.polygon([P(wx, y - 0.07, h - 5), P(wx + 0.18, y - 0.07, h - 5), P(wx + 0.18, y - 0.07, h + 1), P(wx, y - 0.07, h + 1)], C.mix(color, "#000000", 0.3)))
    s.append(C.polygon([P(wx + 0.18, y - 0.07, h - 5), P(wx + 0.18, y + 0.07, h - 5), P(wx + 0.18, y + 0.07, h + 1), P(wx + 0.18, y - 0.07, h + 1)], color))
    # The peak over the mast, with ties to both ends.
    peak = h + 13
    s.append(C.line(P(x, y, h), P(x, y, peak), color, thick))
    s.append(C.line(P(x, y, peak), P(x + jib * 0.72, y, h + rise * 0.5), color, thin))
    s.append(C.line(P(x, y, peak), P(x - back, y, h + rise), color, thin))
    # The cab, just under the jib on the side we see.
    s.append(C.polygon([P(x + a, y - a, h - 4.5), P(x + a + 0.13, y - a, h - 4.5), P(x + a + 0.13, y - a, h - 0.5), P(x + a, y - a, h - 0.5)],
                       "#e6edf3" if night else C.mix(color, "#ffffff", 0.75)))
    # The trolley, the hook and a beam on its way up.
    hx, low = x + jib * 0.6, h * 0.5
    s.append(C.line(P(hx, y, h), P(hx, y, low + 3), color, thin))
    s.append(C.polygon([P(hx - 0.2, y - 0.025, low), P(hx + 0.2, y - 0.025, low), P(hx + 0.2, y - 0.025, low + 2.4), P(hx - 0.2, y - 0.025, low + 2.4)], C.mix(color, "#000000", 0.1)))
    s.append(C.line(P(hx - 0.16, y, low + 2.4), P(hx, y, low + 6), color, thin))
    s.append(C.line(P(hx + 0.16, y, low + 2.4), P(hx, y, low + 6), color, thin))
    if night:                                               # a light on the peak and one on the tip of the jib
        for q in (P(x, y, peak), P(x + jib, y, h + 1)):
            s.append(f'<circle cx="{q[0]:.1f}" cy="{q[1]:.1f}" r="1.5" fill="#f0f6fc"/>')
    return s, P(x, y, peak)


def ground_text(iso, x, y, text, size, fill, family, weight, opacity=1.0, anchor="start"):
    """Text painted on the ground, along x: it lies flat, like the words on a square."""
    w = iso.w
    k = 1 / (w * math.sqrt(5) / 4)                         # one unit of text is one pixel along the ground
    a, b, c, d = w / 2 * k, w / 4 * k, -w / 2 * k, w / 4 * k
    X, Y = iso.p(x, y)
    op = f' fill-opacity="{opacity}"' if opacity < 1 else ""
    return (f'<text transform="matrix({a:.4f} {b:.4f} {c:.4f} {d:.4f} {X:.1f} {Y:.1f})" font-family="{family}" '
            f'font-weight="{weight}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"{op}>{text}</text>')


def draw(days, e, today, t, css, meters, power, n=6):
    night = bool(t["window_off"])
    town = Town(today, n)
    width, height = 860, 640
    span = town.X + town.Y
    iso = C.Iso(2 * 812 / span)
    up = Lifted(iso, LIFT)
    P, Q = iso.p, up.p
    pal = palette(t)
    counts = dict(days)
    first = town.firsts[0]
    shown = [(d, c) for d, c in days if d >= first]
    peak = max((c for _, c in shown), default=0) or 1

    drawing = []
    X, Y = town.X, town.Y
    thick = 12
    # The slab: two sides and the top, which is the asphalt of every street.
    drawing.append(poly(P, [(X, 0, 0), (X, Y, 0), (X, Y, -thick), (X, 0, -thick)], pal["side"][0]))
    drawing.append(poly(P, [(0, Y, 0), (X, Y, 0), (X, Y, -thick), (0, Y, -thick)], pal["side"][1]))
    turf = C.mix(t["grass"], "#000000", 0.08 if night else 0.18)
    drawing.append(poly(P, [(X, 0, 0), (X, Y, 0), (X, Y, -3), (X, 0, -3)], turf))
    drawing.append(poly(P, [(0, Y, 0), (X, Y, 0), (X, Y, -3), (0, Y, -3)], C.mix(turf, "#000000", 0.15)))
    drawing.append(poly(P, rect(0, 0, X, Y), pal["asphalt"]))
    # The outer edge: a pavement all round.
    e0 = 0.16
    for pts in (rect(0, 0, X, e0), rect(0, Y - e0, X, Y), rect(0, 0, e0, Y), rect(X - e0, 0, X, Y)):
        drawing.append(poly(P, pts, pal["walk"]))

    def block(x0, y0, x1, y1, fill=None):
        """A raised block of pavement: its kerb on the two sides we see, then its top."""
        out = [poly(P, [(x1, y0, 0), (x1, y1, 0), (x1, y1, LIFT), (x1, y0, LIFT)], pal["kerb"]),
               poly(P, [(x0, y1, 0), (x1, y1, 0), (x1, y1, LIFT), (x0, y1, LIFT)], C.mix(pal["kerb"], "#000000", 0.08)),
               poly(Q, rect(x0, y0, x1, y1), fill or pal["walk"])]
        return out

    # Road markings: a dashed middle line on every avenue and on the ring road, broken at the crossings.
    crossings_x = [RING / 2, X - RING / 2] + [RING + c * 7 + (c - 0.5) * AVENUE for c in range(1, town.cols)]
    crossings_y = [RING / 2, Y - RING / 2] + [town.top[r - 1] - AVENUE / 2 for r in range(1, town.rows)]
    for axis, at in town.avenues():
        stops = crossings_x if axis == "x" else crossings_y
        length = X if axis == "x" else Y
        u = 0.5
        while u < length - 0.5:
            if all(abs(u + 0.12 - s0) > 0.7 for s0 in stops):
                a0, a1 = (u, at), (u + 0.24, at)
                if axis == "y":
                    a0, a1 = (at, u), (at, u + 0.24)
                drawing.append(C.line(P(*a0), P(*a1), pal["line"], 1.0))
            u += 0.5

    lots = {}
    for d in (first + dt.timedelta(days=k) for k in range((month_end(town.firsts[-1]) - first).days + 1)):
        lots[d] = town.lot(d)

    objects = []          # (depth, svg parts): drawn back to front
    shadows = []

    def plant(x, y, kind="cc-tree", size=1.0):
        """A tree (or a shrub, or a pine) standing at (x, y) on the pavement, with its shadow."""
        X0, Y0 = Q(x, y)
        objects.append((x + y, [use(kind, X0, Y0)]))
        k = 9 * size
        cx, cy = P(x + landmarks.SUN[0] / iso.w * k, y + landmarks.SUN[1] / iso.w * k)
        shadows.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{iso.w * 0.13 * size:.1f}" ry="{iso.w * 0.065 * size:.1f}"/>')

    # Blocks: one per week of each month, and the month's square in front. A row that a month does not use is a garden.
    for i, f in enumerate(town.firsts):
        ox, oy = town.origin(i)
        D = town.depth[i // town.cols]
        for j in range(D):
            y0 = oy + j * (LOT + STREET)
            garden = j < D - town.weeks[i]
            drawing += block(ox - WALK, y0 - WALK, ox + 7 + WALK, y0 + 1 + WALK, pal["grass"] if garden else None)
            if garden:
                for k in range(7):
                    plant(ox + k + 0.5, y0 + (0.3 if k % 2 else 0.7), "cc-pine" if k % 3 == 1 else "cc-tree")
        sx0, sy0, sx1, sy1 = town.square(i)
        drawing += block(sx0 - WALK, sy0 - WALK, sx1 + WALK, sy1 + WALK, pal["square"])
        for k in range(6):                                  # a row of trees along the back of the square
            plant(sx0 + 0.6 + k * 1.16, sy0 + 0.04, "cc-small", 0.75)

    # Where the last row of months is short, the town has a park.
    for i in range(n, town.cols * town.rows):
        ox, oy = town.origin(i)
        y1 = oy + town.block_depth(i // town.cols)
        drawing += block(ox - WALK, oy - WALK, ox + 7 + WALK, y1 + WALK, pal["grass"])
        cx, cy, rx, ry = ox + 3.5, (oy + y1) / 2, 1.6, (y1 - oy) * 0.2
        for grow, fill in ((0.12, pal["shore"]), (0.0, t["water"])):
            drawing.append(poly(Q, [(cx + (rx + grow) * math.cos(2 * math.pi * a / 24) * (1 + 0.08 * math.sin(3 * a)),
                                     cy + (ry + grow) * math.sin(2 * math.pi * a / 24) * (1 + 0.08 * math.sin(3 * a)), 0) for a in range(24)], fill))
        k = 0
        for gy in range(int((y1 - oy) / 0.8)):
            for gx in range(9):
                x, y = ox + 0.4 + gx * 0.78 + (gy % 2) * 0.39, oy + 0.4 + gy * 0.8
                if x < ox + 7 - 0.2 and y < y1 - 0.2 and ((x - cx) / (rx + 0.45)) ** 2 + ((y - cy) / (ry + 0.45)) ** 2 > 1:
                    k += 1
                    if k % 3:
                        plant(x, y, "cc-pine" if k % 5 == 0 else "cc-tree")

    # Lots: a built day has a paved lot; an empty one is a park, and three or more in a row make a pond among trees.
    built = {d for d, c in shown if c}
    lot_fill = pal["lot"]
    for d, (x0, y0) in lots.items():
        if d > today:
            drawing.append(poly(Q, rect(x0 + .1, y0 + .1, x0 + .9, y0 + .9), "none",
                                f' stroke="{pal["dash"]}" stroke-width="1" stroke-dasharray="3 2"'))
        elif d in built:
            drawing.append(poly(Q, rect(x0 + .05, y0 + .05, x0 + .95, y0 + .95), lot_fill,
                                f' stroke="{C.mix(pal["walk"], "#000000", 0.1)}" stroke-width=".6"'))
    # The cells of a week that belong to the month before or after: car parks, as a wall calendar leaves them blank.
    for i, f in enumerate(town.firsts):
        ox, oy = town.origin(i)
        D = town.depth[i // town.cols]
        for w in range(town.weeks[i]):
            j = D - town.weeks[i] + w
            y0 = oy + j * (LOT + STREET)
            for col in range(7):
                d = f + dt.timedelta(days=w * 7 + col - column(f))
                if d.month == f.month:
                    continue
                x0 = ox + col
                drawing.append(poly(Q, rect(x0 + .05, y0 + .05, x0 + .95, y0 + .95), pal["park"]))
                for k in range(4):
                    xx = x0 + 0.08 + k * 0.28
                    drawing.append(C.line(Q(xx, y0 + 0.1), Q(xx, y0 + 0.5), pal["stall"], 0.8))
                v = C.variant(d)
                for k in range(3):
                    if (v >> (2 * k)) % 4 == 0:
                        Xc, Yc = Q(x0 + 0.22 + k * 0.28, y0 + 0.3)
                        objects.append((x0 + y0 + 0.5, [use("cc-cary" + "abc"[(v >> (6 + k)) % 3], Xc, Yc)]))
        # Zebra crossings where each street of the month meets the avenues.
        for j in range(D):
            ya = oy + j * (LOT + STREET) + 1 + WALK
            yb = ya + STREET - 2 * WALK
            for xa in (ox + 0.02, ox + 7 - 0.26):
                for k in range(5):
                    yy = ya + 0.05 + k * (yb - ya - 0.1) / 4
                    drawing.append(C.line(P(xa, yy), P(xa + 0.24, yy), pal["line"], 1.3))

    # Empty days, in runs along each week.
    empty = sorted(d for d in lots if d <= today and d not in built)
    runs, run = [], []
    for d in empty:
        if run and (d - run[-1]).days == 1 and lots[d][1] == lots[run[-1]][1]:
            run.append(d)
        else:
            if run:
                runs.append(run)
            run = [d]
    if run:
        runs.append(run)
    for run in runs:
        xs = [lots[d][0] for d in run]
        y0 = lots[run[0]][1]
        x0, x1 = min(xs), max(xs) + 1
        v = C.variant(run[0])
        drawing.append(poly(Q, rect(x0 + .05, y0 + .05, x1 - .05, y0 + .95), pal["grass"]))
        pond = None
        if len(run) >= 3:  # a pond with an uneven shore, up to three lots long, somewhere along the run
            length = min(3.0, len(run) - 1.2)
            cx = x0 + 0.6 + length / 2 + (v % 7) / 7 * (len(run) - 1.2 - length)
            pond = (cx, length / 2)
            for grow, fill in ((0.09, pal["shore"]), (0.0, t["water"])):
                pts = []
                for a in range(18):
                    ang = 2 * math.pi * a / 18
                    wob = 1 + 0.1 * math.sin(3 * ang + v % 5) + 0.06 * math.cos(5 * ang + v % 3)
                    pts.append((cx + (length / 2 + grow) * math.cos(ang) * wob, y0 + 0.5 + (0.33 + grow) * math.sin(ang) * wob, 0))
                drawing.append(poly(Q, pts, fill))
            for k in range(2):
                u = cx - length / 4 + k * length / 2.6
                drawing.append(C.line(Q(u - 0.1, y0 + 0.47 + k * 0.08), Q(u + 0.12, y0 + 0.43 + k * 0.08), t["wave"], 1.0))
        for d in run:
            lx, ly = lots[d]
            vd = C.variant(d)
            spots = [(0.3, 0.35), (0.68, 0.62), (0.32, 0.72), (0.7, 0.28)][: 2 + vd % 3]
            for k, (sx, sy) in enumerate(spots):
                x, y = lx + sx, ly + sy
                if pond and abs(x - pond[0]) < pond[1] + 0.18:
                    continue
                plant(x, y, "cc-pine" if (vd >> (3 + k)) % 4 == 0 else "cc-tree")

    # The month's name and its total, on its square.
    totals = {}
    for d, c in shown:
        totals[(d.year, d.month)] = totals.get((d.year, d.month), 0) + c
    labels = []
    names = [(MONTH_NAMES[f.month - 1] + (f" {f.year}" if f.month == 1 else ""), C.thousands(totals.get((f.year, f.month), 0)))
             for i, f in enumerate(town.firsts)]
    room = 6.5 * iso.w * math.sqrt(5) / 4                    # the square's length, in pixels along the ground
    size = min(19, iso.w * 0.5, *(room / (0.58 * len(a) + 0.6 * 0.72 * len(b) + 1) for a, b in names))
    for i, (name, total) in enumerate(names):                # one size for all, the largest that fits the longest
        sx0, sy0, sx1, sy1 = town.square(i)
        labels.append(ground_text(up, sx0 + 0.25, sy0 + 0.72, name, f"{size:.1f}", t["text"], "Bric", 800, 0.85))
        labels.append(ground_text(up, sx1 - 0.25, sy0 + 0.72, total, f"{size * 0.72:.1f}", t["muted"], "Int", 600, anchor="end"))
    drawing += labels

    # Street lamps along the avenues, and cars on them.
    lamps, cars = [], []
    for axis, at in town.avenues():
        length = X if axis == "x" else Y
        stops = crossings_x if axis == "x" else crossings_y
        u = 1.2
        seed = (C.variant(today) >> (7 * len(cars) % 90)) & 0xFFFF
        while u < length - 1:
            if all(abs(u - s0) > 0.9 for s0 in stops):
                seed = (seed * 1103515245 + 12345) % 2 ** 31
                if seed % 3 == 0:
                    lane = -0.22 if (seed >> 8) % 2 else 0.22
                    if axis == "x" and at > Y - RING:      # in front of the squares, only the outer lane
                        lane = 0.12
                    cars.append((axis, at + lane, u, "abc"[(seed >> 10) % 3]))
            u += 0.9
    for axis, at, u, color in cars:
        x, y = (u, at) if axis == "x" else (at, u)
        Xc, Yc = P(x, y)
        objects.append((x + y, [use(f"cc-car{axis}{color}", Xc, Yc)]))
        if night:
            fx, fy = (x + 0.45, y) if axis == "x" else (x, y + 0.45)
            Xf, Yf = P(fx, fy)
            drawing.append(f'<ellipse cx="{Xf:.1f}" cy="{Yf:.1f}" rx="{iso.w * 0.2:.1f}" ry="{iso.w * 0.1:.1f}" fill="url(#cc-pool)"/>')
    # Lamps on the pavement at the corners of every block on the avenues.
    for i, f in enumerate(town.firsts):
        ox, oy = town.origin(i)
        D = town.depth[i // town.cols]
        for j in range(D + 1):
            y0 = oy + j * (LOT + STREET) if j < D else town.square(i)[1]
            for lx in (ox - WALK / 2, ox + 7 + WALK / 2):
                ly = y0 + 0.5
                lamps.append((lx, ly))
    for lx, ly in lamps:
        Xl, Yl = Q(lx, ly)
        objects.append((lx + ly, [use("cc-lamp", Xl, Yl)]))
        if night:
            Xp, Yp = P(lx + 0.12, ly)
            drawing.append(f'<ellipse cx="{Xp:.1f}" cy="{Yp:.1f}" rx="{iso.w * 0.42:.1f}" ry="{iso.w * 0.21:.1f}" fill="url(#cc-pool)"/>')

    # The days themselves.
    real = {d: landmarks.nearest(c, C.variant(d)) for d, c in shown if c} if meters else {}
    top = max((m[0] for m in real.values()), default=1)
    label = None
    depth = max(1.0, X + Y - 2)
    for d, c in shown:
        if not c:
            continue
        gx, gy = lots[d]
        level = min(3, int(4 * c / peak - 1e-9))
        fog = 0.14 * max(0.0, 1 - (gx + gy) / depth)
        parts = []
        if meters:
            m, _, how, _ = real[d]
            h = max(9, 210 * (m / top) ** power)
            base = t["greens"][min(3, int(4 * (c / peak) ** 0.5))]
            if h > 40:  # a plaza under the big ones
                ff = min(1.0, (h - 40) / 120)
                r, z = 0.36 + 0.1 * ff, 1 + 2.5 * ff
                parts += C.prism(Q, gx + 0.5 - r, gy + 0.5 - r, gx + 0.5 + r, gy + 0.5 + r, 0, z, pal["walk"], {"window_off": None}, 0)
            if how:
                p2, tip = landmarks.draw(real[d], Q, gx, gy, h, base, t, fog, shadows)
                parts += p2
            else:
                parts += C.house(up, gx, gy, h, C.mix(base, t["background"], fog), t, C.variant(d), detail=True)
                tip = Q(gx + 0.5, gy + 0.5, h)
                sx, sy = landmarks.SUN[0] / iso.w, landmarks.SUN[1] / iso.w
                z = max(6.0, h * 0.55) + max(6.0, h * 0.5) * 0.6
                shadows.append(landmarks.shadow_polygon([Q(x, y) for x in (gx + 0.2, gx + 0.8) for y in (gy + 0.2, gy + 0.8)]
                                                        + [Q(x + sx * z, y + sy * z) for x in (gx + 0.2, gx + 0.8) for y in (gy + 0.2, gy + 0.8)]))
        elif d == e["best_date"]:
            parts, tip = C.tower(up, gx, gy, 165 * 1.15, t)
        else:
            h = 6 + (165 * 0.82 - 6) * (c / peak) ** 0.8
            parts = (C.house if h < 22 else C.building)(up, gx, gy, h, t["greens"][level], t, C.variant(d))
            tip = Q(gx + 0.5, gy + 0.5, h)
        if d == e["best_date"]:
            label = tip
        objects.append((gx + gy + 1, parts))
    # Today: a crane, as the day is not over.
    today_tag = None
    if today in lots:
        gx, gy = lots[today]
        c = counts.get(today, 0)
        h_today = 0
        if c and meters:
            h_today = max(9, 210 * (real[today][0] / top) ** power)
        elif c:
            h_today = 6 + (165 * 0.82 - 6) * (c / peak) ** 0.8
        parts, today_tag = crane(Q, gx + 0.14, gy + 0.14, max(56, h_today + 26), pal["steel"], night)
        objects.append((gx + gy + 0.3, parts))

    objects.sort(key=lambda o: o[0])
    under = len(drawing)
    for _, parts in objects:
        drawing += parts
    if shadows:
        ground = " ".join(f"{x:.1f},{y:.1f}" for x, y in (P(0, 0), P(X, 0), P(X, Y), P(0, Y)))
        drawing[under:under] = [f'<clipPath id="cc-ground"><polygon points="{ground}"/></clipPath>'
                                f'<g clip-path="url(#cc-ground)" fill="#000000" opacity="{".5" if night else ".16"}">'
                                + "".join(shadows) + "</g>"]

    # Framing: the town under the figures, centred.
    xs, ys = [], []
    for s in drawing:
        if "points=" in s and not s.startswith("<clipPath"):
            for pair in s.split('points="')[1].split('"')[0].split():
                a, b = map(float, pair.split(","))
                xs.append(a); ys.append(b)
    area_x0, area_x1, area_y0, area_y1 = 24, width - 24, 150, height - 34
    if label:
        ys.append(label[1] - 46)
        xs.append(label[0] + 200)
    scale = min(1.6, (area_x1 - area_x0) / (max(xs) - min(xs)), (area_y1 - area_y0) / (max(ys) - min(ys)))
    dx = area_x0 + (area_x1 - area_x0 - scale * (max(xs) - min(xs))) / 2 - scale * min(xs)
    dy = area_y0 + (area_y1 - area_y0 - scale * (max(ys) - min(ys))) / 2 - scale * min(ys)

    sky = []
    to_card = lambda q: (dx + scale * q[0], dy + scale * q[1])      # noqa: E731
    if night:  # stars, only in the sky behind the town and away from the words
        (lx, ly), (tx, ty), (rx, ry) = to_card(P(0, Y)), to_card(P(0, 0)), to_card(P(X, 0))
        box = (to_card(label)[0] - 10, to_card(label)[1] - 60, to_card(label)[0] + 240, to_card(label)[1]) if label else None
        seed = 11
        for _ in range(160):
            seed = (seed * 1103515245 + 12345) % 2 ** 31
            x, y, r = 24 + (seed % 812), 140 + (seed >> 10) % 330, 0.5 + (seed >> 20) % 7 / 10
            edge = ly + (ty - ly) * (x - lx) / (tx - lx) if x < tx else ty + (ry - ty) * (x - tx) / (rx - tx)
            if y < edge - 14 and not (box and box[0] < x < box[2] and box[1] < y < box[3]) and len(sky) < 55:
                sky.append(f'<circle cx="{x}" cy="{y}" r="{r:.1f}" fill="#c9d1d9" fill-opacity="{0.25 + (seed >> 15) % 5 / 10:.2f}"/>')
    else:      # by day, a soft green light behind the town
        cx, cy = dx + scale * (min(xs) + max(xs)) / 2, dy + scale * (min(ys) + max(ys)) / 2
        sky.append(f'<ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="{scale * (max(xs) - min(xs)) * 0.6:.0f}" ry="{scale * (max(ys) - min(ys)) * 0.5:.0f}" fill="url(#cc-glow)"/>')

    months_word = f"{n} months" if n > 1 else "month"
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
         f'aria-label="My last {months_word} on GitHub: {C.thousands(e["total"])} contributions, as a town with a neighbourhood for each month">',
         f"<defs><style>{css}</style>{landmarks.defs(t) if meters else ''}{tree_defs(iso, t)}</defs>",
         f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="14" fill="{t["background"]}" stroke="{t["border"]}"/>',
         *sky,
         f'<g transform="translate({dx:.1f},{dy:.1f})' + (f' scale({scale:.3f})' if abs(scale - 1) > 1e-3 else "") + '">', *drawing]
    if label:
        ex, ey = label
        k = 1 / scale
        s.append(C.line((ex, ey - 4), (ex + 26 * k, ey - 26 * k), t["muted"], 0.8 * k))
        s.append(f'<text x="{ex + 30 * k:.1f}" y="{ey - 30 * k:.1f}" font-family="Int" font-weight="600" '
                 f'font-size="{12 * k:.2f}" fill="{t["text"]}">{C.thousands(e["best"])} in a day · {C.short_date(e["best_date"])}</text>')
        if meters:
            m, name = real[e["best_date"]][:2]
            s.append(f'<text x="{ex + 30 * k:.1f}" y="{ey - 30 * k + 15 * k:.1f}" font-family="Int" font-size="{11 * k:.2f}" fill="{t["muted"]}">{name}, {m} m</text>')
    if today_tag:  # a tag on the crane's peak, like the one on the record day
        tx, ty = today_tag
        k = 1 / scale
        side = 1
        if label and -40 * k < label[0] - tx < 240 * k and abs(label[1] - ty) < 50 * k:
            side = -1                                       # the record's tag is there: this one goes to the left
        s.append(C.line((tx, ty - 2 * k), (tx + side * 12 * k, ty - 14 * k), t["muted"], 0.8 * k))
        left = tx + 12 * k if side > 0 else tx - 52 * k
        s.append(f'<rect x="{left:.1f}" y="{ty - 24 * k:.1f}" width="{40 * k:.1f}" height="{17 * k:.1f}" rx="{8.5 * k:.1f}" '
                 f'fill="{t["background"]}" stroke="{t["border"]}" stroke-width="{k:.2f}"/>')
        s.append(f'<text x="{left + 20 * k:.1f}" y="{ty - 12 * k:.1f}" text-anchor="middle" font-family="Int" font-weight="600" '
                 f'font-size="{10.5 * k:.2f}" fill="{t["text"]}">today</text>')
    s.append("</g>")
    x = 40
    s.append(f'<text x="{x}" y="50" font-family="Int" font-weight="600" font-size="14" fill="{t["muted"]}">'
             f'My last {months_word} on GitHub{", 1 contribution = 1 meter" if meters else ""}</text>')
    figures = [(C.thousands(e["total"]), "contributions"), (f'{e["best_streak"]} days', "best streak"),
               (C.thousands(e["best"]), "most in a day"), (f'{e["average"]:.1f}', "daily average")]
    for i, (number, caption) in enumerate(figures):
        cx = x + i * 196
        if i:
            s.append(f'<line x1="{cx - 22}" y1="76" x2="{cx - 22}" y2="122" stroke="{t["border"]}" stroke-width="1"/>')
        s.append(f'<text x="{cx}" y="106" font-family="Bric" font-weight="800" font-size="36" fill="{t["text"]}">{number}</text>')
        s.append(f'<text x="{cx + 1}" y="126" font-family="Int" font-weight="400" font-size="12" fill="{t["muted"]}">{caption}</text>')
    s.append(f'<text x="{x}" y="{height - 22}" font-family="Int" font-weight="400" font-size="11" fill="{t["muted"]}">'
             f'Includes private repos · {C.short_date(today)}, {today.year}</text>')
    s.append("</svg>")
    return "\n".join(s) + "\n"
