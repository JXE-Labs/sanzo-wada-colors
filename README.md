# Sanzo Wado Colors

348 historical colour combinations (2, 3, and 4 colours) from 159 unique colours compiled by Sanzo Wada (1883–1967), enriched with **psychophysical emotion scores, harmony metrics, and WCAG 2.2 contrast ratios** via zero-dependency Python.

![book](./images/print.jpg)

## Data Files

| File | Description |
| --- | --- |
| `colors.json` | Upstream 159 unique colours (`name`, `combinations`, `swatch`, `cmyk`, `lab`, `rgb`, `hex`). Left untouched for compatibility. |
| `combinations.json` | Inverted by palette ID (`1–348`), enriched with `ou`, `pad`, `metrics`, `wcag_pairs`, `moods`, and `emotions`. |

## Why the Emotion Mapping Works

Mood and emotion tags are **derived mathematically from published psychophysics**, not guessed:

1. **Ou, Luo, Woodcock & Wright (2004)** — *Color Research & Application* (CIELAB cylindrical coordinates $L^*, C^*, h^\circ$):
   - **Warm–Cool (`wc`):** $-0.5 + 0.02\,(C^*)^{1.07}\cos(h - 50^\circ)$ — orange-red ($50^\circ$) peaks warm.
   - **Heavy–Light (`hl`):** $-2.1 + 0.05\,(100 - L^*)$ — lighter colours feel airy, darker feel grounded/heavy.
   - **Active–Passive (`ap`):** $-1.1 + 0.03\sqrt{(C^*)^2 + ((L^* - 50)/1.5)^2}$ — distance from neutral mid-grey drives perceived energy.
   - **Hard–Soft (`hs`):** $11.1 + 0.03\,(100 - L^*) - 11.4\,(\max(C^*, 0.1))^{0.02}$ — captures tactile edge (`C*` clamped at `0.1` so pure neutrals stay continuous).

2. **Valdez & Mehrabian (1994)** — *J. Exp. Psychol. Gen.* (standardized HSV Brightness $B_z$ and Saturation $S_z$):
   - **Pleasure:** $0.69B_z + 0.22S_z$ — bright + saturated feels inviting.
   - **Arousal:** $-0.31B_z + 0.60S_z$ — vivid feels energetic; muted feels calm.
   - **Dominance:** $-0.76B_z + 0.32S_z$ — dark + rich feels authoritative; light feels gentle.

Discrete `moods` (`cool`/`warm`/`neutral`, `airy`/`grounded`/`heavy`, `soft`/`hard`, `high-contrast`/`tonal`) and `emotions` (`passive`/`balanced`/`active`, `calm`/`energetic`, `restrained`/`inviting`, `gentle`/`authoritative`) are assigned via **corpus quartiles (25th / 75th percentile)** across all 348 combinations.

**Scope limit:** these models measure universal perceptual dimensions. Cultural associations (e.g., ceremonial colours) are not physics and stay intentionally outside this repo.

## Python API

```python
import json
from src.color_emotion import ColorEmotionAnalyzer

colors = json.load(open("colors.json"))
analyzer = ColorEmotionAnalyzer(colors)

result = analyzer.analyze_palette(colors[:3])
print(result["ou"]["mean"], result["pad"]["mean"])
print(result["moods"], result["emotions"], result["metrics"]["max_contrast"])
```

## Commands (Python stdlib only)

```sh
python3 src/build_combinations.py          # regenerate combinations.json
python3 -m unittest src/test_color_emotion.py -v

python3 src/pick.py --id 176
python3 src/pick.py --mood cool --emotion calm --min-contrast 4.5 --limit 5
python3 src/pick.py --match "#ae5224" --limit 3 --json
```

## CMYK & Print Note

`rgb`, `lab` (D50), and `hex` in `colors.json` are ICC-converted from CMYK using `U.S. Web Coated (SWOP) v2.icc` → `sRGB IEC61966-2.1.icc` (Relative Colorimetric + BPC). For **uncoated** paper/cartons, colours print slightly darker and less saturated — always verify a physical proof before press.

To regenerate `colors.json` from `src/data/swatches/` with different ICC profiles, install `requirements.txt` (`littlecms`) and run `python3 src/augment_sanzo.py`.

## Attribution & License

Original book by Sanzo Wada (Seigensha Art). Digitised by Dain M. Blodorn Kim (`dblodorn/sanzo-wada`), ICC-converted by Matt DesLauriers (`mattdesl/dictionary-of-colour-combinations`), and extended with `ColorEmotionAnalyzer` under the MIT License — see [LICENSE.md](./LICENSE.md).
