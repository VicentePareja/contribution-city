"""The life of the town of months: its traffic, its people and what there is in its squares and parks.

The traffic moves with CSS inside the SVG, which GitHub shows as it is. A browser paints the whole picture again for each
frame, so everything moves on one clock of `TICK` seconds, all in the same frame, and stops by itself after `RUN` seconds.
Whoever asks for less motion sees it still. Without animations (or before they start), everything is in its place.
"""
import math

import city as C
import landmarks

TICK, SPEED, RUN = 0.2, 0.8, 120      # seconds for each frame; cells per second; seconds before the traffic rests
EARLY = 0.008                         # everything is this much ahead of the clock, so no change falls between two frames of the screen
KINDS = ("white", "silver", "slate", "graphite", "taxi", "van", "bus")
HEADINGS = ((1, 0), (0, 1), (-1, 0), (0, -1))      # towards +x, +y, -x and -y


def shades(color, night):
    """The tones of a body: its right face, its left face and its top."""
    if night:
        color = C.mix(color, "#0d1117", 0.42)
    return color, C.mix(color, "#0d1117", 0.24), C.mix(color, "#ffffff", 0.06 if night else 0.18)


def solid(P, x0, y0, x1, y1, z0, z1, tones):
    right, left, top = tones
    return [C.polygon([P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1), P(x1, y0, z1)], right),
            C.polygon([P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)], left),
            C.polygon([P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)], top)]


