"""Contribution City: your last N days of GitHub contributions as an isometric 3D city.

Each day is a building, laid out like GitHub's contribution calendar (weeks x weekdays), as tall as that day's
contributions. Small days are houses; empty days are parks, or lakes and canals when they touch each other. Your
record day is Santiago's Gran Torre Costanera. Two images are written, for GitHub's light and dark themes:

    GITHUB_TOKEN=<token> python city.py --user <login> [--days 100] [--meters] [--out .] [--timezone America/Santiago]

    -> city-light.svg and city-dark.svg

With --meters, one contribution is one meter: each day is the real landmark closest to that height (landmarks.py).

The token only reads your public contribution calendar. A classic token with no scopes is enough, and private
contributions are counted (as numbers only) when "Include private contributions on my profile" is turned on.
No repository name is ever read. Standard library only; the fonts (Bricolage Grotesque and Inter, SIL OFL, in
fonts/) are embedded in the SVG so it renders the same everywhere.
"""
import argparse
import base64
import datetime as dt
import hashlib
import json
import math
import os
import sys
import urllib.request

import landmarks

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
HERE = os.path.dirname(os.path.abspath(__file__))

THEMES = {
    "dark": {"background": "#0d1117", "border": "#30363d", "text": "#e6edf3", "muted": "#8b949e",
             "ground": ("#161b22", "#0b0f14", "#10151c"), "greens": ["#0e4429", "#006d32", "#26a641", "#39d353"],
             "tower": "#56d364", "lines": "rgba(255,255,255,.09)", "crown": "#aff5b4",
             "water": "#123a63", "wave": "rgba(165,214,255,.45)",
             "window": "#e6ffd9", "window_off": "#0a2e1a", "lit": 0.62,
             "grass": "#1d3324", "tree": "#2f7a43", "trunk": "#4d3b2a"},
    "light": {"background": "#ffffff", "border": "#d0d7de", "text": "#1f2328", "muted": "#59636e",
              "ground": ("#ebedf0", "#c9d1d9", "#d8dee4"), "greens": ["#9be9a8", "#40c463", "#30a14e", "#216e39"],
              "tower": "#2ea043", "lines": "rgba(0,0,0,.08)", "crown": "#1a7f37",
              "water": "#a5d6ff", "wave": "rgba(255,255,255,.85)",
              "window": "#ffffff", "window_off": None, "lit": 1.0,  # by day the facades are plain
              "grass": "#d3ecc9", "tree": "#4fa35f", "trunk": "#8a6a4a"},
}


