"""The months layout: the last N months as a town, one neighbourhood per month.

Each month is laid out like a page of a wall calendar: a street of seven lots for every week, Sunday to Saturday, and
the month's name with its total on a square at its entrance. Avenues run between the months. Time goes left to right
and away from you: the oldest month is in front on the left, this month at the back on the right, where its towers hide
nothing. Today has a crane, and the days still to come this month are lots marked out and waiting.

The town is a model on a table: a block of land with its soil showing at the sides, a belt of trees around it, dark
streets with their markings, houses with gardens, parks with ponds, cars and street lamps.
"""
import datetime as dt
import math

import city as C
import landmarks
import life

LOT, STREET, AVENUE, RING, SQUARE, WALK, EDGE = 1.0, 0.62, 1.55, 0.9, 1.85, 0.1, 0.7   # in cells
MEDIAN = 0.15                 # half the width of the planted strip along an avenue
LIFT = 1.8                                                                             # the kerb, in pixels
TALL, LIFTED = 180, 0.7      # in meters: how tall the tallest is, in pixels, and how much the small ones are lifted (1 is a true scale)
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
        y = EDGE + RING
        for r in reversed(range(self.rows)):              # row 0 is the front one: the oldest months
            self.top[r] = y
            y += self.block_depth(r)
            if r:
                y += AVENUE
        self.X = 2 * (EDGE + RING) + self.cols * 7 + (self.cols - 1) * AVENUE
        self.Y = y + RING + EDGE

    def block_depth(self, r):
        d = self.depth[r]
        return d * LOT + (d - 1) * STREET + STREET + SQUARE

    def origin(self, i):
        return EDGE + RING + (i % self.cols) * (7 + AVENUE), self.top[i // self.cols]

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
        """The month's square, in front of its last week: x0, y0, x1, y1."""
        ox, oy = self.origin(i)
        d = self.depth[i // self.cols]
        y0 = oy + d * LOT + (d - 1) * STREET + STREET
        return ox, y0, ox + 7, y0 + SQUARE

    def avenues(self):
        """The middle line of every avenue and of the ring road: ('x', y) runs along x, ('y', x) along y."""
        a, X, Y = EDGE + RING / 2, self.X, self.Y
        out = [("x", a), ("x", Y - a), ("y", a), ("y", X - a)]
        for c in range(1, self.cols):
            out.append(("y", EDGE + RING + c * 7 + (c - 0.5) * AVENUE))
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


def blob(cx, cy, rx, ry, seed, n=20, wobble=0.1):
    """An uneven oval on the ground, for ponds and lakes."""
    return [(cx + rx * math.cos(a) * (1 + wobble * math.sin(3 * a + seed % 5) + wobble * 0.6 * math.cos(5 * a + seed % 3)),
             cy + ry * math.sin(a) * (1 + wobble * math.sin(3 * a + seed % 5) + wobble * 0.6 * math.cos(5 * a + seed % 3)), 0)
            for a in (2 * math.pi * k / n for k in range(n))]


def palette(t):
    """The town's materials. Green is for the days and for what grows; the rest is stone, asphalt, soil and water."""
    if t["window_off"]:
        return dict(lawn="#1b3323", park="#173020", belt="#142a1b", lip="#1d3b27", soil=("#30271f", "#261f19"),
                    rock=("#1f1b17", "#191612"), asphalt="#20252c", line="#4d5560", walk="#2c323a", kerb="#14181d",
                    plaza="#2b3139", stone="#2f353d", tile="#262b32", dirt="#352c24", dash="#7d8590", water="#1b4a75",
                    rim="#2e6ca3", shore="#22452d", fence="#46505a", wall=("#3b4d41", "#2a382f"), glass="#11201a",
                    steel="#c9d1d9", turf=("#1f4a2d", "#235233"), mark="#7fa38a", path="#3a3f45", shadow=".45")
    return dict(lawn="#c3e4a9", park="#acd893", belt="#a9d690", lip="#8cc477", soil=("#b38c62", "#9a7853"),
                rock=("#8d7a67", "#7a6959"), asphalt="#8e98a2", line="#ffffff", walk="#e8ecef", kerb="#c4ccd3",
                plaza="#f2f4f6", stone="#eef0f2", tile="#dce1e6", dirt="#e2cfb0", dash="#9a7b55", water="#6fb9ef",
                rim="#bfe2fb", shore="#86bd72", fence="#ffffff", wall=("#f9fcfa", "#dbe7de"), glass="#a9c4d8",
                steel="#3d444d", turf=("#8fd07a", "#9fdb89"), mark="#ffffff", path="#e9dfc9", shadow=".2")


def defs(iso, t, pal):
    """Trees, vehicles, people and street lamps are drawn once here and placed with <use>; and the gradients."""
    w = iso.w
    night = bool(t["window_off"])
    if night:
        leaf = ("#3f8a50", "#276137", "#163c22")
        trunk = "#3b2e22"
    else:
        leaf = ("#9bdc8f", "#4fa35f", "#2c6e3c")
        trunk = "#7a5a3c"
    s = [f'<radialGradient id="cc-leaf" cx=".64" cy=".3" r=".85"><stop offset="0" stop-color="{leaf[0]}"/>'
         f'<stop offset=".5" stop-color="{leaf[1]}"/><stop offset="1" stop-color="{leaf[2]}"/></radialGradient>',
         f'<linearGradient id="cc-water" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{C.mix(pal["water"], "#ffffff", 0.18)}"/>'
         f'<stop offset="1" stop-color="{C.mix(pal["water"], "#000000", 0.12)}"/></linearGradient>']
    r = w * 0.135

    def tree(name, k):
        q = r * k
        return (f'<g id="{name}"><line x1="0" y1="0" x2="0" y2="{-q * 1.5:.1f}" stroke="{trunk}" stroke-width="{1.4 * k:.1f}"/>'
                f'<circle cx="{-q * 0.35:.1f}" cy="{-q * 1.75:.1f}" r="{q * 0.72:.1f}" fill="{leaf[2]}"/>'
                f'<circle cx="0" cy="{-q * 2.1:.1f}" r="{q:.1f}" fill="url(#cc-leaf)"/>'
                f'<circle cx="{q * 0.42:.1f}" cy="{-q * 2.55:.1f}" r="{q * 0.55:.1f}" fill="url(#cc-leaf)"/></g>')
    s += [tree("cc-tree", 1.0), tree("cc-big", 1.3), tree("cc-small", 0.75)]
    c = w * 0.1                                                   # a conifer: three tiers, lit on the right
    tiers = "".join(f'<polygon points="{-c * k:.1f},{-c * z0:.1f} 0,{-c * z0:.1f} 0,{-c * (z0 + 1.7 * k):.1f}" fill="{leaf[2]}"/>'
                    f'<polygon points="0,{-c * z0:.1f} {c * k:.1f},{-c * z0:.1f} 0,{-c * (z0 + 1.7 * k):.1f}" fill="{leaf[1]}"/>'
                    for k, z0 in ((1.0, 0.7), (0.8, 1.5), (0.6, 2.2)))
    s.append(f'<g id="cc-pine"><line x1="0" y1="0" x2="0" y2="{-c:.1f}" stroke="{trunk}" stroke-width="1.3"/>{tiers}</g>')
    b = r * 0.62
    s.append(f'<g id="cc-bush"><ellipse cx="0" cy="{-b * 0.55:.1f}" rx="{b:.1f}" ry="{b * 0.75:.1f}" fill="url(#cc-leaf)"/></g>')
    s.append(life.symbols(iso, t, pal))
    lamp = "#8b949e" if night else "#57606a"
    s.append(f'<g id="cc-lamp"><line x1="0" y1="0" x2="0" y2="-12" stroke="{lamp}" stroke-width="0.9"/>'
             f'<line x1="0" y1="-12" x2="2.8" y2="-11" stroke="{lamp}" stroke-width="0.9"/>'
             + (f'<circle cx="2.9" cy="-10.6" r="1.4" fill="{t["window"]}"/>' if night else
                f'<circle cx="2.9" cy="-10.6" r="0.9" fill="#ffffff"/>') + "</g>")
    if night:
        s.append('<radialGradient id="cc-pool"><stop offset="0" stop-color="#e6ffd9" stop-opacity=".3"/>'
                 '<stop offset="1" stop-color="#e6ffd9" stop-opacity="0"/></radialGradient>')
    else:
        s.append('<radialGradient id="cc-glow"><stop offset="0" stop-color="#dafbe1" stop-opacity=".9"/>'
                 '<stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>'
                 '<radialGradient id="cc-under"><stop offset="0" stop-color="#1f2328" stop-opacity=".16"/>'
                 '<stop offset="1" stop-color="#1f2328" stop-opacity="0"/></radialGradient>')
    return "".join(s)


def use(name, X, Y):
    return f'<use href="#{name}" x="{X:.1f}" y="{Y:.1f}"/>'


def cottage(P, gx, gy, v, roof, pal, night, fog, bg):
    """A house with a gabled roof, white walls and a green roof, its windows and door, and a chimney. Some have two
    floors; the ridge runs along the street or across it. It stands at the back of its garden."""
    x0, x1, y0, y1 = gx + 0.18, gx + 0.64, gy + 0.14, gy + 0.56
    two = (v >> 3) % 4 == 0
    wall = (14.5 if two else 8.5) + (v % 3) * 1.2
    rise, e = 6.5, 0.045
    tone = lambda c: C.mix(c, bg, fog) if fog else c                     # noqa: E731
    lit, shade = tone(pal["wall"][0]), tone(pal["wall"][1])
    roof_lit, roof_shade = tone(C.mix(roof, "#ffffff", 0.12)), tone(C.mix(roof, "#000000", 0.18))
    edge = tone(C.mix(roof, "#000000", 0.4))
    s = []
    ridge_x = (v >> 5) % 2 == 0
    if ridge_x:  # ridge along the street (x): a gable on the right, the front slope faces us
        ym, top = (y0 + y1) / 2, wall + rise
        s.append(poly(P, [(x0 - e, y0 - e, wall - 1), (x1 + e, y0 - e, wall - 1), (x1 + e, ym, top), (x0 - e, ym, top)], roof_lit))
        s.append(poly(P, [(x1, y0, 0), (x1, y1, 0), (x1, y1, wall), (x1, ym, top), (x1, y0, wall)], lit))
        s.append(poly(P, [(x0, y1, 0), (x1, y1, 0), (x1, y1, wall), (x0, y1, wall)], shade))
        s.append(poly(P, [(x0 - e, y1 + e, wall - 1), (x1 + e, y1 + e, wall - 1), (x1 + e, ym, top), (x0 - e, ym, top)], roof_shade))
        s.append(C.line(P(x0 - e, ym, top), P(x1 + e, ym, top), edge, 0.7))
    else:        # ridge across the street (y): a gable on the front, the lit slope faces right
        xm, top = (x0 + x1) / 2, wall + rise
        s.append(poly(P, [(x1, y0, 0), (x1, y1, 0), (x1, y1, wall), (x1, y0, wall)], lit))
        s.append(poly(P, [(x0, y1, 0), (x1, y1, 0), (x1, y1, wall), (xm, y1, top), (x0, y1, wall)], shade))
        s.append(poly(P, [(x1 + e, y0 - e, wall - 1), (x1 + e, y1 + e, wall - 1), (xm, y1 + e, top), (xm, y0 - e, top)], roof_lit))
        s.append(C.line(P(xm, y0 - e, top), P(xm, y1 + e, top), edge, 0.7))
    # A chimney at the back.
    cx, cy = x0 + 0.08, y0 + 0.08
    ch = tone(C.mix(pal["wall"][1], "#000000", 0.25))
    for pts, col in (([(cx + 0.07, cy, wall + 2), (cx + 0.07, cy + 0.07, wall + 2), (cx + 0.07, cy + 0.07, top + 1.5), (cx + 0.07, cy, top + 1.5)], ch),
                     ([(cx, cy + 0.07, wall + 2), (cx + 0.07, cy + 0.07, wall + 2), (cx + 0.07, cy + 0.07, top + 1.5), (cx, cy + 0.07, top + 1.5)], C.mix(ch, "#000000", 0.2))):
        s.append(poly(P, pts, col))
    # Windows, lit at night; the door on the front.
    floors = [(wall * 0.18, wall * 0.42), (wall * 0.6, wall * 0.84)] if two else [(wall * 0.3, wall * 0.72)]
    for k, (za, zb) in enumerate(floors):
        for u in (0.18, 0.6):
            ya = y0 + (y1 - y0) * u
            on = night and (v >> (7 + k * 2 + int(u * 3))) % 3 != 0
            s.append(poly(P, [(x1, ya, za), (x1, ya + 0.1, za), (x1, ya + 0.1, zb), (x1, ya, zb)], "#f7e9a8" if on else tone(pal["glass"])))
        for u in (0.12, 0.42) if not two or k else (0.12,):
            xa = x0 + (x1 - x0) * u
            on = night and (v >> (11 + k * 2 + int(u * 3))) % 3 != 0
            s.append(poly(P, [(xa, y1, za), (xa + 0.1, y1, za), (xa + 0.1, y1, zb), (xa, y1, zb)], "#f7e9a8" if on else tone(C.mix(pal["glass"], "#000000", 0.12))))
    dx = x0 + (x1 - x0) * 0.66
    s.append(poly(P, [(dx, y1, 0), (dx + 0.09, y1, 0), (dx + 0.09, y1, wall * (0.4 if two else 0.68)), (dx, y1, wall * (0.4 if two else 0.68))], tone(C.mix(roof, "#000000", 0.35))))
    return s, (x0, y0, x1, y1, wall + rise * 0.6)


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
    iso = C.Iso(2 * 812 / (town.X + town.Y))
    up = Lifted(iso, LIFT)
    P, Q = iso.p, up.p
    pal = palette(t)
    counts = dict(days)
    first = town.firsts[0]
    shown = [(d, c) for d, c in days if d >= first]
    peak = max((c for _, c in shown), default=0) or 1
    X, Y = town.X, town.Y
    inner = (EDGE, EDGE, X - EDGE, Y - EDGE)               # the town inside its belt of trees

    drawing, objects, shadows = [], [], []                 # objects: (layer and depth, svg parts), drawn back to front

    def put(x, y, parts, nearer=0.0):
        """Something that stands at (x, y). What moves along a street has to pass behind the blocks in front of it and before
        the ones at the back, so the town is drawn by layers: back row first, and in each row, block, avenue, block."""
        if x < EDGE + 0.05 or y < EDGE + 0.05:
            layer = (0,)
        elif x > X - EDGE - 0.05 or y > Y - EDGE - 0.05:
            layer = (4,)
        else:
            k = next((k for k in range(town.rows) if y < town.top[town.rows - 1 - k] + town.block_depth(town.rows - 1 - k) + 0.2), town.rows - 1)
            c = min(town.cols - 1, int((x - EDGE - RING + 0.2) // (7 + AVENUE)))
            if y < town.top[town.rows - 1 - k] - 0.2:
                layer = (2, k - 1, 1, 0, 1)
            elif x > EDGE + RING + c * (7 + AVENUE) + 7.2:
                layer = (2, k, 0, 2 * c + 1, 1)
            else:
                layer = (2, k, 0, 2 * c)
        objects.append((layer + (x + y + nearer,), parts))

    def someone(x, y, v):
        """A person standing there, or an object of life's by its name."""
        X0, Y0 = Q(x, y)
        put(x, y, [use(f"cc-p{v % 6}" if isinstance(v, int) else v, X0, Y0)])

    def walker(x, y, x1, y1, who, seconds, v):
        """Someone (or a ball, or a boat) that goes from one place to the other and back."""
        (X0, Y0), (X1, Y1) = Q(x, y), Q(x1, y1)
        ticks = max(4, round(seconds / life.TICK))
        put(max(x, x1), max(y, y1), [life.stroll(X0, Y0, X1 - X0, Y1 - Y0, who, ticks, v % ticks, isinstance(who, str))])

    def plant(x, y, kind="cc-tree", size=1.0):
        """A tree (or a bush, or a pine) at (x, y), with its shadow."""
        X0, Y0 = Q(x, y)
        put(x, y, [use(kind, X0, Y0)])
        k = 10 * size
        cx, cy = P(x + landmarks.SUN[0] / iso.w * k, y + landmarks.SUN[1] / iso.w * k)
        shadows.append(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{iso.w * 0.12 * size:.1f}" ry="{iso.w * 0.06 * size:.1f}"/>')

    def block(x0, y0, x1, y1, fill=None):
        """A raised block of pavement: its kerb on the two sides we see, then its top."""
        return [poly(P, [(x1, y0, 0), (x1, y1, 0), (x1, y1, LIFT), (x1, y0, LIFT)], pal["kerb"]),
                poly(P, [(x0, y1, 0), (x1, y1, 0), (x1, y1, LIFT), (x0, y1, LIFT)], C.mix(pal["kerb"], "#000000", 0.08)),
                poly(Q, rect(x0, y0, x1, y1), fill or pal["walk"])]

    # The land: its sides show the turf, the soil and the rock under it, and its top is grass.
    layers = ((0, -2.5, pal["lip"], pal["lip"]), (-2.5, -11, *pal["soil"]), (-11, -17, *pal["rock"]))
    for z0, z1, right, left in layers:
        drawing.append(poly(P, [(X, 0, z0), (X, Y, z0), (X, Y, z1), (X, 0, z1)], right))
        drawing.append(poly(P, [(0, Y, z0), (X, Y, z0), (X, Y, z1), (0, Y, z1)], C.mix(left, "#000000", 0.08)))
    for k in range(1, 9):                                   # a few stones in the soil
        u = (C.variant(today.replace(day=1)) >> (k * 5)) % 97 / 97
        for face in (0, 1):
            a, zz = 0.04 + 0.92 * ((u + k * 0.37 + face * 0.5) % 1), -12.5 - (k % 3) * 1.4
            pts = ([(X, Y * a, zz), (X, Y * a + 0.25, zz), (X, Y * a + 0.2, zz - 1.6)] if face == 0 else
                   [(X * a, Y, zz), (X * a + 0.25, Y, zz), (X * a + 0.2, Y, zz - 1.6)])
            drawing.append(poly(P, pts, C.mix(pal["rock"][face], "#000000", 0.18)))
    drawing.append(poly(P, rect(0, 0, X, Y), pal["belt"]))
    drawing.append(poly(P, rect(*inner), pal["asphalt"]))

    # Road markings: a dashed middle line on every avenue and on the ring road, broken at the crossings.
    a_ring = EDGE + RING / 2
    crossings_x = [a_ring, X - a_ring] + [EDGE + RING + c * 7 + (c - 0.5) * AVENUE for c in range(1, town.cols)]
    crossings_y = [a_ring, Y - a_ring] + [town.top[r - 1] - AVENUE / 2 for r in range(1, town.rows)]
    for axis, at in town.avenues():
        stops = crossings_x if axis == "x" else crossings_y
        length = X if axis == "x" else Y
        if at not in (a_ring, X - a_ring, Y - a_ring):      # between months: a green median, with trees
            for s0, s1 in zip(sorted(stops), sorted(stops)[1:]):
                a0, a1 = s0 + 0.85, s1 - 0.85
                strip = lambda m: (a0 + m, at - MEDIAN + m, a1 - m, at + MEDIAN - m) if axis == "x" else (at - MEDIAN + m, a0 + m, at + MEDIAN - m, a1 - m)      # noqa: E731,B023
                drawing += block(*strip(0))
                drawing.append(poly(Q, rect(*strip(0.04)), pal["park"]))
                several = max(2, round((a1 - a0) / 0.5))
                for k in range(several):                    # only bushes in front of the squares, so the names stay in sight
                    u = a0 + (a1 - a0) * (k + 0.5) / several
                    plant(*((u, at) if axis == "x" else (at, u)), "cc-small" if axis == "y" and k % 2 == 0 else "cc-bush", 0.75)
            continue
        u = EDGE + 0.3
        while u < length - EDGE - 0.4:
            if all(abs(u + 0.12 - s0) > 0.7 for s0 in stops):
                a0, a1 = ((u, at), (u + 0.24, at)) if axis == "x" else ((at, u), (at, u + 0.24))
                drawing.append(C.line(P(*a0), P(*a1), pal["line"], 1.0))
            u += 0.5

    lots = {}
    for d in (first + dt.timedelta(days=k) for k in range((month_end(town.firsts[-1]) - first).days + 1)):
        lots[d] = town.lot(d)

    # The belt of trees round the town: big ones at the back, smaller in front, where they could hide the streets.
    seed = 3
    for side in range(4):
        length = X if side % 2 == 0 else Y
        u = 0.35
        while u < length - 0.3:
            seed = (seed * 1103515245 + 12345) % 2 ** 31
            off = 0.22 + (seed >> 8) % 100 / 100 * 0.38
            x, y = ((u, off) if side == 0 else (off, u) if side == 1 else (u, Y - off) if side == 2 else (X - off, u))
            front = side >= 2
            if (seed >> 4) % 5:
                kind = "cc-small" if front else ("cc-pine" if (seed >> 12) % 4 == 0 else "cc-big" if (seed >> 14) % 3 == 0 else "cc-tree")
                plant(x, y, kind, 0.75 if front else 1.0)
            u += 0.42 + (seed >> 16) % 100 / 100 * 0.35

    def square(sx0, sy0, f):
        """The public side of a month's square, behind its name: a garden with something in its middle, tables on one side, a
        market on the other, benches, and people."""
        v = C.variant(f)
        mid, my = sx0 + 3.5, sy0 + 0.47
        for a, b in ((0.06, 2.92), (4.08, 6.94)):            # the two gardens, and the round in the middle
            drawing.append(poly(Q, rect(sx0 + a, sy0 + 0.03, sx0 + b, sy0 + 0.92), pal["lawn"], f' stroke="{pal["kerb"]}" stroke-width=".5"'))
            drawing.append(C.line(Q(sx0 + a, my), Q(sx0 + b, my), pal["path"], 3.0))
        drawing.append(poly(Q, blob(mid, my, 0.56, 0.5, 0, 24, 0), pal["path"]))
        drawing.append(poly(Q, blob(mid, my, 0.47, 0.42, 0, 24, 0), pal["plaza"]))
        put(mid, my, life.centrepiece(life.CENTRES[f.month], Q, mid, my, iso.w, t))
        flip = v % 2                                         # tables at one end, stalls at the other
        cafe, market = (sx0 + 4.75, sx0 + 0.75) if flip else (sx0 + 0.75, sx0 + 4.75)
        drawing.append(poly(Q, rect(cafe - 0.3, my - 0.2, cafe + 1.5, my + 0.24), pal["path"]))
        drawing.append(poly(Q, rect(market - 0.3, my - 0.22, market + 1.5, my + 0.3), pal["path"]))
        for k in range(3):
            someone(cafe + k * 0.55, my + (0.1 if k % 2 else -0.08), f"cc-table{(v >> 3) % 3}")
            someone(cafe + 0.18 + k * 0.55, my + 0.16, (v >> (5 + k)) + k)
            someone(market + k * 0.57, my - 0.02, f"cc-stall{(k + v) % 3}")
            someone(market + 0.1 + k * 0.57, my + 0.27, (v >> (9 + k)) + 2 * k + 1)
        for q in (-0.78, 0.78):
            someone(mid + q, my - 0.17, "cc-bench")
        for k in range(12):                                  # trees along the back and at the corners
            x = 0.25 + k * 0.59
            if abs(x - 3.5) > 0.6:
                plant(sx0 + x, sy0 + 0.1, ("cc-small", "cc-tree", "cc-bush")[(v >> (2 * k)) % 3], 0.75)
        for x, y in ((0.2, 0.78), (2.75, 0.8), (4.25, 0.8), (6.8, 0.78)):
            plant(sx0 + x, sy0 + y, "cc-bush", 0.75)
        walker(sx0 + 0.3, sy0 + 1.0, sx0 + 2.6, sy0 + 1.0, v % 6, 17, v >> 4)
        walker(sx0 + 6.7, sy0 + 1.02, sx0 + 4.0, sy0 + 1.02, (v >> 3) % 6, 19, v >> 7)
        walker(mid - 0.62, sy0 + 0.98, mid + 0.7, sy0 + 0.98, (v >> 6) % 6, 9, v >> 9)

    spare = []                                              # the rows that a month does not use

    # Blocks: one per week of each month, and the month's square in front. A row that a month does not use is a garden.
    for i, f in enumerate(town.firsts):
        ox, oy = town.origin(i)
        D = town.depth[i // town.cols]
        for j in range(D):
            y0 = oy + j * (LOT + STREET)
            garden = j < D - town.weeks[i]
            drawing += block(ox - WALK, y0 - WALK, ox + 7 + WALK, y0 + 1 + WALK, pal["park"] if garden else None)
            if garden:
                spare.append((ox, y0, C.variant(f + dt.timedelta(days=j))))
        sx0, sy0, sx1, sy1 = town.square(i)
        drawing += block(sx0 - WALK, sy0 - WALK, sx1 + WALK, sy1 + WALK, pal["stone"])
        for k in range(1, 14):                              # paving stones
            drawing.append(C.line(Q(sx0 + k * 0.5, sy0), Q(sx0 + k * 0.5, sy1), pal["tile"], 0.5))
        for k in (1.12, 1.48):
            drawing.append(C.line(Q(sx0, sy0 + k), Q(sx1, sy0 + k), pal["tile"], 0.5))
        square(sx0, sy0, f)

    # Where the last row of months is short, the town has a park with a lake.
    for i in range(n, town.cols * town.rows):
        ox, oy = town.origin(i)
        y1 = oy + town.block_depth(i // town.cols)
        drawing += block(ox - WALK, oy - WALK, ox + 7 + WALK, y1 + WALK, pal["park"])
        cx, cy, rx, ry = ox + 3.5, (oy + y1) / 2, 1.6, (y1 - oy) * 0.2
        drawing.append(poly(Q, blob(cx, cy, rx + 0.14, ry + 0.14, 2, 24, 0.08), pal["shore"]))
        drawing.append(poly(Q, blob(cx, cy, rx + 0.05, ry + 0.05, 2, 24, 0.08), pal["rim"]))
        drawing.append(poly(Q, blob(cx, cy, rx, ry, 2, 24, 0.08), "url(#cc-water)"))
        k = 0
        for gy in range(int((y1 - oy) / 0.8)):
            for gx in range(9):
                x, y = ox + 0.4 + gx * 0.78 + (gy % 2) * 0.39, oy + 0.4 + gy * 0.8
                if x < ox + 7 - 0.2 and y < y1 - 0.2 and ((x - cx) / (rx + 0.45)) ** 2 + ((y - cy) / (ry + 0.45)) ** 2 > 1:
                    k += 1
                    if k % 3:
                        plant(x, y, "cc-pine" if k % 5 == 0 else "cc-big" if k % 4 == 0 else "cc-tree")

    def green(x0, y0, long, v):
        """A lawn `long` lots wide: trees round it, and in the middle a pitch, or a fountain and its paths."""
        drawing.append(poly(Q, rect(x0, y0, x0 + long, y0 + 1), pal["lawn"]))
        used = (0, 0)
        if long >= 3:
            half = 1.12
            cx = x0 + half + 0.2 + (long - 2 * half - 0.4) * (v % 5) / 4
            used = (cx - half - 0.08, cx + half + 0.08)
            a, b, c, e = cx - half, y0 + 0.13, cx + half, y0 + 0.87
            for k in range(8):                              # mown in stripes
                drawing.append(poly(Q, rect(a + (c - a) * k / 8, b, a + (c - a) * (k + 1) / 8, e), pal["turf"][k % 2]))
            m = 0.05
            box_ = lambda u0, v0, u1, v1: [(u0, v0), (u1, v0), (u1, v1), (u0, v1), (u0, v0)]      # noqa: E731
            marks = [box_(a + m, b + m, c - m, e - m), [(cx, b + m), (cx, e - m)], box_(a + m, y0 + 0.32, a + 0.32, y0 + 0.68), box_(c - 0.32, y0 + 0.32, c - m, y0 + 0.68),
                     [(cx + 0.15 * math.cos(q * math.pi / 8), y0 + 0.5 + 0.15 * math.sin(q * math.pi / 8)) for q in range(17)]]
            for run in marks:
                drawing.append(f'<polyline points="{" ".join("%.1f,%.1f" % Q(*q) for q in run)}" fill="none" stroke="{pal["mark"]}" stroke-width=".7"/>')
            for gx in (a + m, c - m):                       # the goals
                g0, g1, g2, g3 = Q(gx, y0 + 0.41), Q(gx, y0 + 0.41, 3), Q(gx, y0 + 0.59, 3), Q(gx, y0 + 0.59)
                put(gx, y0 + 0.5, ['<polyline points="%s" fill="none" stroke="%s" stroke-width=".8"/>' % (" ".join("%.1f,%.1f" % q for q in (g0, g1, g2, g3)), pal["fence"])])
            for k, (fx, fy) in enumerate(((-0.72, 0.42), (-0.42, 0.66), (-0.2, 0.34), (0.12, 0.62), (0.36, 0.3), (0.66, 0.56))):      # a match
                someone(cx + fx, y0 + fy, 0 if k % 2 else 3)
            walker(cx - 0.62, y0 + 0.56, cx + 0.55, y0 + 0.44, "cc-ball", 3 + v % 3, v)
        elif long == 2:
            cx, cy = x0 + 1, y0 + 0.5
            used = (cx - 0.42, cx + 0.42)
            drawing.append(C.line(Q(x0 + 0.05, cy), Q(x0 + 1.95, cy), pal["path"], 2.2))
            drawing.append(poly(Q, blob(cx, cy, 0.33, 0.33, 0, 20, 0), pal["path"]))
            drawing.append(poly(Q, blob(cx, cy, 0.22, 0.22, 0, 20, 0), pal["plaza"]))
            drawing.append(poly(Q, blob(cx, cy, 0.17, 0.17, 0, 20, 0), "url(#cc-water)"))
            (fx, fy), (tx, ty) = Q(cx, cy), Q(cx, cy, 5)
            put(cx, cy, [f'<path d="M{fx:.1f} {fy:.1f}L{tx:.1f} {ty:.1f}M{tx:.1f} {ty:.1f}q-2.4 .4 -2.8 3.6M{tx:.1f} {ty:.1f}q2.4 .4 2.8 3.6" fill="none" stroke="{pal["rim"]}" stroke-width=".9" stroke-linecap="round"/>'])
            for q in (-0.6, 0.6):
                someone(cx + q, cy - 0.12, "cc-bench")
            someone(cx - 0.3, cy + 0.3, v)
            walker(x0 + 0.15, cy, x0 + 0.65, cy, (v >> 3) % 6, 9, v)
        k = 0
        while (x := x0 + 0.22 + k * 0.36) < x0 + long - 0.1:
            for row, y in enumerate((0.16, 0.5, 0.84)):
                q = (v >> (k * 3 + row)) % 8
                if used[0] < x < used[1] or (long == 2 and row == 1) or q == 0:
                    continue
                kind = "cc-bush" if row == 2 and q % 2 else "cc-big" if q == 5 and row == 0 else "cc-pine" if q == 3 else "cc-tree" if row < 2 else "cc-small"
                plant(x + (q - 4) * 0.012, y0 + y, kind)
            k += 1

    # A whole row to spare: a pitch, a playground, an allotment with its beds, and a meadow to eat on the grass.
    for ox, y0, v in spare:
        side = v % 2
        green(ox + (4 if side else 0), y0, 3, v)
        x = ox if side else ox + 3
        drawing.append(poly(Q, rect(x, y0, x + 4, y0 + 1), pal["lawn"]))
        drawing.append(C.line(Q(x + 0.05, y0 + 0.86), Q(x + 3.95, y0 + 0.86), pal["path"], 2.2))
        drawing.append(poly(Q, blob(x + 0.62, y0 + 0.44, 0.46, 0.32, v, 18, 0.05), pal["dirt"]))
        someone(x + 0.48, y0 + 0.36, "cc-swing")
        someone(x + 0.84, y0 + 0.5, "cc-slide")
        for k in range(4):                                  # the allotment
            a = x + 1.4 + k * 0.27
            drawing.append(poly(Q, rect(a, y0 + 0.16, a + 0.19, y0 + 0.72), pal["soil"][0]))
            for q in range(4):
                (X0, Y0), color = Q(a + 0.095, y0 + 0.25 + q * 0.13), (pal["turf"][0], pal["shore"], "#e5654f", pal["turf"][1])[(k + v) % 4]
                drawing.append(f'<circle cx="{X0:.1f}" cy="{Y0 - 0.8:.1f}" r="1.3" fill="{color}"/>')
        for k in range(2):                                  # tables, and a blanket on the grass
            someone(x + 2.9 + k * 0.6, y0 + 0.36 + k * 0.1, f"cc-table{(v + k) % 3}")
        drawing.append(poly(Q, rect(x + 2.72, y0 + 0.56, x + 2.98, y0 + 0.76), "#e5654f" if not night else "#8a3f35"))
        for px, py, q in ((0.6, 0.66, 0), (1.05, 0.4, 3), (2.52, 0.4, 5), (2.8, 0.6, 2), (3.1, 0.52, 7), (3.62, 0.62, 9)):
            someone(x + px, y0 + py, (v >> 3) + q)
        walker(x + 0.2, y0 + 0.86, x + 3.6, y0 + 0.86, v % 6, 24, v >> 5)
        for k in range(9):
            if k not in (3, 4):
                plant(x + 0.2 + k * 0.46, y0 + 0.1, ("cc-tree", "cc-small", "cc-pine", "cc-big")[(v >> (2 * k)) % 4])

    # Lots. The days to come are bare earth, marked out.
    built = {d for d, c in shown if c}
    real = {d: landmarks.nearest(c, C.variant(d)) for d, c in shown if c} if meters else {}
    homes = {d for d in built if meters and not real[d][2]}
    for d, (x0, y0) in lots.items():
        if d > today:
            drawing.append(poly(Q, rect(x0 + .05, y0 + .05, x0 + .95, y0 + .95), pal["dirt"]))
            drawing.append(poly(Q, rect(x0 + .12, y0 + .12, x0 + .88, y0 + .88), "none",
                                f' stroke="{pal["dash"]}" stroke-width=".9" stroke-dasharray="3 2"'))
        elif d in homes:  # a garden with a fence, a path to the door and a drive
            v = C.variant(d)
            drawing.append(poly(Q, rect(x0, y0, x0 + 1, y0 + 1), pal["lawn"]))
            drawing.append(poly(Q, rect(x0 + .7, y0 + .2, x0 + .88, y0 + .95), pal["plaza"]))
            drawing.append(poly(Q, rect(x0 + .44, y0 + .56, x0 + .52, y0 + .95), pal["path"]))
            for (ax, ay), (bx, by) in (((x0 + .06, y0 + .94), (x0 + .69, y0 + .94)), ((x0 + .06, y0 + .06), (x0 + .06, y0 + .94))):
                drawing.append(poly(Q, [(ax, ay, 0), (bx, by, 0), (bx, by, 2.6), (ax, ay, 2.6)], pal["fence"],
                                    ' fill-opacity=".55"' if not night else ' fill-opacity=".8"'))
            plant(x0 + 0.24, y0 + 0.78, "cc-bush", 0.8)
            if v % 5 == 0:  # a pool in the back garden
                drawing.append(poly(Q, rect(x0 + .69, y0 + .05, x0 + .93, y0 + .18), pal["plaza"]))
                drawing.append(poly(Q, rect(x0 + .72, y0 + .07, x0 + .9, y0 + .16), "url(#cc-water)"))
            elif v % 3 == 0:
                plant(x0 + 0.84, y0 + 0.12, "cc-small", 0.8)
            if (v >> 2) % 3 == 0:
                Xc, Yc = Q(x0 + 0.79, y0 + 0.72)
                put(x0 + 0.79, y0 + 0.72, [use(f"cc-v{(v >> 4) % 4}{1 + 2 * ((v >> 6) % 2)}", Xc, Yc)])
        elif d in built:
            drawing.append(poly(Q, rect(x0, y0, x0 + 1, y0 + 1), pal["lawn"]))
            drawing.append(poly(Q, rect(x0 + .13, y0 + .13, x0 + .87, y0 + .87), pal["plaza"], f' stroke="{pal["kerb"]}" stroke-width=".5"'))
            v = C.variant(d)
            if v % 3:                                       # trees at its corners, to the sides of the building
                plant(x0 + 0.05, y0 + 0.93, "cc-small" if v % 2 else "cc-bush", 0.75)
            if v % 4:
                plant(x0 + 0.95, y0 + 0.06, "cc-small", 0.75)
    # The cells of a week that belong to the month before or after: a wall calendar leaves them blank, and here they are one
    # open lawn, with no lots: a football pitch where it fits, or a garden with its hedge and its fountain.
    for i, f in enumerate(town.firsts):
        ox, oy = town.origin(i)
        D = town.depth[i // town.cols]
        for w in range(town.weeks[i]):
            y0 = oy + (D - town.weeks[i] + w) * (LOT + STREET)
            blank = [col for col in range(7) if (f + dt.timedelta(days=w * 7 + col - column(f))).month != f.month]
            if blank:
                green(ox + blank[0], y0, len(blank), C.variant(f + dt.timedelta(days=w * 7)))
        # Zebra crossings where each street of the month meets the avenues.
        for j in range(D):
            ya = oy + j * (LOT + STREET) + 1 + WALK
            yb = ya + STREET - 2 * WALK
            for xa in (ox + 0.02, ox + 7 - 0.26):
                for k in range(5):
                    yy = ya + 0.05 + k * (yb - ya - 0.1) / 4
                    drawing.append(C.line(P(xa, yy), P(xa + 0.24, yy), pal["line"], 1.3))

    # Empty days, in runs along each week: parks, and three or more in a row have a pond among the trees.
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
        drawing.append(poly(Q, rect(x0 + .05, y0 + .05, x1 - .05, y0 + .95), pal["park"]))
        pond = None
        if len(run) >= 3:
            length = min(3.0, len(run) - 1.2)
            cx = x0 + 0.6 + length / 2 + (v % 7) / 7 * (len(run) - 1.2 - length)
            pond = (cx, length / 2)
            drawing.append(poly(Q, blob(cx, y0 + 0.5, length / 2 + 0.1, 0.42, v, 18), pal["shore"]))
            drawing.append(poly(Q, blob(cx, y0 + 0.5, length / 2 + 0.03, 0.36, v, 18), pal["rim"]))
            drawing.append(poly(Q, blob(cx, y0 + 0.5, length / 2 - 0.02, 0.32, v, 18), "url(#cc-water)"))
            for k in range(2):
                u = cx - length / 4 + k * length / 2.6
                drawing.append(C.line(Q(u - 0.1, y0 + 0.47 + k * 0.08), Q(u + 0.12, y0 + 0.43 + k * 0.08), pal["rim"], 1.0))
            walker(cx - length / 2 + 0.35, y0 + 0.5, cx + length / 2 - 0.4, y0 + 0.47, f"cc-boat{v % 3}", 22 + v % 9, v)
            someone(x0 + 0.2, y0 + 0.9, v >> 6)
            someone(x1 - 0.3, y0 + 0.92, "cc-bench")
        elif len(run) >= 2:  # a gravel path through the park, and a playground
            drawing.append(C.line(Q(x0 + 0.1, y0 + 0.62), Q(x1 - 0.1, y0 + 0.5), pal["path"], 2.2))
            drawing.append(poly(Q, blob(x0 + 1, y0 + 0.5, 0.46, 0.34, v, 18, 0.05), pal["dirt"]))
            someone(x0 + 0.86, y0 + 0.4, "cc-swing")
            someone(x0 + 1.2, y0 + 0.56, "cc-slide")
            someone(x0 + 1.0, y0 + 0.72, v >> 5)
            someone(x0 + 1.3, y0 + 0.36, v >> 9)
        else:
            someone(x0 + 0.52, y0 + 0.5, "cc-bench")
            if v % 2:
                someone(x0 + 0.6, y0 + 0.62, v >> 4)
        for d in run:
            lx, ly = lots[d]
            vd = C.variant(d)
            spots = [(0.3, 0.32), (0.7, 0.66), (0.3, 0.78), (0.72, 0.24)][: 2 + vd % 3]
            for k, (sx, sy) in enumerate(spots):
                x, y = lx + sx, ly + sy
                if pond and abs(x - pond[0]) < pond[1] + 0.18 or len(run) == 2 and abs(x - x0 - 1) < 0.42:
                    continue
                kind = "cc-pine" if (vd >> (3 + k)) % 4 == 0 else "cc-big" if (vd >> (5 + k)) % 5 == 0 else "cc-tree"
                plant(x, y, kind)
            if not pond and vd % 4 == 1:
                plant(lx + 0.55, ly + 0.45, "cc-bush", 0.8)

    # The month's name and its total, on its square.
    totals = {}
    for d, c in shown:
        totals[(d.year, d.month)] = totals.get((d.year, d.month), 0) + c
    names = [(MONTH_NAMES[f.month - 1] + (f" {f.year}" if f.month == 1 else ""), C.thousands(totals.get((f.year, f.month), 0)))
             for f in town.firsts]
    room = 6.5 * iso.w * math.sqrt(5) / 4                    # the square's length, in pixels along the ground
    size = min(19, iso.w * 0.5, *(room / (0.58 * len(a) + 0.6 * 0.72 * len(b) + 1) for a, b in names))
    for i, (name, total) in enumerate(names):                # one size for all, the largest that fits the longest
        sx0, sy0, sx1, sy1 = town.square(i)
        drawing.append(ground_text(up, sx0 + 0.25, sy1 - 0.2, name, f"{size:.1f}", t["text"], "Bric", 800, 0.85))
        drawing.append(ground_text(up, sx1 - 0.25, sy1 - 0.2, total, f"{size * 0.72:.1f}", t["muted"], "Int", 600, anchor="end"))

    # Street lamps at the ends of every block, people on the pavements, and the traffic.
    traffic = life.Traffic(town, EDGE, RING, AVENUE, C.variant(town.firsts[0]) % 2 ** 31)
    objects += [(layer, [svg]) for layer, svg in traffic.draw(P)]
    for i, f in enumerate(town.firsts):
        ox, oy = town.origin(i)
        D = town.depth[i // town.cols]
        for j in range(D + 1):
            y0 = oy + j * (LOT + STREET) if j < D else town.square(i)[1]
            for lx in (ox - WALK / 2, ox + 7 + WALK / 2):
                ly = y0 + 0.5
                Xl, Yl = Q(lx, ly)
                put(lx, ly, [use("cc-lamp", Xl, Yl)])
                if night:
                    Xp, Yp = P(lx + 0.12, ly)
                    drawing.append(f'<ellipse cx="{Xp:.1f}" cy="{Yp:.1f}" rx="{iso.w * 0.42:.1f}" ry="{iso.w * 0.21:.1f}" fill="url(#cc-pool)"/>')

    for d, (x0, y0) in lots.items():                         # people on the pavement, in front of the lots
        v = C.variant(d) >> 20
        if d <= today and v % 5 < 2:
            someone(x0 + 0.15 + (v >> 4) % 7 / 10, y0 + 1.05, v >> 8)
        elif d <= today and v % 5 == 2:
            walker(x0 + 0.1, y0 + 1.05, min(x0 + 0.9 + (v >> 5) % 2, lots[d][0] - column(d) + 6.9), y0 + 1.05, (v >> 8) % 6, 12 + v % 9, v)

    # The days themselves.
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
            h = max(9, TALL * (m / top) ** LIFTED)
            base = t["greens"][min(3, int(4 * (c / peak) ** 0.5))]
            if how:
                if h > 40:  # a plaza under the big ones
                    ff = min(1.0, (h - 40) / 120)
                    r, z = 0.36 + 0.1 * ff, 1 + 2.5 * ff
                    parts += C.prism(Q, gx + 0.5 - r, gy + 0.5 - r, gx + 0.5 + r, gy + 0.5 + r, 0, z, pal["stone"], {"window_off": None}, 0)
                p2, tip = landmarks.draw(real[d], Q, gx, gy, h, base, t, fog, shadows)
                parts += p2
            else:
                v = C.variant(d)
                p2, (x0, y0, x1, y1, hz) = cottage(Q, gx, gy, v, base, pal, night, fog, t["background"])
                parts += p2
                tip = Q(gx + 0.5, gy + 0.5, hz)
                sx, sy = landmarks.SUN[0] / iso.w * hz, landmarks.SUN[1] / iso.w * hz
                shadows.append(landmarks.shadow_polygon([Q(x, y) for x in (x0, x1) for y in (y0, y1)]
                                                        + [Q(x + sx, y + sy) for x in (x0, x1) for y in (y0, y1)]))
        elif d == e["best_date"]:
            parts, tip = C.tower(up, gx, gy, 165 * 1.15, t)
        else:
            h = 6 + (165 * 0.82 - 6) * (c / peak) ** 0.8
            parts = (C.house if h < 22 else C.building)(up, gx, gy, h, t["greens"][level], t, C.variant(d))
            tip = Q(gx + 0.5, gy + 0.5, h)
        if d == e["best_date"]:
            label = tip
        put(gx + 0.5, gy + 0.5, parts)
    # Today: a crane, as the day is not over.
    today_tag = None
    if today in lots:
        gx, gy = lots[today]
        c = counts.get(today, 0)
        h_today = 0
        if c and meters:
            h_today = max(9, TALL * (real[today][0] / top) ** LIFTED)
        elif c:
            h_today = 6 + (165 * 0.82 - 6) * (c / peak) ** 0.8
        parts, today_tag = crane(Q, gx + 0.14, gy + 0.14, max(56, h_today + 26), pal["steel"], night)
        put(gx + 0.14, gy + 0.14, parts, 0.02)

    objects.sort(key=lambda o: o[0])
    under = len(drawing)
    for _, parts in objects:
        drawing += parts
    if shadows:
        ground = " ".join(f"{x:.1f},{y:.1f}" for x, y in (P(0, 0), P(X, 0), P(X, Y), P(0, Y)))
        drawing[under:under] = [f'<clipPath id="cc-ground"><polygon points="{ground}"/></clipPath>'
                                f'<g clip-path="url(#cc-ground)" fill="{"#000000" if night else "#0b2a17"}" opacity="{pal["shadow"]}">'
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
    else:      # by day, a soft green light behind the town, and its shadow on the table
        cx, cy = dx + scale * (min(xs) + max(xs)) / 2, dy + scale * (min(ys) + max(ys)) / 2
        sky.append(f'<ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="{scale * (max(xs) - min(xs)) * 0.6:.0f}" ry="{scale * (max(ys) - min(ys)) * 0.5:.0f}" fill="url(#cc-glow)"/>')
        (bx, by), (lx, _), (rx, _) = to_card(P(X, Y)), to_card(P(0, Y)), to_card(P(X, 0))
        sky.append(f'<ellipse cx="{(lx + rx) / 2:.0f}" cy="{by - (rx - lx) * 0.16:.0f}" rx="{(rx - lx) * 0.52:.0f}" ry="{(rx - lx) * 0.25:.0f}" fill="url(#cc-under)"/>')

    months_word = f"{n} months" if n > 1 else "month"
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
         f'aria-label="My last {months_word} on GitHub: {C.thousands(e["total"])} contributions, as a town with a neighbourhood for each month">',
         f"<defs><style>{css}{life.WALK_CSS}{traffic.css(P)}</style>{landmarks.defs(t) if meters else ''}{defs(iso, t, pal)}</defs>",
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
