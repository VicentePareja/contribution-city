"""Run with: python -m unittest discover tests"""
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import city  # noqa: E402
import landmarks  # noqa: E402
import life  # noqa: E402
import months as town_of_months  # noqa: E402


def sample():
    with open(os.path.join(HERE, "sample.json"), encoding="utf-8") as f:
        return [(dt.date.fromisoformat(d), c) for d, c in json.load(f)]


class SummaryTest(unittest.TestCase):
    def test_figures(self):
        e = city.summary(sample())
        self.assertEqual(e["best"], 120)
        self.assertEqual(e["best_date"], dt.date(2026, 4, 1))
        self.assertEqual(e["best_streak"], 59)  # from the last empty day (day 40) to the end

    def test_variant_is_stable(self):
        self.assertEqual(city.variant(dt.date(2026, 12, 3)), city.variant(dt.date(2026, 12, 3)))


class DrawingTest(unittest.TestCase):
    def render(self):
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "city.py"),
                            "--data", os.path.join(HERE, "sample.json"), "--out", out], check=True, capture_output=True)
            files = {}
            for name in ("city-light.svg", "city-dark.svg"):
                with open(os.path.join(out, name), encoding="utf-8") as f:
                    files[name] = f.read()
            return files

    def test_both_themes_render(self):
        files = self.render()
        for svg in files.values():
            self.assertTrue(svg.startswith("<svg"))
            self.assertIn("120 in a day · Apr 1", svg)
            self.assertIn("best streak", svg)
            self.assertIn("font/woff2", svg)
        self.assertIn('fill="#0d1117"', files["city-dark.svg"])
        self.assertIn('fill="#ffffff"', files["city-light.svg"])

    def test_same_data_same_picture(self):
        self.assertEqual(self.render(), self.render())

    def test_windows_only_at_night(self):
        files = self.render()
        self.assertIn("#e6ffd9", files["city-dark.svg"])
        self.assertNotIn("#e6ffd9", files["city-light.svg"])


class LandmarksTest(unittest.TestCase):
    def test_a_day_is_as_tall_as_its_landmark(self):
        for count, name in ((300, "the Gran Torre Costanera"), (828, "the Burj Khalifa"), (5000, "the Burj Khalifa"), (1, "a house"), (10, "a moai")):
            self.assertIn(name, {landmarks.nearest(count, seed)[1] for seed in range(6)})
        for count in range(5, 900):
            for seed in range(4):
                self.assertLess(abs(landmarks.nearest(count, seed)[0] / count - 1), 0.45, count)

    def test_the_same_day_keeps_its_landmark(self):
        self.assertEqual(landmarks.nearest(95, 7), landmarks.nearest(95, 7))

    def test_every_one_draws_and_stays_near_its_cell(self):
        iso = city.Iso(46)
        for theme in city.THEMES.values():
            for m in landmarks.LANDMARKS:
                if not m[2]:
                    continue
                parts, tip = landmarks.draw(m, iso.p, 0, 0, 120, theme["greens"][2], theme)
                points = []
                for s in parts:                                                      # polygons, paths and ellipses alike
                    if "points=" in s:
                        points += [tuple(map(float, q.split(","))) for q in s.split('points="')[1].split('"')[0].split()]
                    elif " d=" in s:
                        points += [(float(x), float(y)) for x, y in re.findall(r"[ML](-?[\d.]+) (-?[\d.]+)", s)]
                    elif "cx=" in s:
                        points.append(tuple(float(re.search(k + r'="(-?[\d.]+)"', s).group(1)) for k in ("cx", "cy")))
                self.assertTrue(points, m[1])
                self.assertLess(max(abs(x) for x, _ in points), 46 * 0.62, m[1])      # half a cell, and a bit
                self.assertLess(abs(min(y for _, y in points) - (23 / 2 - 120)), 30, m[1])   # it reaches its height

    def test_in_meters(self):
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "city.py"), "--meters", "--data", os.path.join(HERE, "sample.json"), "--out", out], check=True, capture_output=True)
            with open(os.path.join(out, "city-dark.svg"), encoding="utf-8") as f:
                svg = f.read()
        self.assertIn("1 contribution = 1 meter", svg)
        self.assertRegex(svg, r">(Hyperion, the tallest tree|Torre Entel|a Saturn V|the London Eye), \d+ m<")


