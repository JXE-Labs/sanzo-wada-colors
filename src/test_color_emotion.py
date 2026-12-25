"""Unit tests for ColorEmotionAnalyzer and generated combinations.json."""

import json
import math
import os
import sys
import unittest

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SRC_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from color_emotion import ColorEmotionAnalyzer, delta_e76, lab_to_lch, wcag_contrast  # noqa: E402


class TestColorEmotion(unittest.TestCase):
    def setUp(self) -> None:
        with open(os.path.join(ROOT_DIR, "colors.json"), encoding="utf-8") as f:
            self.colors = json.load(f)
        self.analyzer = ColorEmotionAnalyzer(self.colors)

    def test_wcag_extremes(self) -> None:
        self.assertAlmostEqual(wcag_contrast("#000000", "#ffffff"), 21.0, places=2)
        self.assertAlmostEqual(wcag_contrast("#123456", "#123456"), 1.0, places=2)

    def test_warm_vs_cool(self) -> None:
        warm = self.analyzer.ou_emotions([60.0, 35.0, 40.0])   # orange-red, h ~ 49°
        cool = self.analyzer.ou_emotions([60.0, -10.0, -40.0]) # blue, h ~ 256°
        self.assertGreater(warm["wc"], cool["wc"])

    def test_dark_vs_light(self) -> None:
        light = self.analyzer.ou_emotions([90.0, 0.0, 0.0])
        dark = self.analyzer.ou_emotions([20.0, 0.0, 0.0])
        self.assertGreater(dark["hl"], light["hl"])
        p_light = self.analyzer.pad_scores("#f5f5f5")
        p_dark = self.analyzer.pad_scores("#1a1a1a")
        self.assertGreater(p_light["pleasure"], p_dark["pleasure"])
        self.assertGreater(p_dark["dominance"], p_light["dominance"])

    def test_vivid_vs_muted_activity(self) -> None:
        vivid = self.analyzer.ou_emotions([55.0, 60.0, 40.0])
        muted = self.analyzer.ou_emotions([55.0, 5.0, 3.0])
        self.assertGreater(vivid["ap"], muted["ap"])

    def test_achromatic_hs_smooth(self) -> None:
        white_hs = self.analyzer.ou_emotions([100.0, 0.0, 0.0])["hs"]
        near_white_hs = self.analyzer.ou_emotions([100.0, 0.5, 0.0])["hs"]
        self.assertLess(abs(white_hs - near_white_hs), 0.5)

    def test_delta_e_and_lch(self) -> None:
        self.assertEqual(delta_e76([50, 0, 0], [50, 0, 0]), 0.0)
        l_star, c_star, hue = lab_to_lch([50.0, 3.0, 4.0])
        self.assertEqual(l_star, 50.0)
        self.assertAlmostEqual(c_star, 5.0, places=4)
        self.assertTrue(0.0 <= hue < 360.0)

    def test_combinations_json_integrity(self) -> None:
        path = os.path.join(ROOT_DIR, "combinations.json")
        with open(path, encoding="utf-8") as f:
            combos = json.load(f)
        self.assertEqual(len(combos), 348)
        self.assertEqual([c["id"] for c in combos], list(range(1, 349)))
        for c in combos:
            self.assertIn(c["count"], (2, 3, 4))
            self.assertEqual(len(c["colors"]), c["count"])
            for section in (c["ou"]["mean"], c["pad"]["mean"]):
                for v in section.values():
                    self.assertTrue(math.isfinite(v))
            self.assertGreaterEqual(c["metrics"]["max_contrast"], 1.0)


if __name__ == "__main__":
    unittest.main()
