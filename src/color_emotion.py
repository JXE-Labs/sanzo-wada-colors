"""Psychophysical color-to-emotion analysis (zero external dependencies).

Implements two peer-reviewed quantitative models directly on standard color
spaces so palette moods and emotions come from reproducible math rather than
ad-hoc word guessing:

1. **Ou, Luo, Woodcock & Wright (2004)** — *Color Emotion Equations*
   (Color Research & Application, Part I: single colors).
   Operates directly in CIELAB cylindrical coordinates (L*, C*, h°), which
   are approximately perceptually uniform and already stored in colors.json:
     - Warm–Cool (WC):     colour heat; hue 50° (orange-red) peaks warm.
     - Heavy–Light (HL):   colour weight; driven inversely by lightness L*.
     - Active–Passive (AP):colour activity; distance from mid-gray (L*=50, C*=0).
     - Hard–Soft (HS):     tactile edge; lightness + compressed chroma term.

   Edge case: at exact C* = 0 (pure white/gray), 0**0.02 = 0 causes HS to jump
   discontinuously to +11.1. We clamp C* >= 0.1 inside HS only so achromatic
   neutrals remain smooth and comparable to low-chroma pastels.

2. **Valdez & Mehrabian (1994)** — *PAD Emotion Model*
   (Journal of Experimental Psychology: General).
   Linear regressions on standardized Brightness (B_z) and Saturation (S_z)
   from HSV space:
     - Pleasure  =  0.69 * B_z + 0.22 * S_z  (valence / comfort)
     - Arousal   = -0.31 * B_z + 0.60 * S_z  (activation / energy)
     - Dominance = -0.76 * B_z + 0.32 * S_z  (authority / control)

   Standardization (z-score) matters: raw HSV B and S are bounded [0, 1],
   whereas Valdez & Mehrabian report standardized regression coefficients.
   Pass the full dataset to ColorEmotionAnalyzer(dataset) so B_z and S_z are
   computed against the real distribution of the palette collection.

Known limit: these models capture universal perceptual dimensions (heat,
weight, activity, valence, arousal, dominance). Cultural associations
(e.g., wedding red, botanical green) are NOT physics and intentionally live
outside this module (Unix philosophy: do one thing well).
"""

from __future__ import annotations

import colorsys
import math
from typing import Any


def hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    """Parse '#rrggbb' into integer (r, g, b) in 0..255."""
    h = hex_str.strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {hex_str!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def hex_to_hsv(hex_str: str) -> tuple[float, float, float]:
    """Return (H in 0..1, S in 0..1, V/Brightness in 0..1) from hex."""
    r, g, b = hex_to_rgb(hex_str)
    return colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)


def lab_to_lch(lab: list[float] | tuple[float, float, float]) -> tuple[float, float, float]:
    """Convert CIELAB (L*, a*, b*) to cylindrical (L*, C*, h_deg in [0, 360))."""
    l_star, a_star, b_star = lab[0], lab[1], lab[2]
    chroma = math.hypot(a_star, b_star)
    hue = math.degrees(math.atan2(b_star, a_star)) % 360.0
    return l_star, chroma, hue


def delta_e76(
    lab1: list[float] | tuple[float, float, float],
    lab2: list[float] | tuple[float, float, float],
) -> float:
    """CIE76 Euclidean perceptual distance between two CIELAB colors."""
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(lab1, lab2)))