class SkylineTest(unittest.TestCase):
    def test_every_day_once_tallest_at_the_back(self):
        days = sample()
        cells, side, _ = city.skyline_cells(days)
        self.assertEqual(sorted(d for _, _, d, _ in cells), sorted(d for d, _ in days))
        self.assertEqual(len({(x, y) for x, y, _, _ in cells}), len(days))
        self.assertTrue(all(0 <= x < side and 0 <= y < side for x, y, _, _ in cells))
        x, y, _, c = cells[0]
        self.assertEqual((x, y, c), (0, 0, max(c for _, c in days)))
        back = [c for x, y, _, c in cells if x + y < side // 2]
        front = [c for x, y, _, c in cells if x + y > 3 * side // 2]
        self.assertGreater(sum(back) / len(back), sum(front) / len(front))

    def test_renders_inside_the_card(self):
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "city.py"), "--meters", "--layout", "skyline",
                            "--data", os.path.join(HERE, "sample.json"), "--out", out], check=True, capture_output=True)
            with open(os.path.join(out, "city-light.svg"), encoding="utf-8") as f:
                svg = f.read()
        self.assertIn("120 in a day · Apr 1", svg)


class FoldedTest(unittest.TestCase):
    def test_a_calendar_in_bands(self):
        days = sample()
        cells, width, depth = city.folded_cells(days)
        self.assertEqual(len({(x, y) for x, y, _, _ in cells}), len(days))
        self.assertLess(max(width, depth) / min(width, depth), 2)      # square-ish, unlike the 7-row strip
        by_day = {d: (x, y) for x, y, d, _ in cells}
        for (d0, _), (d1, _) in zip(days, days[1:]):
            (x0, y0), (x1, y1) = by_day[d0], by_day[d1]
            if d1.weekday() != 6:                                      # inside a week: same column, next row
                self.assertEqual((x1, y1), (x0, y0 + 1))

    def test_renders_with_months(self):
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "city.py"), "--meters", "--layout", "folded",
                            "--data", os.path.join(HERE, "sample.json"), "--out", out], check=True, capture_output=True)
            with open(os.path.join(out, "city-dark.svg"), encoding="utf-8") as f:
                svg = f.read()
        self.assertIn("120 in a day · Apr 1", svg)
        self.assertRegex(svg, r">(Jan|Feb|Mar|Apr)</text>")


class MonoTest(unittest.TestCase):
    def test_only_greens(self):
        theme = dict(city.THEMES["light"], mono=True)
        pen = landmarks.Pen(city.Iso(46).p, 0, 0, 100, theme["greens"][2], theme)
        light = lambda c: sum(int(c[i:i + 2], 16) for i in (1, 3, 5))      # noqa: E731
        for color in ("#d1492e", "#bf8700", "#ffffff", "#24292f", "#f6f8fa", 0, 0.3, 0.7, 1):
            r, g, b = (int(pen.ink(color)[i:i + 2], 16) for i in (1, 3, 5))
            self.assertGreater(g, max(r, b), color)
        self.assertGreater(light(pen.ink("#ffffff")), light(pen.ink("#24292f")))               # light stays light
        tones = [light(pen.ink(v / 10)) for v in range(11)]
        self.assertEqual(tones, sorted(tones))                                                 # and the scale goes from dark to light

    def test_real_colours_without_it(self):
        pen = landmarks.Pen(city.Iso(46).p, 0, 0, 100, city.THEMES["light"]["greens"][2], city.THEMES["light"])
        self.assertEqual(pen.ink("#d1492e"), "#d1492e")


