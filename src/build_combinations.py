#!/usr/bin/env python3
"""Build combinations.json (IDs 1..348) from colors.json via ColorEmotionAnalyzer.

Zero external dependencies (Python stdlib only). Leaves upstream colors.json
and src/augment_sanzo.py untouched.

Usage:
    python3 src/build_combinations.py
"""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SRC_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from color_emotion import ColorEmotionAnalyzer  # noqa: E402


def build() -> list[dict]:
    colors_path = os.path.join(ROOT_DIR, "colors.json")
    with open(colors_path, encoding="utf-8") as f:
        colors = json.load(f)

    # Invert color-indexed dataset into palette IDs 1..348.
    grouped: dict[int, list[dict]] = defaultdict(list)
    for color in colors:
        for combo_id in color["combinations"]:
            grouped[combo_id].append(
                {
                    "name": color["name"],
                    "hex": color["hex"],
                    "rgb": color["rgb"],
                    "lab": color["lab"],
                    "cmyk": color["cmyk"],
                    "swatch": color["swatch"],
                }
            )

    sorted_ids = sorted(grouped)
    palettes = [grouped[cid] for cid in sorted_ids]

    # Fit standardized HSV (B_z, S_z) and quartile thresholds across the corpus.
    analyzer = ColorEmotionAnalyzer(colors)
    thresholds = analyzer.compute_thresholds(palettes)

    output = []
    for cid, palette_colors in zip(sorted_ids, palettes):
        analysis = analyzer.analyze_palette(palette_colors, thresholds=thresholds)
        output.append(
            {
                "id": cid,
                "count": len(palette_colors),
                "colors": palette_colors,
                **analysis,
            }
        )

    out_path = os.path.join(ROOT_DIR, "combinations.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"Wrote {len(output)} combinations -> {out_path}")
    return output


if __name__ == "__main__":
    build()