def vehicle(w, kind, heading, night):
    """A vehicle seen from where it is heading: windscreen and lights when it comes to us, red lights when it goes away."""
    P = lambda x, y, z=0: ((x - y) * w / 2, (x + y) * w / 4 - z)      # noqa: E731
    dx, dy = heading

    def part(f0, f1, s, z0, z1, tones):
        """A box from f0 to f1 along the vehicle, and as wide as s to each side."""
        a, b = sorted((f0 * (dx + dy), f1 * (dx + dy)))
        return solid(P, a, -s, b, s, z0, z1, tones) if dx else solid(P, -s, a, s, b, z0, z1, tones)
    glass = ("#1b2430", "#141b25", "#1b2430") if night else ("#5b7288", "#43586c", "#7d93a8")
    tyre = ("#0b0e13",) * 3 if night else ("#22272e",) * 3
    toward = dx + dy > 0
    if kind == "bus":                                                         # red and white, with its row of windows
        L, S = 0.4, 0.092
        body, white = shades("#d8392f", night), shades("#f6f8fa", night)
        out = part(-L + 0.05, L - 0.05, S - 0.012, 0, 1.4, tyre) + part(-L, L, S, 1.0, 3.6, body)
        windows = ("#ffe9a8", "#e8cf8a", "#ffe9a8") if night else glass
        out += part(-L, L, S, 3.6, 6.2, windows) + part(-L, L, S, 6.2, 7.6, white)
        side = 1 if dx else 0
        for k in range(-3, 4):                                                 # its pillars
            q = k * 0.115
            a, b = (P(q, S, 3.6), P(q, S, 6.2)) if side else (P(S, q, 3.6), P(S, q, 6.2))
            out.append(C.line(a, b, body[1] if side else body[0], 0.6))
        top = 3.0
    else:
        L, S = (0.23, 0.088) if kind == "van" else (0.185, 0.08)
        paint = {"white": "#f6f8fa", "silver": "#c3cbd3", "slate": "#8193a5", "graphite": "#57606a", "taxi": "#24292f", "van": "#eef1f4"}[kind]
        tones = shades(paint, night)
        out = part(-L + 0.03, L - 0.03, S - 0.01, 0, 1.2, tyre) + part(-L, L, S, 0.9, 3.2, tones)
        if kind == "van":
            out += part(-L, L - 0.09, S, 3.2, 6.0, tones) + part(L - 0.09, L - 0.03, S - 0.008, 3.2, 5.0, glass)
        else:
            roof = shades("#f2c230", night) if kind == "taxi" else tones
            out += part(-L + 0.05, L - 0.09, S - 0.012, 3.2, 4.9, glass) + part(-L + 0.065, L - 0.105, S - 0.016, 4.9, 5.4, roof)
            if kind == "taxi":
                out += part(-0.035, 0.0, 0.02, 5.4, 6.4, ("#fff3c4",) * 3)
        top = 2.2
    color = ("#fffbe0" if night else "#fff6cf") if toward else ("#ff5a4f" if night else "#d8392f")
    for s in (-0.6, 0.6):                                                      # the lights on the face that looks at us
        cx, cy = P(L, s * S, top) if dx else P(s * S, L, top)
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{0.95 if night else 0.6}" fill="{color}"/>')
    if night and toward:                                                       # and what they light, ahead
        cx, cy = P(L + 0.34, 0) if dx else P(0, L + 0.34)
        out.insert(0, f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{w * 0.3:.1f}" ry="{w * 0.15:.1f}" fill="url(#cc-pool)"/>')
    else:
        x0, y0, x1, y1 = (-L, -S, L, S) if dx else (-S, -L, S, L)
        out.insert(0, C.polygon([P(x0 - 0.07, y0 + 0.05), P(x1 - 0.03, y0 + 0.05), P(x1 - 0.05, y1 + 0.07), P(x0 - 0.07, y1 + 0.07)], "#000000", ' fill-opacity=".2"'))
    return "".join(out)


def symbols(iso, t, pal):
    """Everything small that repeats, for the SVG's <defs>."""
    w, night = iso.w, bool(t["window_off"])
    P = lambda x, y, z=0: ((x - y) * w / 2, (x + y) * w / 4 - z)      # noqa: E731
    dim = lambda c: C.mix(c, "#0d1117", 0.4) if night else c      # noqa: E731
    s = [f'<g id="cc-v{k}{h}">{vehicle(w, kind, d, night)}</g>' for k, kind in enumerate(KINDS) for h, d in enumerate(HEADINGS)]
    # People: a head and a coat, three pixels tall.
    for i, (coat, legs) in enumerate((("#e5654f", "#3d444d"), ("#3f6fb5", "#30363d"), ("#f2c230", "#57606a"), ("#ffffff", "#3d444d"), ("#7a5ea8", "#24292f"), ("#24292f", "#57606a"))):
        s.append(f'<g id="cc-p{i}"><ellipse cx="-.7" cy=".1" rx="1.3" ry=".55" fill="#000" fill-opacity=".22"/><path d="M0 0V-1.7" stroke="{dim(legs)}" stroke-width="1.1"/>'
                 f'<path d="M0 -1.5V-3.3" stroke="{dim(coat)}" stroke-width="1.7" stroke-linecap="round"/><circle cx="0" cy="-4.7" r=".95" fill="{dim("#d9a47e")}"/></g>')
    # A bench, a table under its umbrella, a stall with its striped awning, a boat.
    wood = dim("#a9784a")
    bench = "".join(solid(P, -0.13, -0.03, 0.13, 0.03, 1.0, 1.6, (wood, C.mix(wood, "#000000", 0.2), C.mix(wood, "#ffffff", 0.2))))
    s.append(f'<g id="cc-bench">{bench}{C.line(P(-0.13, -0.03, 3), P(0.13, -0.03, 3), wood, 1.0)}</g>')
    for i, (a, b) in enumerate((("#ffffff", "#e5654f"), ("#ffffff", "#3fae5a"), ("#ffffff", "#f2b330"))):
        a, b = dim(a), dim(b)
        rim = [(0.17 * w * 0.7071 * math.cos(q * math.pi / 4 + 0.39), -6.4 + 0.17 * w * 0.3536 * math.sin(q * math.pi / 4 + 0.39)) for q in range(8)]
        wedges = "".join(C.polygon([rim[q], rim[(q + 1) % 8], (0, -9.6)], b if q % 2 else a) for q in (4, 5, 6, 7, 3, 0, 2, 1))
        s.append(f'<g id="cc-table{i}"><ellipse cx="-1.4" cy=".5" rx="{w * 0.12:.1f}" ry="{w * 0.06:.1f}" fill="#000" fill-opacity=".18"/><path d="M0 0V-7" stroke="{dim("#8b949e")}" stroke-width=".7"/>'
                 f'<ellipse cx="0" cy="-2.4" rx="{w * 0.07:.1f}" ry="{w * 0.035:.1f}" fill="{dim("#ffffff")}"/>{wedges}</g>')
        x0, y0, x1, y1, h = -0.17, -0.12, 0.17, 0.12, 7.4
        stall = solid(P, x0, y0, x1, y1, 0, 3.0, (dim("#d9b48a"), dim("#b98f63"), dim("#f1dcc0")))
        for q in range(5):                                                     # fruit, then posts, then the awning in stripes
            cx, cy = P(x0 + 0.05 + q * 0.06, 0.05, 3.4)
            stall.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="1" fill="{dim(("#e5654f", "#f2b330", "#3fae5a")[(q + i) % 3])}"/>')
        stall += [C.line(P(px, py, 0), P(px, py, h), dim("#8b949e"), 0.6) for px, py in ((x1, y0), (x1, y1), (x0, y1))]
        n = 6
        for q in range(n):
            u0, u1 = x0 - 0.03 + (x1 - x0 + 0.06) * q / n, x0 - 0.03 + (x1 - x0 + 0.06) * (q + 1) / n
            c = b if q % 2 else a
            stall.append(C.polygon([P(u0, y0, h + 2.6), P(u1, y0, h + 2.6), P(u1, y1 + 0.06, h), P(u0, y1 + 0.06, h)], c))
            stall.append(C.polygon([P(u0, y1 + 0.06, h), P(u1, y1 + 0.06, h), P(u1, y1 + 0.06, h - 1.3), P(u0, y1 + 0.06, h - 1.3)], C.mix(c, "#000000", 0.12)))
        stall.append(C.polygon([P(x1 + 0.03, y0, h + 2.6), P(x1 + 0.03, y1 + 0.06, h), P(x1 + 0.03, y1 + 0.06, h - 1.3), P(x1 + 0.03, y0, h + 1.3)], C.mix(b, "#000000", 0.06)))
        s.append(f'<g id="cc-stall{i}">{"".join(stall)}</g>')
        s.append(f'<g id="cc-boat{i}"><path d="M-3.6 -.6L3.6 -.6L2.4 1.2H-2.4Z" fill="{dim("#ffffff")}"/><path d="M0 -.6V-8" stroke="{dim("#8b949e")}" stroke-width=".5"/>'
                 f'<path d="M.4 -7.8L3.4 -1.6H.4Z" fill="{b}"/><path d="M-.4 -6.8L-2.6 -1.6H-.4Z" fill="{a}"/></g>')
    s.append('<g id="cc-ball"><circle cx="0" cy="-1" r="1" fill="#ffffff" stroke="#30363d" stroke-width=".3"/></g>')
    s.append(f'<g id="cc-swing"><path d="M-4 0L-2.6 -6L-1.2 .7M2 3L3.4 -3L4.8 3.7M-2.6 -6L3.4 -3" fill="none" stroke="{dim("#e5654f")}" stroke-width=".9" stroke-linecap="round" stroke-linejoin="round"/>'
             f'<path d="M-.9 -5.1V-1.4M1.7 -3.9V-.1" stroke="{dim("#57606a")}" stroke-width=".5"/><path d="M-1.7 -1.6L-.1 -.9M.9 -.3L2.5 .5" stroke="{dim("#f2c230")}" stroke-width="1"/></g>')
    s.append(f'<g id="cc-slide"><path d="M-3 -1V-6.4M-1.6 -.3V-5.7" stroke="{dim("#57606a")}" stroke-width=".6"/><path d="M-3 -6.4L-1.6 -5.7M-3 -4.6L-1.6 -3.9M-3 -2.8L-1.6 -2.1" stroke="{dim("#57606a")}" stroke-width=".5"/>'
             f'<path d="M-2.3 -6.1Q1 -5 2 -1.4T5 1.2" fill="none" stroke="{dim("#f2c230")}" stroke-width="2"/></g>')
    return "".join(s)


class Traffic:
    """The circuits, and what drives round them. Each month has its own, clockwise and close to it, and a big one goes the
    other way round the town: on the right side of the road, always, and so no two of them ever cross."""

    def __init__(self, town, edge, ring, avenue, seed):
        a, out, near = edge + ring / 2, 0.2, 0.44
        self.rules, self.cars, self.seed = [], [], seed
        for i in range(len(town.firsts)):
            c, r = i % town.cols, i // town.cols
            back = a + out if r == town.rows - 1 else town.top[r] - avenue / 2 + near
            front = town.Y - a - out if r == 0 else town.top[r - 1] - avenue / 2 - near
            left = a + out if c == 0 else town.origin(i)[0] - avenue / 2 + near
            right = town.X - a - out if c == town.cols - 1 else town.origin(i)[0] + 7 + avenue / 2 - near
            k = town.rows - 1 - r                                              # the back row is drawn first
            sides = [((left, back), (right, back), (1, 0) if k == 0 else (2, k - 1, 1, 0, 2)),
                     ((right, back), (right, front), (3, 1) if c == town.cols - 1 else (2, k, 0, 2 * c + 1, 0)),
                     ((right, front), (left, front), (3, 2) if r == 0 else (2, k, 1, 0, 0)),
                     ((left, front), (left, back), (1, 1) if c == 0 else (2, k, 0, 2 * c - 1, 2))]
            self.circuit(sides, (0, 1, 2, 3), 3)
        x0, y0, x1, y1 = a - out, a - out, town.X - a + out, town.Y - a + out
        self.circuit([((x1, y0), (x0, y0), (1, 0)), ((x0, y0), (x0, y1), (1, 1)), ((x0, y1), (x1, y1), (3, 2)), ((x1, y1), (x1, y0), (3, 1))], (2, 1, 0, 3), 8)

    def dice(self, n):
        self.seed = (self.seed * 1103515245 + 12345) % 2 ** 31
        return (self.seed >> 8) % n

    def circuit(self, sides, headings, vehicles):
        ticks = [max(1, round((abs(b[0] - a[0]) + abs(b[1] - a[1])) / SPEED / TICK)) for a, b, _ in sides]
        total, name = sum(ticks), f"cc-r{len(self.rules)}"
        self.rules.append((name, total, ticks, [(a, b) for a, b, _ in sides]))
        start = self.dice(total)
        for v in range(vehicles):
            kind = 6 if v == 0 else (0, 1, 2, 3, 4, 5, 0, 4)[self.dice(8)]
            self.cars.append((name, total, ticks, sides, headings, kind, (start + round(total * (v + 0.12 * self.dice(4)) / vehicles)) % total))

    def css(self, P):
        """One rule for each side of each circuit: out of sight, then along it frame by frame, and out of sight again."""
        out = ["@media(prefers-reduced-motion:reduce){.cc-go{animation:none!important}}"]
        hide = "transform:translate(-9999px,0)"
        for name, total, ticks, sides in self.rules:
            at = 0
            for i, (n, (a, b)) in enumerate(zip(ticks, sides)):
                (xa, ya), (xb, yb) = P(*a), P(*b)
                f0, f1 = 100 * at / total, 100 * (at + n) / total
                rule = f"{f0:.5f}%{{transform:translate({xa:.1f}px,{ya:.1f}px);animation-timing-function:steps({n})}}{f1 - 0.0004:.5f}%{{transform:translate({xb:.1f}px,{yb:.1f}px);animation-timing-function:step-end}}"
                before = f"0%{{{hide};animation-timing-function:step-end}}" if at else ""
                after = f"{f1:.5f}%{{{hide};animation-timing-function:step-end}}100%{{{hide}}}" if at + n < total else ""
                out.append(f"@keyframes {name}{i}{{{before}{rule}{after}}}.{name}{i}{{animation:{name}{i} {total * TICK:.1f}s infinite}}")
                at += n
        return "".join(out)

    def draw(self, P):
        """The vehicles, as (where they go in the drawing, svg): each one is there four times, once for each side of its circuit."""
        out = []
        for name, total, ticks, sides, headings, kind, phase in self.cars:
            laps = max(1, round(RUN / (total * TICK))) + phase / total          # so it stops where it stood
            at = 0
            for i, (n, (a, b, layer)) in enumerate(zip(ticks, sides)):
                if at <= phase < at + n:
                    f = (phase - at) / n
                    x, y = P(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
                    here = f'transform="translate({x:.1f} {y:.1f})"'
                    depth = a[0] + (b[0] - a[0]) * f + a[1] + (b[1] - a[1]) * f
                else:
                    here, depth = 'transform="translate(-9999 0)"', 0
                at += n
                out.append((layer + (depth,), f'<use href="#cc-v{kind}{headings[i]}" class="cc-go {name}{i}" {here} style="animation-delay:-{phase * TICK + EARLY:.3f}s;animation-iteration-count:{laps:.6f}"/>'))
        return out


def stroll(X, Y, dx, dy, who, ticks, start, flip=False):
    """Somebody who goes from one place to another and back, again and again. `flip` for a ball or a boat: any symbol."""
    name = who if flip else f"cc-p{who}"
    return (f'<g transform="translate({X:.1f} {Y:.1f})"><use href="#{name}" class="cc-go cc-w" style="--x:{dx:.1f}px;--y:{dy:.1f}px;animation-duration:{ticks * TICK:.1f}s;'
            f'animation-timing-function:steps({ticks});animation-delay:-{start * TICK + EARLY:.3f}s;animation-iteration-count:{2 * max(1, round(RUN / 2 / (ticks * TICK)))}"/></g>')


WALK_CSS = "@keyframes cc-w{to{transform:translate(var(--x),var(--y))}}.cc-w{animation:cc-w 10s infinite alternate}"


def centrepiece(kind, P, x, y, w, t):
    """What stands in the middle of a month's square: a fountain, a bandstand, a carousel, a statue, or a Christmas tree."""
    night = bool(t["window_off"])
    dim = lambda c, k=0.42: C.mix(c, "#0d1117", k) if night else c      # noqa: E731
    p = landmarks.Pen(P, x - 0.5, y - 0.5, 20, t["greens"][2], dict(t, mono=False))
    stone, white, water = dim("#d5dbe1"), dim("#ffffff", 0.3), dim("#6fb9ef")
    H = 20.0
    z = lambda px: px / H      # noqa: E731
    if kind == "fountain":
        p.turn([(0.36, 0), (0.36, z(1.6))], stone)
        p.shape(p.ring(0.32, z(1.6)), water)
        p.turn([(0.06, z(1.6)), (0.05, z(5))], stone, roof=False)
        p.turn([(0.08, z(4.6)), (0.19, z(5.8)), (0.19, z(6.4))], stone)
        p.shape(p.ring(0.165, z(6.4)), water)
        p.turn([(0.03, z(6.4)), (0.03, z(9))], stone, roof=False)
        X, Y = p.at(0, 0, z(9))
        p.s.append("".join(f'<path d="M{X:.1f} {Y:.1f}q{q:.1f} -5 {2 * q:.1f} {f:.1f}" fill="none" stroke="{dim("#dff1ff", 0.15)}" stroke-width=".8" stroke-linecap="round"/>' for q, f in ((-2.6, 5.6), (2.6, 5.6), (-1.2, 6.6), (1.2, 6.6), (-3.9, 9), (3.9, 9))))
    elif kind == "bandstand":
        eight = lambda r: [(r * math.cos(math.radians(22.5 + 45 * i)), r * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]      # noqa: E731
        p.prism(eight(0.36), 0, z(2.2), stone)
        posts = eight(0.31)
        p.lines([[(*q, z(2.2)), (*q, z(10))] for q in posts if q[0] + q[1] < 0], white, 0.8)
        p.lines([[(*q, z(4.4)) for q in posts[-3:] + posts[:3]]], white, 0.5)
        p.lines([[(*q, z(2.2)), (*q, z(10))] for q in posts if q[0] + q[1] >= 0], white, 0.9)
        p.prism(eight(0.4), z(10), z(10.9), white, roof=False)
        p.prism(eight(0.4), z(10.9), z(15), dim("#3fae5a"), top=eight(0.07), roof=False)
        p.prism(eight(0.07), z(15), z(16.4), white)
        p.prism(eight(0.08), z(16.4), z(19), dim("#2c8a46"), top=eight(0.005), roof=False)
    elif kind == "carousel":
        p.turn([(0.37, 0), (0.37, z(1.6))], dim("#f0d9b5"))
        for i in range(8):                                                     # the horses, on their poles
            a = 2 * math.pi * i / 8 + 0.2
            hx, hy = 0.27 * math.cos(a), 0.27 * math.sin(a)
            X, Y = p.at(hx, hy, z(4.2 + (i % 2) * 1.2))
            p.lines([[(hx, hy, z(1.6)), (hx, hy, z(9.6))]], dim("#e8b93a"), 0.5)
            p.s.append(f'<path d="M{X - 1.6:.1f} {Y:.1f}h2.6l1 -1.6" fill="none" stroke="{dim(("#ffffff", "#e5654f", "#8193a5")[i % 3])}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>')
        p.turn([(0.07, z(1.6)), (0.07, z(9.8))], dim("#f6e3b8"), roof=False)
        rim, tip = [p.at(0.42 * math.cos(2 * math.pi * i / 16), 0.42 * math.sin(2 * math.pi * i / 16), z(9.8)) for i in range(16)], p.at(0, 0, z(16.5))
        order = sorted(range(16), key=lambda i: rim[i][1] + rim[(i + 1) % 16][1])
        for i in order:
            p.s.append(C.polygon([rim[i], rim[(i + 1) % 16], tip], dim("#e5654f" if i % 2 else "#fff6e6", 0.25)))
        low = [i for i in order if rim[i][1] + rim[(i + 1) % 16][1] > 2 * p.at(0, 0, z(9.8))[1]]
        for i in low:
            (ax, ay), (bx, by) = rim[i], rim[(i + 1) % 16]
            p.s.append(C.polygon([(ax, ay), (bx, by), (bx, by + 1.6), (ax, ay + 1.6)], dim("#f2c230", 0.1)))
        p.lines([[(0, 0, z(16)), (0, 0, z(19))]], dim("#e8b93a"), 0.8)
    elif kind == "tree":
        p.box(0.16, 0, z(2), dim("#a9784a"), sheen=False, edge=False)
        green = dim("#2c8a46", 0.25)
        for r0, r1, a, b in ((0.36, 0.13, 2, 11), (0.29, 0.1, 8, 17), (0.21, 0.07, 14, 23), (0.13, 0.005, 20, 29)):
            p.turn([(r0, z(a)), (r0 * 0.96, z(a + 0.8)), (r1, z(b))], green, roof=False)
        for i in range(26):                                                    # lights and baubles, winding up
            f = i / 25
            r = 0.34 * (1 - f) + 0.02
            X, Y = p.round_at(r, (i * 1.13) % math.pi, z(4 + 23 * f))
            p.s.append(f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{1.0 if night else 0.9}" fill="{("#ffd45e", "#e5654f", "#ffffff")[i % 3]}"/>')
        X, Y = p.at(0, 0, z(30.4))
        star = [(X + (2.9 if q % 2 == 0 else 1.2) * math.sin(q * math.pi / 5), Y - (2.9 if q % 2 == 0 else 1.2) * math.cos(q * math.pi / 5)) for q in range(10)]
        p.s.append(C.polygon(star, "#ffd45e"))
    else:                                                                       # a statue: somebody on a horse
        p.box(0.27, 0, z(1.4), stone, b=0.2, sheen=False, edge=False)
        p.box(0.19, z(1.4), z(7), white, b=0.12, sheen=False)
        X, Y = p.at(0, 0, z(7))
        bronze, light = dim("#4f7a69", 0.2), dim("#7fae9b", 0.2)
        p.s.append(f'<path d="M{X - 3:.1f} {Y - 0.8:.1f}v-3.4M{X - 1.8:.1f} {Y - 0.2:.1f}v-3.6M{X + 2.4:.1f} {Y + 1.4:.1f}v-4M{X + 3.6:.1f} {Y - 1.6:.1f}l1.4 -1.8l-1.2 -1.6" fill="none" stroke="{bronze}" stroke-width="1.1" stroke-linecap="round" stroke-linejoin="round"/>'
                   f'<path d="M{X - 2.6:.1f} {Y - 4.6:.1f}L{X + 2.8:.1f} {Y - 3.4:.1f}L{X + 4.8:.1f} {Y - 7.6:.1f}L{X + 6.6:.1f} {Y - 6.8:.1f}" fill="none" stroke="{bronze}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
                   f'<path d="M{X:.1f} {Y - 5:.1f}v-4M{X + 0.2:.1f} {Y - 8.4:.1f}l3.4 -2.6" fill="none" stroke="{light}" stroke-width="1.8" stroke-linecap="round"/><circle cx="{X:.1f}" cy="{Y - 10.8:.1f}" r="1.3" fill="{light}"/>')
    return p.s


CENTRES = {1: "fountain", 2: "carousel", 3: "bandstand", 4: "fountain", 5: "statue", 6: "bandstand", 7: "fountain", 8: "statue",
           9: "bandstand", 10: "carousel", 11: "fountain", 12: "tree"}