class LandmarkTest(unittest.TestCase):
    def test_every_landmark_draws(self):
        """Each landmark, the Gran Torre Costanera included, has its own drawing that ends at its tip; only a house is the city's."""
        self.assertEqual([m[1] for m in landmarks.LANDMARKS if not m[2]], ["a house"])
        for name in ("light", "dark"):
            t = city.THEMES[name]
            for m in landmarks.LANDMARKS:
                if m[2]:
                    parts, tip = landmarks.draw(m, city.Iso(46).p, 3, 3, 150, t["greens"][2], t)
                    self.assertTrue(parts, m[1])
                    self.assertLess(tip[1], city.Iso(46).p(3.5, 3.5)[1], m[1])

    def test_sheen_only_in_meters(self):
        days = sample()
        e = city.summary(days)
        self.assertIn("cc-sheen", city.city(days, e, days[-1][0], city.THEMES["light"], "", meters=True))
        self.assertNotIn("cc-sheen", city.city(days, e, days[-1][0], city.THEMES["light"], ""))


class LifeTest(unittest.TestCase):
    """The traffic and the people of the town of months."""

    def svg(self, months=6):
        days = sample()
        return city.city(days, city.summary(days), days[-1][0], city.THEMES["dark"], "", meters=True, layout="months", months=months)

    def test_everything_used_is_drawn(self):
        for months in (1, 3, 5, 6):
            svg = self.svg(months)
            ids = set(re.findall(r' id="([^"]+)"', svg))
            self.assertLessEqual(set(re.findall(r'href="#([^"]+)"', svg)) | set(re.findall(r"url\(#([^)]+)\)", svg)), ids)
            for name in re.findall(r'class="cc-go (cc-r\d+)"', svg):
                self.assertIn(f"@keyframes {name}{{", svg)

    def test_each_vehicle_is_in_one_place(self):
        """It is drawn once for each side of its circuit, and only one of the four is in sight before anything moves."""
        cars = re.findall(r'<use href="#cc-v\d+" class="cc-go cc-r\d+" transform="translate\((\S+) ', self.svg())
        self.assertGreater(len(cars), 40)
        self.assertEqual(len(cars) % 4, 0)
        self.assertEqual(sum(x != "-9999" for x in cars), len(cars) // 4)

    def test_the_traffic_keeps_to_the_streets(self):
        for months in (1, 4, 6, 12):
            town = town_of_months.Town(dt.date(2026, 4, 1), months)
            traffic = life.Traffic(town, town_of_months.EDGE, town_of_months.RING, town_of_months.AVENUE, 7)
            for _, _, _, sides in traffic.rules:
                for (xa, ya), (xb, yb) in sides:
                    for k in range(21):
                        x, y = xa + (xb - xa) * k / 20, ya + (yb - ya) * k / 20
                        for i in range(months):
                            ox, oy = town.origin(i)
                            block = (ox - 0.1 < x < ox + 7.1) and (oy - 0.1 < y < oy + town.block_depth(i // town.cols) + 0.1)
                            self.assertFalse(block, (months, x, y))

    def test_one_clock_and_it_can_be_still(self):
        """Every change falls on the same frame: that is what keeps it light for whoever looks at it."""
        svg = self.svg()
        self.assertIn("prefers-reduced-motion:reduce", svg)
        for seconds in re.findall(r"animation-duration:([\d.]+)s", svg) + re.findall(r"animation:cc-r\d+ ([\d.]+)s", svg):
            self.assertAlmostEqual(float(seconds) / life.TICK, round(float(seconds) / life.TICK), 6)
        for seconds in re.findall(r"animation-delay:-([\d.]+)s", svg):
            ticks = (float(seconds) - life.EARLY) / life.TICK
            self.assertAlmostEqual(ticks, round(ticks), 6)

    def test_the_other_layouts_do_not_move(self):
        days = sample()
        for layout in ("calendar", "folded", "skyline"):
            self.assertNotIn("animation", city.city(days, city.summary(days), days[-1][0], city.THEMES["light"], "", meters=True, layout=layout))


class MonthsTest(unittest.TestCase):
    def test_a_wall_calendar_for_each_month(self):
        import months
        town = months.Town(dt.date(2026, 4, 10), 6)
        self.assertEqual(town.firsts[0], dt.date(2025, 11, 1))
        day, lots = town.firsts[0], {}
        while day <= dt.date(2026, 4, 30):
            lots[day] = town.lot(day)
            day += dt.timedelta(days=1)
        self.assertEqual(len(set(lots.values())), len(lots))                 # one lot per day
        for d, (x, y) in lots.items():
            nxt = d + dt.timedelta(days=1)
            if nxt in lots and nxt.month == d.month:
                if d.weekday() != 5:                                          # Sunday to Saturday along the street
                    self.assertEqual(lots[nxt], (x + 1, y))
                else:                                                         # the next week is the next street, in front
                    self.assertGreater(lots[nxt][1], y)
        # Time goes left to right and away from you: November is in front on the left, April at the back on the right.
        nov, apr = lots[dt.date(2025, 11, 15)], lots[dt.date(2026, 4, 15)]
        self.assertGreater(nov[1], apr[1])
        self.assertLess(nov[0], apr[0])
        for i in range(6):                                                    # each square is in front of its month
            x0, y0, x1, _ = town.square(i)
            ys = [y for d, (x, y) in lots.items() if (d.year, d.month) == (town.firsts[i].year, town.firsts[i].month)]
            self.assertGreater(y0, max(ys) + 1)

    def test_renders_months_today_and_what_is_to_come(self):
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, os.path.join(os.path.dirname(HERE), "city.py"), "--meters", "--layout", "months",
                            "--months", "4", "--data", os.path.join(HERE, "sample.json"), "--out", out], check=True, capture_output=True)
            files = {}
            for name in ("city-light.svg", "city-dark.svg"):
                with open(os.path.join(out, name), encoding="utf-8") as f:
                    files[name] = f.read()
        totals = {}
        for d, c in sample():
            totals[d.month] = totals.get(d.month, 0) + c
        for svg in files.values():
            self.assertIn("My last 4 months on GitHub", svg)
            self.assertIn("120 in a day · Apr 1", svg)
            for month, name in ((1, "January 2026"), (2, "February"), (3, "March"), (4, "April")):
                self.assertIn(f">{name}</text>", svg)
                self.assertIn(f">{city.thousands(totals[month])}</text>", svg)
            self.assertIn(">today</text>", svg)
            self.assertEqual(svg.count("stroke-dasharray"), 20)               # April 11 to 30, waiting
        self.assertNotEqual(files["city-light.svg"], files["city-dark.svg"])

    def test_without_meters(self):
        days = sample()
        e = city.summary(days)
        svg = city.city(days, e, days[-1][0], city.THEMES["dark"], "", layout="months", months=4)
        self.assertIn("120 in a day · Apr 1", svg)
        self.assertNotIn("cc-sheen", svg)


class UnchangedTest(unittest.TestCase):
    """People use this action with @v1: without a new option, their city must not change by one byte. These are the
    fingerprints of each layout as it was released (calendar in v1.0, folded and skyline in v1.3), without meters."""
    RELEASED = {("calendar", "light"): "f928335416d45fee", ("calendar", "dark"): "4bd431b9815c6222",
                ("folded", "light"): "85cb2b6d664d49e7", ("folded", "dark"): "abc49ecd102c7b89",
                ("skyline", "light"): "84f88c04bfa4b1c0", ("skyline", "dark"): "598e7464fe81ab9a"}

    def test_default_output_is_byte_identical(self):
        days = sample()
        e = city.summary(days)
        for (layout, name), fingerprint in self.RELEASED.items():
            svg = city.city(days, e, days[-1][0], city.THEMES[name], "", layout=layout)
            self.assertEqual(hashlib.sha256(svg.encode()).hexdigest()[:16], fingerprint, f"{layout}, {name}")


if __name__ == "__main__":
    unittest.main()