# --- Data --------------------------------------------------------------------------------------------------------
def fetch_calendar(token, user, start, end):
    """[(date, count)] between two dates, from the user's public contribution calendar."""
    query = """query($u:String!,$d:DateTime!,$h:DateTime!){user(login:$u){contributionsCollection(from:$d,to:$h){
           contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
    body = json.dumps({"query": query, "variables": {"u": user, "d": start.isoformat() + "T00:00:00Z",
                                                     "h": end.isoformat() + "T23:59:59Z"}}).encode()
    request = urllib.request.Request("https://api.github.com/graphql", body,
                                     {"Authorization": "bearer " + token, "User-Agent": "contribution-city"})
    with urllib.request.urlopen(request, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        raise SystemExit("GitHub answered with errors: %s" % data["errors"])
    if not data["data"]["user"]:
        raise SystemExit("GitHub user not found: %s" % user)
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for w in weeks for d in w["contributionDays"]]


def summary(days):
    counts = [c for _, c in days]
    best_streak = run = 0
    for n in counts:
        run = run + 1 if n else 0
        best_streak = max(best_streak, run)
    best_date, best = max(days, key=lambda x: x[1])
    return {"total": sum(counts), "best_streak": best_streak, "best": best, "best_date": best_date,
            "average": sum(counts) / len(counts)}


def thousands(n):
    return f"{n:,}"


def short_date(d):
    return f"{MONTHS[d.month - 1]} {d.day}"


# --- Drawing -----------------------------------------------------------------------------------------------------
def mix(color, other, t):
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


class Iso:
    """Isometric projection: x = weeks (to the right), y = weekdays (to the left), z = height in pixels."""
    def __init__(self, cell_width):
        self.w, self.h = cell_width, cell_width / 2

    def p(self, x, y, z=0):
        return ((x - y) * self.w / 2, (x + y) * self.h / 2 - z)


def polygon(points, fill, extra=""):
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}" fill="{fill}"{extra}/>'


def line(a, b, color, width=0.8):
    return f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{color}" stroke-width="{width}"/>'


def tower(iso, gx, gy, h, t):
    """Gran Torre Costanera (Santiago, Chile), after its photos: a slender square plan, straight up to about half its
    height and then curving inwards to the top; a light vertical stripe down the middle of each facade; a flat top
    with the glass facade rising above the roof and thin masts at the corners."""
    P = iso.p
    m, curve, start = 0.2, 0.11, 0.5  # plan inset, how much it narrows at the top, and from which height

    def inset(z):
        f = max(0.0, (z / h - start) / (1 - start))
        return m + curve * f ** 1.6

    base = t["tower"]
    left, roof, stripe = mix(base, "#000000", 0.28), mix(base, "#ffffff", 0.25), mix(base, "#ffffff", 0.55)
    s = []
    segments = 14
    cx, cy = gx + 0.5, gy + 0.5
    for k in range(segments):
        z0, z1 = h * k / segments, h * (k + 1) / segments
        r0, r1 = 0.5 - inset(z0), 0.5 - inset(z1)  # half the plan width
        # Right face (x = cx + r) and left face (y = cy + r).
        s.append(polygon([P(cx + r0, cy - r0, z0), P(cx + r0, cy + r0, z0), P(cx + r1, cy + r1, z1), P(cx + r1, cy - r1, z1)], base))
        s.append(polygon([P(cx - r0, cy + r0, z0), P(cx + r0, cy + r0, z0), P(cx + r1, cy + r1, z1), P(cx - r1, cy + r1, z1)], left))
        a0, a1 = 0.045 * r0 / 0.3, 0.045 * r1 / 0.3  # the middle stripe narrows with the tower
        s.append(polygon([P(cx + r0, cy - a0, z0), P(cx + r0, cy + a0, z0), P(cx + r1, cy + a1, z1), P(cx + r1, cy - a1, z1)], stripe, ' fill-opacity=".85"'))
        s.append(polygon([P(cx - a0, cy + r0, z0), P(cx + a0, cy + r0, z0), P(cx + a1, cy + r1, z1), P(cx - a1, cy + r1, z1)], stripe, ' fill-opacity=".6"'))
        for zz in (z0 + (z1 - z0) / 3, z0 + 2 * (z1 - z0) / 3):  # very soft floor lines
            r = 0.5 - inset(zz)
            s.append(line(P(cx + r, cy - r, zz), P(cx + r, cy + r, zz), t["lines"], 0.6))
            s.append(line(P(cx - r, cy + r, zz), P(cx + r, cy + r, zz), t["lines"], 0.6))
    r = 0.5 - inset(h)
    s.append(polygon([P(cx - r, cy - r, h), P(cx + r, cy - r, h), P(cx + r, cy + r, h), P(cx - r, cy + r, h)], roof))
    # The facade rises above the roof as a glass parapet, with masts at the corners.
    glass, mast = 7, 15
    for pts in ([P(cx + r, cy - r, h), P(cx + r, cy + r, h), P(cx + r, cy + r, h + glass), P(cx + r, cy - r, h + glass)],
                [P(cx - r, cy + r, h), P(cx + r, cy + r, h), P(cx + r, cy + r, h + glass), P(cx - r, cy + r, h + glass)]):
        s.append(polygon(pts, base, f' fill-opacity=".35" stroke="{t["crown"]}" stroke-width=".6"'))
    for ex, ey in ((cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)):
        s.append(line(P(ex, ey, h), P(ex, ey, h + mast), t["crown"], 1.0))
    return s, P(cx - r, cy - r, h + mast)


def windows(P, face, x0, y0, x1, y1, z0, z1, base, t, seed):
    """Windows on a facade, only at night (dark theme): a row every 7 px, some of them lit."""
    s = []
    if not t["window_off"]:
        return s
    rows = int((z1 - z0 - 5) // 7)
    if rows < 1:
        return s
    columns = 3
    for f in range(rows):
        za, zb = z0 + 4 + f * 7, z0 + 4 + f * 7 + 3.6
        for k in range(columns):
            u0, u1 = (k + 0.22) / columns, (k + 0.78) / columns
            if face == "right":  # x = x1, along y
                pts = [P(x1, y0 + (y1 - y0) * u0, za), P(x1, y0 + (y1 - y0) * u1, za), P(x1, y0 + (y1 - y0) * u1, zb), P(x1, y0 + (y1 - y0) * u0, zb)]
            else:  # y = y1, along x
                pts = [P(x0 + (x1 - x0) * u0, y1, za), P(x0 + (x1 - x0) * u1, y1, za), P(x0 + (x1 - x0) * u1, y1, zb), P(x0 + (x1 - x0) * u0, y1, zb)]
            chance = (seed >> ((f * columns + k) % 120)) & 0xFF
            if t["window_off"] and chance / 255 > t["lit"]:
                color, opacity = t["window_off"], 0.55
            else:
                color = t["window"]
                opacity = (0.55 + 0.4 * (chance / 255)) if t["window_off"] else (0.38 if face == "right" else 0.22)
            s.append(polygon(pts, color, f' fill-opacity="{opacity:.2f}"'))
    return s


def prism(P, x0, y0, x1, y1, z0, z1, base, t, seed=0):
    """A box from z0 to z1: right and left faces with windows, and a flat roof with a thin edge."""
    left, roof = mix(base, "#000000", 0.25), mix(base, "#ffffff", 0.22)
    s = [polygon([P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1), P(x1, y0, z1)], base),
         polygon([P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)], left)]
    s += windows(P, "right", x0, y0, x1, y1, z0, z1, base, t, seed)
    s += windows(P, "left", x0, y0, x1, y1, z0, z1, base, t, seed >> 7)
    s.append(polygon([P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)], roof,
                     f' stroke="{mix(base, "#000000", 0.12)}" stroke-width=".7"'))
    return s


def variant(day):
    """A fixed number per date, so a building keeps its shape from one day to the next."""
    return int(hashlib.md5(day.isoformat().encode()).hexdigest(), 16)


def house(iso, gx, gy, h, base, t, v, detail=False):
    """A house with a gabled roof; the ridge runs along the weeks or along the weekdays, depending on the date.
    With `detail` (in meters) it also has a chimney, a door and windows, by day as well."""
    P = iso.p
    m = 0.2
    x0, y0, x1, y1 = gx + m, gy + m, gx + 1 - m, gy + 1 - m
    wall, rise = max(6.0, h * 0.55), max(6.0, h * 0.5)
    right, left = base, mix(base, "#000000", 0.25)
    sun, shade = mix(base, "#000000", 0.22), mix(base, "#000000", 0.42)
    s = []

    def chimney():
        if detail:
            cx, cy = (x0 + 0.1, y0 + 0.12) if v % 2 == 0 else (x0 + 0.12, y0 + 0.1)
            s.extend(prism(P, cx, cy, cx + 0.1, cy + 0.1, wall * 0.9, wall + rise * 0.85, mix(base, "#000000", 0.1), {"window_off": None}))
    if v % 2 == 0:  # ridge along the weeks
        ym, top = (y0 + y1) / 2, wall + rise
        s.append(polygon([P(x0, y0, wall), P(x1, y0, wall), P(x1, ym, top), P(x0, ym, top)], shade))
        chimney()
        s.append(polygon([P(x1, y0, 0), P(x1, y1, 0), P(x1, y1, wall), P(x1, ym, top), P(x1, y0, wall)], right))
        s.append(polygon([P(x0, y1, 0), P(x1, y1, 0), P(x1, y1, wall), P(x0, y1, wall)], left))
        s.append(polygon([P(x0, y1, wall), P(x1, y1, wall), P(x1, ym, top), P(x0, ym, top)], sun))
    else:  # ridge along the weekdays
        xm, top = (x0 + x1) / 2, wall + rise
        s.append(polygon([P(x0, y0, wall), P(x0, y1, wall), P(xm, y1, top), P(xm, y0, top)], shade))
        chimney()
        s.append(polygon([P(x1, y0, 0), P(x1, y1, 0), P(x1, y1, wall), P(x1, y0, wall)], right))
        s.append(polygon([P(x0, y1, 0), P(x1, y1, 0), P(x1, y1, wall), P(xm, y1, top), P(x0, y1, wall)], left))
        s.append(polygon([P(x1, y0, wall), P(x1, y1, wall), P(xm, y1, top), P(xm, y0, top)], sun))
    if detail:  # a door on the right, a window on the left; lit at night
        door = mix(base, "#000000", 0.45)
        pane, op = (t["window"], ' fill-opacity=".85"') if t["window_off"] else (mix(base, "#ffffff", 0.6), "")
        dy = y0 + (y1 - y0) * 0.55
        s.append(polygon([P(x1, dy, 0), P(x1, dy + 0.16, 0), P(x1, dy + 0.16, wall * 0.62), P(x1, dy, wall * 0.62)], door))
        wy = y0 + (y1 - y0) * 0.12
        s.append(polygon([P(x1, wy, wall * 0.32), P(x1, wy + 0.14, wall * 0.32), P(x1, wy + 0.14, wall * 0.7), P(x1, wy, wall * 0.7)], pane, op))
        for wx in (x0 + (x1 - x0) * 0.18, x0 + (x1 - x0) * 0.6):
            s.append(polygon([P(wx, y1, wall * 0.32), P(wx + 0.14, y1, wall * 0.32), P(wx + 0.14, y1, wall * 0.7), P(wx, y1, wall * 0.7)], pane, op))
        return s
    if not t["window_off"]:  # by day, no windows
        return s
    vy = y0 + (y1 - y0) * 0.38
    s.append(polygon([P(x1, vy, wall * 0.3), P(x1, vy + 0.18, wall * 0.3), P(x1, vy + 0.18, wall * 0.72), P(x1, vy, wall * 0.72)], t["window"], ' fill-opacity=".8"'))
    return s


def building(iso, gx, gy, h, base, t, v):
    """A building: variety comes from the plan (wide, regular or slender) and, on tall ones, a clean setback."""
    P = iso.p
    m = (0.1, 0.15, 0.21)[v % 3]
    x0, y0, x1, y1 = gx + m, gy + m, gx + 1 - m, gy + 1 - m
    seed = v >> 8
    if h > 75 and (v >> 4) % 3 == 0 and m < 0.2:
        cut, r = round(h * 0.72 / 7) * 7, 0.1
        return (prism(P, x0, y0, x1, y1, 0, cut, base, t, seed)
                + prism(P, x0 + r, y0 + r, x1 - r, y1 - r, cut, h, base, t, seed >> 40))
    return prism(P, x0, y0, x1, y1, 0, h, base, t, seed)


def park(iso, gx, gy, t, v):
    """Trees or, now and then, a fountain."""
    P = iso.p
    s = []
    if v % 3 == 0:
        X, Y = P(gx + 0.5, gy + 0.5)
        rx = iso.w * 0.24
        s.append(f'<ellipse cx="{X:.1f}" cy="{Y:.1f}" rx="{rx:.1f}" ry="{rx / 2:.1f}" fill="{t["water"]}" stroke="{mix(t["grass"], "#000000", 0.25)}" stroke-width="2"/>')
        s.append(line((X, Y), (X, Y - 9), t["wave"], 1.4))
        s.append(f'<circle cx="{X:.1f}" cy="{Y - 10:.1f}" r="2.2" fill="{t["wave"]}"/>')
        return s
    for ox, oy, tree_height in ((0.32, 0.36, 9), (0.66, 0.62, 12), (0.3, 0.7, 7)):
        foot, top = P(gx + ox, gy + oy), P(gx + ox, gy + oy, tree_height)
        s.append(line(foot, top, t["trunk"], 1.4))
        s.append(f'<circle cx="{top[0]:.1f}" cy="{top[1]:.1f}" r="{3.2 + tree_height / 6:.1f}" fill="{t["tree"]}"/>')
    return s


def font_css():
    def b64(name):
        with open(os.path.join(HERE, "fonts", name), "rb") as f:
            return base64.b64encode(f.read()).decode()
    return ("@font-face{font-family:Bric;src:url(data:font/woff2;base64,%s) format('woff2');font-weight:800}"
            "@font-face{font-family:Int;src:url(data:font/woff2;base64,%s) format('woff2');font-weight:400}"
            "@font-face{font-family:Int;src:url(data:font/woff2;base64,%s) format('woff2');font-weight:600}"
            % (b64("bricolage-800.woff2"), b64("inter-400.woff2"), b64("inter-600.woff2")))


def skyline_cells(days):
    """A square plot, tallest days at the back and quiet ones in front, so every landmark can be seen.

    Cells are filled from the back corner outwards, ring by ring, and within a ring from the middle out.
    Days go in by height (ties by date), so the same data always gives the same city."""
    side = math.ceil(math.sqrt(len(days)))
    spots = sorted(((x, y) for x in range(side) for y in range(side)), key=lambda q: (q[0] + q[1], abs(q[0] - q[1]), q[0]))
    ranked = sorted(days, key=lambda dc: (-dc[1], dc[0]))
    # Strictly by height, each ring would be one row of the same landmark. Past the five tallest, each day moves
    # back or forward by up to a third of the plot, so rows mix while the skyline stays at the back. The date
    # decides how far, so the city is stable.
    n = len(ranked)
    ranked = sorted(enumerate(ranked), key=lambda r: r[0] / n + (0 if r[0] < 5 else 0.33 * (variant(r[1][0]) % 1000) / 1000))
    ranked = [dc for _, dc in ranked]
    return [(x, y, d, c) for (x, y), (d, c) in zip(spots, ranked)], side, side


def folded_cells(days, gap=1):
    """GitHub's calendar, folded: weeks left to right and weekdays top to bottom, as on GitHub, but the weeks wrap into
    bands like the lines of a page, with a street between bands. The number of bands makes the plot as square as it can be."""
    first = days[0][0] - dt.timedelta(days=(days[0][0].weekday() + 1) % 7)  # Sunday of the first week
    weeks = (days[-1][0] - first).days // 7 + 1
    bands = min(range(1, 5), key=lambda b: abs(math.ceil(weeks / b) - (7 * b + gap * (b - 1))))
    per = math.ceil(weeks / bands)
    cells = []
    for d, c in days:
        w = (d - first).days // 7
        cells.append((w % per, (w // per) * (7 + gap) + (d.weekday() + 1) % 7, d, c))
    return cells, per, bands * 7 + gap * (bands - 1)


def city(days, e, today, t, css, meters=False, power=0.8, layout="calendar", mono=False, months=6):
    if mono:
        t = dict(t, mono=True, trunk=mix(t["tree"], "#000000", 0.45))
    if layout == "months":  # a town with a neighbourhood for each month (months.py)
        import months as town
        return town.draw(days, e, today, t, css, meters, power, months)
    skyline = layout in ("skyline", "folded")  # both fit a square-ish plot in the card
    hero = meters and skyline  # the landmarks are the point: the figures go in a row on top, and the city gets the card
    width, height = 860, 600 if hero else 520 if meters else 470
    if skyline:
        cells, weeks, rows = skyline_cells(days) if layout == "skyline" else folded_cells(days)
        iso = Iso(min(46, 2 * 470 / (weeks + rows)))
    else:
        iso = Iso(46 if meters else 40)
        first = days[0][0] - dt.timedelta(days=(days[0][0].weekday() + 1) % 7)  # Sunday of the first week
        cells = [((d - first).days // 7, (d.weekday() + 1) % 7, d, c) for d, c in days]
        weeks, rows = max(c[0] for c in cells) + 1, 7
    peak = max(c for _, c in days) or 1
    max_height = 165

    # Everything is drawn around (0, 0) first, then centred in the right half of the card.
    drawing = []
    g = t["ground"]
    thickness = 10
    P = iso.p
    sx0, sy0, sx1, sy1 = -0.25, -0.25, weeks + 0.25, rows + 0.25
    drawing.append(polygon([P(sx1, sy0), P(sx1, sy1), P(sx1, sy1, -thickness), P(sx1, sy0, -thickness)], g[2]))
    drawing.append(polygon([P(sx0, sy1), P(sx1, sy1), P(sx1, sy1, -thickness), P(sx0, sy1, -thickness)], g[1]))
    drawing.append(polygon([P(sx0, sy0), P(sx1, sy0), P(sx1, sy1), P(sx0, sy1)], g[0]))
    if hero:  # a model on a table: a strip of turf along the top of its sides
        turf = mix(t["grass"], "#000000", 0.08 if t["window_off"] else 0.18)
        drawing.append(polygon([P(sx1, sy0), P(sx1, sy1), P(sx1, sy1, -3), P(sx1, sy0, -3)], turf))
        drawing.append(polygon([P(sx0, sy1), P(sx1, sy1), P(sx1, sy1, -3), P(sx0, sy1, -3)], mix(turf, "#000000", 0.15)))
    if layout == "folded":  # the street between bands of weeks, and the months along each band, as on GitHub
        road = mix(g[0], "#ffffff", 0.1) if t["window_off"] else mix(g[0], "#000000", 0.2)
        dash = mix(road, "#ffffff", 0.5)
        bands = sorted({gy // 8 for _, gy, _, _ in cells})
        for b in bands[1:]:
            y = b * 8 - 1
            drawing.append(polygon([P(sx0, y + 0.1), P(sx1, y + 0.1), P(sx1, y + 0.9), P(sx0, y + 0.9)], road))
            for k in range(weeks):
                drawing.append(line(P(k + 0.3, y + 0.5), P(k + 0.7, y + 0.5), dash, 1.2))
        labels = []
        seen = set()
        for gx, gy, day, _ in sorted(cells, key=lambda k: k[2]):
            key = (gy // 8, day.month)
            if day.day <= 7 and key not in seen and (gy % 8) == 0:
                seen.add(key)
                # The back band has its months behind it; the front one, in front of it, where buildings do not hide them.
                front = gy // 8 == bands[-1] and len(bands) > 1
                labels.append((gx, gy + 7.9 if front else gy - 0.45, MONTHS[day.month - 1]))
        month_labels = labels
    else:
        month_labels = []
    # Days without contributions: alone they are parks; touching another empty day, they are water.
    empty = {(gx, gy) for gx, gy, _, c in cells if not c}

    def is_water(gx, gy):
        return any((gx + a, gy + b) in empty for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    for gx, gy in sorted(empty, key=lambda k: (k[0] + k[1], k[0])):
        if is_water(gx, gy):
            # Neighbouring water cells touch, so they read as one lake.
            gap = lambda a, b: 0.0 if (gx + a, gy + b) in empty else 0.08
            x0, x1, y0, y1 = gx + gap(-1, 0), gx + 1 - gap(1, 0), gy + gap(0, -1), gy + 1 - gap(0, 1)
            drawing.append(polygon([P(x0, y0, -1), P(x1, y0, -1), P(x1, y1, -1), P(x0, y1, -1)], t["water"]))
            for ox, oy in ((0.3, 0.35), (0.55, 0.65)):
                drawing.append(line(P(gx + ox, gy + oy, -1), P(gx + ox + 0.18, gy + oy - 0.04, -1), t["wave"], 1.1))
        else:
            drawing.append(polygon([P(gx + .08, gy + .08), P(gx + .92, gy + .08), P(gx + .92, gy + .92), P(gx + .08, gy + .92)], t["grass"]))
    if hero:  # every built day stands on its own lot, so streets show between them
        lot = mix(g[0], "#ffffff", 0.05) if t["window_off"] else mix(g[0], "#ffffff", 0.6)
        curb = mix(g[0], "#000000", 0.12) if t["window_off"] else mix(g[0], "#000000", 0.07)
        for gx, gy, _, c in cells:
            if c:
                drawing.append(polygon([P(gx + .06, gy + .06), P(gx + .94, gy + .06), P(gx + .94, gy + .94), P(gx + .06, gy + .94)], lot,
                                       f' stroke="{curb}" stroke-width=".8"'))
        if layout == "folded":  # the rest of this week: lots marked out, waiting for their days
            rest = [(today + dt.timedelta(days=i), 0) for i in range(1, 7)]
            rest = rest[:next((i for i, (d, _) in enumerate(rest) if d.weekday() == 6), len(rest))]  # up to Saturday
            for gx, gy, _, _ in folded_cells(days + rest)[0][len(days):]:
                if gy < rows:
                    drawing.append(polygon([P(gx + .1, gy + .1), P(gx + .9, gy + .1), P(gx + .9, gy + .9), P(gx + .1, gy + .9)], "none",
                                           f' stroke="{curb}" stroke-width=".9" stroke-dasharray="3 2"'))

    # In meters: every landmark on one scale. The tallest fills the card; `power` 1 is a true scale, and less than 1 lifts the small ones.
    real = {day: landmarks.nearest(c, variant(day)) for _, _, day, c in cells if c} if meters else {}
    top = max((m[0] for m in real.values()), default=1)
    label = None
    # In meters the city also has light: every landmark throws its shadow on the ground (they are all drawn here, under
    # every building), and the far ones fade a little into the air.
    shadows, under = [], len(drawing)
    depth = max(1, weeks + rows - 2)
    for gx, gy, day, c in sorted(cells, key=lambda k: (k[0] + k[1], k[0])):
        if not c:
            if not is_water(gx, gy):
                drawing += park(iso, gx, gy, t, variant(day))
            continue
        level = min(3, int(4 * c / peak - 1e-9))
        if hero and t["window_off"] and (gx + gy) % 2 == 0:  # a street lamp at the back corner of the lot, lit at night
            foot, head = P(gx, gy), P(gx, gy, 8)
            drawing.append(line(foot, head, mix(g[0], "#ffffff", 0.25), 0.8))
            drawing.append(f'<circle cx="{head[0]:.1f}" cy="{head[1]:.1f}" r="3.2" fill="{t["window"]}" fill-opacity=".16"/>')
            drawing.append(f'<circle cx="{head[0]:.1f}" cy="{head[1]:.1f}" r="1" fill="{t["window"]}"/>')
        if meters:
            m, _, how, _ = real[day]
            h, base = max(9, (200 if skyline and not hero else 210 if hero else 230) * (m / top) ** power), t["greens"][min(3, int(4 * (c / peak) ** 0.5))]
            if skyline and h > 40:  # a plaza under the big ones: the taller, the wider and higher its base
                f = min(1.0, (h - 40) / 120)
                r, z = 0.36 + 0.12 * f, 1 + 3 * f
                drawing += prism(iso.p, gx + 0.5 - r, gy + 0.5 - r, gx + 0.5 + r, gy + 0.5 + r, 0, z, g[0] if f < 1 else mix(g[0], "#000000", 0.04), {"window_off": None}, 0)
            fog = 0.22 * max(0.0, 1 - (gx + gy) / depth)
            if how:
                parts, tip = landmarks.draw(real[day], iso.p, gx, gy, h, base, t, fog, shadows)
                drawing += parts
            else:
                drawing += house(iso, gx, gy, h, mix(base, t["background"], fog), t, variant(day), detail=True)
                tip = iso.p(gx + 0.5, gy + 0.5, h)
                sx, sy = landmarks.SUN[0] / iso.w, landmarks.SUN[1] / iso.w
                z = max(6.0, h * 0.55) + max(6.0, h * 0.5) * 0.6
                shadows.append(landmarks.shadow_polygon([iso.p(x, y) for x in (gx + 0.2, gx + 0.8) for y in (gy + 0.2, gy + 0.8)]
                                                        + [iso.p(x + sx * z, y + sy * z) for x in (gx + 0.2, gx + 0.8) for y in (gy + 0.2, gy + 0.8)]))
            label = tip if day == e["best_date"] else label
        elif day == e["best_date"]:
            parts, label = tower(iso, gx, gy, max_height * 1.15, t)
            drawing += parts
        else:
            h = 6 + (max_height * 0.82 - 6) * (c / peak) ** 0.8
            if h < 22:  # small days are houses
                drawing += house(iso, gx, gy, h, t["greens"][level], t, variant(day))
            else:
                drawing += building(iso, gx, gy, h, t["greens"][level], t, variant(day))

    if shadows:
        ground = " ".join(f"{x:.1f},{y:.1f}" for x, y in (P(sx0, sy0), P(sx1, sy0), P(sx1, sy1), P(sx0, sy1)))
        drawing[under:under] = [f'<clipPath id="cc-ground"><polygon points="{ground}"/></clipPath>'
                                f'<g clip-path="url(#cc-ground)" fill="#000000" opacity="{".5" if t["window_off"] else ".16"}">'
                                + "".join(shadows) + "</g>"]

    # Framing: the city on the right, centred in its space.
    xs, ys = [], []
    for s in drawing:
        if "points=" in s:
            for pair in s.split('points="')[1].split('"')[0].split():
                x, y = map(float, pair.split(","))
                xs.append(x); ys.append(y)
    area_x0, area_x1, area_y0, area_y1 = (24, width - 24, 150, height - 36) if hero else (330, width - 30, 40, height - 30)
    side = 1 if skyline else -1  # skyline: the caption goes right of the tip, where the plot leaves room
    if label and skyline:
        ys.append(label[1] - 46)
        xs.append(label[0] + side * 200)
    grow = 2.4 if hero else 1.35 if layout == "folded" else 1.0  # the folded plot is small: it may grow to fill the card
    scale = min(grow, (area_x1 - area_x0) / (max(xs) - min(xs)), (area_y1 - area_y0) / (max(ys) - min(ys))) if skyline else 1.0
    dx = area_x0 + (area_x1 - area_x0 - scale * (max(xs) - min(xs))) / 2 - scale * min(xs)
    dy = area_y0 + (area_y1 - area_y0 - scale * (max(ys) - min(ys))) / 2 - scale * min(ys)

    n = len(days)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" '
         f'aria-label="My last {n} days on GitHub: {thousands(e["total"])} contributions, as a city">',
         f"<defs><style>{css}</style>{landmarks.defs(t) if meters else ''}</defs>",
         f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="14" fill="{t["background"]}" stroke="{t["border"]}"/>',
         f'<g transform="translate({dx:.1f},{dy:.1f})' + (f' scale({scale:.3f})' if scale != 1 else "") + '">', *drawing]
    if hero and t["window_off"]:  # a few stars, only in the sky behind the city, away from the words
        to_card = lambda q: (dx + scale * q[0], dy + scale * q[1])      # noqa: E731
        (lx, ly), (tx, ty), (rx, ry) = to_card(P(sx0, sy1)), to_card(P(sx0, sy0)), to_card(P(sx1, sy0))
        box = (label[0] * scale + dx - 10, label[1] * scale + dy - 60, label[0] * scale + dx + 240, label[1] * scale + dy) if label else None
        stars, seed = [], 7
        for _ in range(90):
            seed = (seed * 1103515245 + 12345) % 2 ** 31
            x, y, r = 30 + (seed % 800), 150 + (seed >> 10) % 260, 0.5 + (seed >> 20) % 7 / 10
            edge = ly + (ty - ly) * (x - lx) / (tx - lx) if x < tx else ty + (ry - ty) * (x - tx) / (rx - tx)
            if y < edge - 12 and not (box and box[0] < x < box[2] and box[1] < y < box[3]):
                stars.append(f'<circle cx="{x}" cy="{y}" r="{r:.1f}" fill="#c9d1d9" fill-opacity="{0.25 + (seed >> 15) % 5 / 10:.2f}"/>')
        s[3:3] = stars[:40]
    elif hero:  # by day, a soft green light behind the city
        cx, cy = dx + scale * (min(xs) + max(xs)) / 2, dy + scale * (min(ys) + max(ys)) / 2
        s[1] = s[1].replace("</defs>", '<radialGradient id="cc-glow"><stop offset="0" stop-color="#dafbe1" stop-opacity=".9"/>'
                                       '<stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient></defs>')
        s.insert(3, f'<ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="{scale * (max(xs) - min(xs)) * 0.62:.0f}" ry="{scale * (max(ys) - min(ys)) * 0.5:.0f}" fill="url(#cc-glow)"/>')
    for gx, gy, name in month_labels:  # on the ground, beside the band, at its first week
        X, Y = iso.p(gx + 0.2, gy)
        s.append(f'<text x="{X:.1f}" y="{Y:.1f}" font-family="Int" font-weight="600" font-size="{11 / scale:g}" fill="{t["muted"]}" '
                 f'transform="rotate(26.57 {X:.1f} {Y:.1f})">{name}</text>')
    if label:
        ex, ey = label
        anchor, k = ("start", 1 / scale) if skyline else ("end", 1)  # the caption keeps its size when the city shrinks
        s.append(line((ex, ey - 4), (ex + side * 26, ey - 26), t["muted"], 0.8 * k))
        s.append(f'<text x="{ex + side * 30:.1f}" y="{ey - 30:.1f}" text-anchor="{anchor}" font-family="Int" font-weight="600" '
                 f'font-size="{12 * k:g}" fill="{t["text"]}">{thousands(e["best"])} in a day · {short_date(e["best_date"])}</text>')
        if meters:
            m, name = real[e["best_date"]][:2]
            s.append(f'<text x="{ex + side * 30:.1f}" y="{ey - 30 + 15 * k:.1f}" text-anchor="{anchor}" font-family="Int" font-size="{11 * k:g}" fill="{t["muted"]}">{name}, {m} m</text>')
    s.append("</g>")

    x = 40
    s.append(f'<text x="{x}" y="{50 if hero else 62}" font-family="Int" font-weight="600" font-size="14" fill="{t["muted"]}">'
             f'My last {n} days on GitHub{", 1 contribution = 1 meter" if meters else ""}</text>')
    figures = [(thousands(e["total"]), "contributions"), (f'{e["best_streak"]} days', "best streak"),
               (thousands(e["best"]), "most in a day"), (f'{e["average"]:.1f}', "daily average")]
    for i, (number, caption) in enumerate(figures if hero else []):  # in a row, with a thin rule between them
        cx = x + i * 196
        if i:
            s.append(f'<line x1="{cx - 22}" y1="76" x2="{cx - 22}" y2="122" stroke="{t["border"]}" stroke-width="1"/>')
        s.append(f'<text x="{cx}" y="106" font-family="Bric" font-weight="800" font-size="36" fill="{t["text"]}">{number}</text>')
        s.append(f'<text x="{cx + 1}" y="126" font-family="Int" font-weight="400" font-size="12" fill="{t["muted"]}">{caption}</text>')
    for i, (number, caption) in enumerate([] if hero else figures):
        y = 128 + i * 76
        s.append(f'<text x="{x}" y="{y}" font-family="Bric" font-weight="800" font-size="46" fill="{t["text"]}">{number}</text>')
        s.append(f'<text x="{x + 2}" y="{y + 26}" font-family="Int" font-weight="400" font-size="13" fill="{t["muted"]}">{caption}</text>')
    s.append(f'<text x="{x}" y="{height - 26}" font-family="Int" font-weight="400" font-size="11" fill="{t["muted"]}">'
             f'Includes private repos · {short_date(today)}, {today.year}</text>')
    s.append("</svg>")
    return "\n".join(s) + "\n"


def main():
    ap = argparse.ArgumentParser(description="Draw your GitHub contributions as an isometric city.")
    ap.add_argument("--user", default=os.environ.get("GITHUB_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER"),
                    help="GitHub login (default: the repository owner when run in GitHub Actions)")
    ap.add_argument("--days", type=int, default=100, help="how many days to draw (default: 100)")
    ap.add_argument("--out", default=".", help="folder for city-light.svg and city-dark.svg")
    ap.add_argument("--timezone", default="UTC", help='IANA time zone that decides what "today" is, e.g. America/Santiago')
    ap.add_argument("--meters", action="store_true", help="one contribution is one meter: each day is the real landmark closest to that height")
    ap.add_argument("--layout", choices=("calendar", "folded", "skyline", "months"), default="calendar",
                    help="calendar: weeks by weekdays, like GitHub's (default); folded: the same calendar wrapped into bands, so the plot is square; skyline: a square plot, tallest days at the back; months: a town with a neighbourhood for each month")
    ap.add_argument("--months", type=int, default=6, help="with --layout months: how many months, this one included (default: 6, at most 12)")
    ap.add_argument("--mono", action="store_true", help="every landmark in the calendar's greens, as light or dark as its real colours")
    ap.add_argument("--power", type=float, default=0.8, help=argparse.SUPPRESS)
    ap.add_argument("--data", help="draw from a JSON file of [date, count] pairs instead of calling GitHub (for tests)")
    ap.add_argument("--sheet", action="store_true", help="only draw every landmark side by side: landmarks-light.svg and landmarks-dark.svg")
    a = ap.parse_args()
    a.months = max(1, min(12, a.months))  # GitHub gives at most a year at a time

    if a.sheet:
        for name in THEMES:
            with open(os.path.join(a.out, f"landmarks-{name}.svg"), "w", encoding="utf-8", newline="\n") as f:
                f.write(landmarks.sheet(THEMES, name))
        return
    try:
        from zoneinfo import ZoneInfo
        today = dt.datetime.now(ZoneInfo(a.timezone)).date()
    except Exception:
        sys.exit(f"Unknown time zone: {a.timezone}")
    if a.data:
        with open(a.data, encoding="utf-8") as f:
            days = [(dt.date.fromisoformat(d), c) for d, c in json.load(f)]
        today = days[-1][0]
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or sys.exit("Set GITHUB_TOKEN")
        if not a.user:
            sys.exit("Set --user (or GITHUB_USER)")
        start = today - dt.timedelta(days=a.days - 1)
        if a.layout == "months":  # whole months, from the first day of the oldest one
            import months as town
            start = town.months_back(today, a.months)[0]
        days = [d for d in fetch_calendar(token, a.user, start, today) if start <= d[0] <= today]
    if a.layout == "months":
        import months as town
        days = [d for d in days if d[0] >= town.months_back(today, a.months)[0]]
    e = summary(days)
    css = font_css()
    os.makedirs(a.out, exist_ok=True)
    for name, theme in THEMES.items():
        path = os.path.join(a.out, f"city-{name}.svg")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(city(days, e, today, theme, css, a.meters, a.power, a.layout, a.mono, a.months))
        print(f"{path}: {os.path.getsize(path) // 1024} KB")
    print(f"{len(days)} days, {e['total']} contributions, best streak {e['best_streak']}, "
          f"most in a day {e['best']} on {e['best_date']}")


if __name__ == "__main__":
    main()
