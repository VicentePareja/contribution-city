"""Run with: python -m unittest discover tests"""
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import city  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
