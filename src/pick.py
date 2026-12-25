#!/usr/bin/env python3
"""Zero-dep CLI to query Sanzo Wada combinations.json by mood, emotion, or color.

Usage:
    python3 src/pick.py --id 176
    python3 src/pick.py --mood warm --emotion calm --count 3 --limit 5
    python3 src/pick.py --min-contrast 4.5 --harmony complementary --limit 5
    python3 src/pick.py --match "#ae5224" --limit 3 --json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SRC_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from color_emotion import hex_to_rgb  # noqa: E402


def _rgb_dist(a: tuple[int, int, int], b: list[int] | tuple[int, int, int]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def _format_card(combo: dict) -> str:
    swatches = "  ".join(f"{c['name']} ({c['hex']})" for c in combo["colors"])
    m = combo["metrics"]
    return (
        f"#{combo['id']:>3} [{combo['count']}c | {m['harmony']} | "
        f"max WCAG {m['max_contrast']:.2f}:1]\n"
        f"     {swatches}\n"
        f"     moods: {', '.join(combo['moods'])} | emotions: {', '.join(combo['emotions'])}"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Query Sanzo Wada color combinations.")
    ap.add_argument("--id", type=int, help="Fetch a single palette ID (1..348).")
    ap.add_argument("--count", type=int, choices=[2, 3, 4], help="Filter by number of colors.")
    ap.add_argument("--mood", action="append", default=[], help="Require mood tag (repeatable).")
    ap.add_argument("--emotion", action="append", default=[], help="Require emotion tag (repeatable).")
    ap.add_argument("--harmony", choices=["monochrome", "analogous", "split", "complementary"])
    ap.add_argument("--min-contrast", type=float, default=0.0, help="Minimum max_contrast WCAG ratio.")
    ap.add_argument("--match", type=str, help="Rank palettes nearest to '#rrggbb'.")
    ap.add_argument("--limit", type=int, default=10, help="Max results to display.")
    ap.add_argument("--json", action="store_true", help="Emit JSON for piping.")
    args = ap.parse_args()

    data_path = os.path.join(ROOT_DIR, "combinations.json")
    with open(data_path, encoding="utf-8") as f:
        combos = json.load(f)

    if args.id is not None:
        results = [c for c in combos if c["id"] == args.id]
    else:
        results = []
        for c in combos:
            if args.count and c["count"] != args.count:
                continue
            if args.harmony and c["metrics"]["harmony"] != args.harmony:
                continue
            if c["metrics"]["max_contrast"] < args.min_contrast:
                continue
            if any(m not in c["moods"] for m in args.mood):
                continue
            if any(e not in c["emotions"] for e in args.emotion):
                continue
            results.append(c)

        if args.match:
            target = hex_to_rgb(args.match)
            results.sort(key=lambda c: min(_rgb_dist(target, col["rgb"]) for col in c["colors"]))
        else:
            results.sort(key=lambda c: c["metrics"]["max_contrast"], reverse=True)

        results = results[: args.limit]

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        if not results:
            print("No matching palettes.")
            return 1
        for combo in results:
            print(_format_card(combo))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