def relative_luminance(hex_str: str) -> float:
    """WCAG 2.2 sRGB relative luminance in [0, 1]."""
    rgb = hex_to_rgb(hex_str)
    lin = [
        (c / 255.0) / 12.92
        if (c / 255.0) <= 0.03928
        else (((c / 255.0) + 0.055) / 1.055) ** 2.4
        for c in rgb
    ]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def wcag_contrast(hex1: str, hex2: str) -> float:
    """WCAG 2.2 contrast ratio in [1.0, 21.0]."""
    l1, l2 = sorted((relative_luminance(hex1), relative_luminance(hex2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _std(values: list[float], mean: float) -> float:
    if len(values) < 2:
        return 1.0
    var = sum((v - mean) ** 2 for v in values) / len(values)
    return math.sqrt(var) or 1.0


def _circular_hue_spread(hues_deg: list[float]) -> float:
    """Smallest angular span covering all hue angles (degrees, 0..180+)."""
    if len(hues_deg) < 2:
        return 0.0
    diffs = []
    for i in range(len(hues_deg)):
        for j in range(i + 1, len(hues_deg)):
            d = abs(hues_deg[i] - hues_deg[j]) % 360.0
            diffs.append(min(d, 360.0 - d))
    return max(diffs)


def _classify_harmony(hue_spread: float, chroma_mean: float) -> str:
    """Classify palette hue relationship geometrically."""
    if chroma_mean < 12.0 or hue_spread < 15.0:
        return "monochrome"
    if hue_spread < 60.0:
        return "analogous"
    if hue_spread < 140.0:
        return "split"
    return "complementary"


def _percentile(sorted_vals: list[float], q: float) -> float:
    """Linear-interpolated percentile q in [0, 1] on a pre-sorted list."""
    if not sorted_vals:
        return 0.0
    idx = q * (len(sorted_vals) - 1)
    lo = int(math.floor(idx))
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = idx - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


class ColorEmotionAnalyzer:
    """Computes Ou (2004), Valdez & Mehrabian (1994), and WCAG metrics."""

    def __init__(self, dataset: list[dict[str, Any]] | None = None) -> None:
        """Optionally fit HSV Brightness/Saturation z-score stats on dataset."""
        if dataset:
            hsvs = [hex_to_hsv(c["hex"]) for c in dataset]
            sats = [h[1] for h in hsvs]
            vals = [h[2] for h in hsvs]
            self.s_mean = _mean(sats)
            self.s_std = _std(sats, self.s_mean)
            self.b_mean = _mean(vals)
            self.b_std = _std(vals, self.b_mean)
        else:
            # Neutral fallback when evaluating a single color without a corpus.
            self.s_mean, self.s_std = 0.5, 0.25
            self.b_mean, self.b_std = 0.5, 0.25

    def ou_emotions(self, lab: list[float] | tuple[float, float, float]) -> dict[str, float]:
        """Ou, Luo, Woodcock & Wright (2004) single-color emotion scores."""
        l_star, chroma, hue = lab_to_lch(lab)
        wc = -0.5 + 0.02 * (chroma ** 1.07) * math.cos(math.radians(hue - 50.0))
        hl = -2.1 + 0.05 * (100.0 - l_star)
        ap = -1.1 + 0.03 * math.hypot(chroma, (l_star - 50.0) / 1.5)
        hs = 11.1 + 0.03 * (100.0 - l_star) - 11.4 * (max(chroma, 0.1) ** 0.02)
        return {
            "wc": round(wc, 4),
            "hl": round(hl, 4),
            "ap": round(ap, 4),
            "hs": round(hs, 4),
        }

    def pad_scores(self, hex_str: str) -> dict[str, float]:
        """Valdez & Mehrabian (1994) standardized PAD emotion scores."""
        _, sat, bri = hex_to_hsv(hex_str)
        s_z = (sat - self.s_mean) / self.s_std
        b_z = (bri - self.b_mean) / self.b_std
        return {
            "pleasure": round(0.69 * b_z + 0.22 * s_z, 4),
            "arousal": round(-0.31 * b_z + 0.60 * s_z, 4),
            "dominance": round(-0.76 * b_z + 0.32 * s_z, 4),
        }

    def analyze_color(self, color: dict[str, Any]) -> dict[str, Any]:
        """Analyze one color entry with 'hex' and 'lab' keys."""
        l_star, chroma, hue = lab_to_lch(color["lab"])
        return {
            "lch": [round(l_star, 2), round(chroma, 2), round(hue, 2)],
            "ou": self.ou_emotions(color["lab"]),
            "pad": self.pad_scores(color["hex"]),
        }

    def derive_tags(
        self,
        ou_mean: dict[str, float],
        pad_mean: dict[str, float],
        max_contrast: float,
        l_spread: float,
        thresholds: dict[str, tuple[float, float]] | None = None,
    ) -> tuple[list[str], list[str]]:
        """Map numeric vectors to discrete mood & emotion tags via quartiles.

        `thresholds` maps each axis name to (q25, q75) computed across the
        full corpus. Without thresholds, symmetric zero-centered bounds are used.
        """
        def band(axis: str, value: float, low_tag: str, high_tag: str, mid_tag: str | None = None) -> str | None:
            lo, hi = thresholds[axis] if thresholds and axis in thresholds else (-0.25, 0.25)
            if value <= lo:
                return low_tag
            if value >= hi:
                return high_tag
            return mid_tag

        moods = [
            band("wc", ou_mean["wc"], "cool", "warm", "neutral"),
            band("hl", ou_mean["hl"], "airy", "heavy", "grounded"),
            band("hs", ou_mean["hs"], "soft", "hard"),
        ]
        if max_contrast >= 4.5 or l_spread >= 45.0:
            moods.append("high-contrast")
        elif l_spread <= 20.0:
            moods.append("tonal")

        emotions = [
            band("ap", ou_mean["ap"], "passive", "active", "balanced"),
            band("arousal", pad_mean["arousal"], "calm", "energetic"),
            band("pleasure", pad_mean["pleasure"], "restrained", "inviting"),
            band("dominance", pad_mean["dominance"], "gentle", "authoritative"),
        ]
        return (
            [m for m in moods if m],
            [e for e in emotions if e],
        )

    def analyze_palette(
        self,
        colors: list[dict[str, Any]],
        thresholds: dict[str, tuple[float, float]] | None = None,
    ) -> dict[str, Any]:
        """Compute full emotion, harmony, WCAG, and tag summary for a palette."""
        per_color = [self.analyze_color(c) for c in colors]
        lchs = [p["lch"] for p in per_color]
        lights = [x[0] for x in lchs]
        chromas = [x[1] for x in lchs]
        hues = [x[2] for x in lchs if x[1] >= 8.0]  # exclude near-achromatic noise

        ou_keys = ("wc", "hl", "ap", "hs")
        pad_keys = ("pleasure", "arousal", "dominance")
        ou_mean = {k: round(_mean([p["ou"][k] for p in per_color]), 4) for k in ou_keys}
        ou_spread = {
            k: round(max(p["ou"][k] for p in per_color) - min(p["ou"][k] for p in per_color), 4)
            for k in ou_keys
        }
        pad_mean = {k: round(_mean([p["pad"][k] for p in per_color]), 4) for k in pad_keys}
        pad_spread = {
            k: round(max(p["pad"][k] for p in per_color) - min(p["pad"][k] for p in per_color), 4)
            for k in pad_keys
        }

        wcag_pairs = []
        for i in range(len(colors)):
            for j in range(i + 1, len(colors)):
                ratio = round(wcag_contrast(colors[i]["hex"], colors[j]["hex"]), 2)
                wcag_pairs.append({
                    "a": i,
                    "b": j,
                    "ratio": ratio,
                    "aa_normal": ratio >= 4.5,
                    "aa_large": ratio >= 3.0,
                })
        max_contrast = max((p["ratio"] for p in wcag_pairs), default=1.0)
        l_spread = round(max(lights) - min(lights), 2) if lights else 0.0
        chroma_mean = round(_mean(chromas), 2)
        hue_spread = round(_circular_hue_spread(hues), 2)
        harmony = _classify_harmony(hue_spread, chroma_mean)
        moods, emotions = self.derive_tags(ou_mean, pad_mean, max_contrast, l_spread, thresholds)

        return {
            "ou": {"mean": ou_mean, "spread": ou_spread},
            "pad": {"mean": pad_mean, "spread": pad_spread},
            "metrics": {
                "max_contrast": max_contrast,
                "lightness_mean": round(_mean(lights), 2),
                "lightness_spread": l_spread,
                "chroma_mean": chroma_mean,
                "hue_spread": hue_spread,
                "harmony": harmony,
            },
            "wcag_pairs": wcag_pairs,
            "moods": moods,
            "emotions": emotions,
        }

    def compute_thresholds(self, palettes: list[list[dict[str, Any]]]) -> dict[str, tuple[float, float]]:
        """Compute corpus-level (q25, q75) quartile bounds for tag assignment."""
        axes: dict[str, list[float]] = {
            k: [] for k in ("wc", "hl", "ap", "hs", "pleasure", "arousal", "dominance")
        }
        for colors in palettes:
            raw = self.analyze_palette(colors, thresholds=None)
            for k in ("wc", "hl", "ap", "hs"):
                axes[k].append(raw["ou"]["mean"][k])
            for k in ("pleasure", "arousal", "dominance"):
                axes[k].append(raw["pad"]["mean"][k])
        return {
            k: (_percentile(sorted(vals), 0.25), _percentile(sorted(vals), 0.75))
            for k, vals in axes.items()
        }
