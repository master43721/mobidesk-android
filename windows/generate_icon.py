"""Generate crisp MobiDesk BrandMark PNG and multi-size Windows ICO assets.

Matches app/src/main/java/com/mobidesk/android/ui/BrandMark.kt exactly.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw

BG_COLOR = (248, 250, 252, 255)   # #F8FAFC
NAVY = (10, 46, 92, 255)          # #0A2E5C
TEAL = (0, 168, 150, 255)         # #00A896


def _lerp_color(c1: Tuple[int, int, int, int], c2: Tuple[int, int, int, int], t: float) -> Tuple[int, int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * t)),
        int(round(c1[1] + (c2[1] - c1[1]) * t)),
        int(round(c1[2] + (c2[2] - c1[2]) * t)),
        255,
    )


def _create_gradient_overlay(size: int) -> Image.Image:
    """Horizontal gradient from NAVY (x=8/64) to TEAL (x=56/64)."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    start_x = 8.0 / 64.0 * size
    end_x = 56.0 / 64.0 * size
    span = max(1.0, end_x - start_x)
    for x in range(size):
        col = _lerp_color(NAVY, TEAL, (x - start_x) / span)
        for y in range(size):
            px[x, y] = col
    return img


def _draw_thick_polyline(draw: ImageDraw.ImageDraw, points, width: float, fill: int = 255) -> None:
    r = width / 2.0
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        draw.line([(x0, y0), (x1, y1)], fill=fill, width=max(1, int(round(width))))
    for x, y in points:
        draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def _draw_stroked_round_rect(draw: ImageDraw.ImageDraw, x0, y0, x1, y1, radius, width, fill=255) -> None:
    half = width / 2.0
    draw.rounded_rectangle(
        [x0 - half, y0 - half, x1 + half, y1 + half],
        radius=radius + half,
        outline=fill,
        width=max(1, int(round(width))),
    )


def _draw_stroked_circle(draw: ImageDraw.ImageDraw, cx, cy, r, width, stroke_color, fill_color) -> None:
    half = width / 2.0
    outer_r = r + half
    inner_r = max(0.0, r - half)
    draw.ellipse([cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r], fill=stroke_color)
    draw.ellipse([cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r], fill=fill_color)


def render_brand_mark(size: int = 512) -> Image.Image:
    """Render the MobiDesk BrandMark at supersampled resolution."""
    scale_factor = 4
    hi = size * scale_factor
    s = hi / 64.0
    stroke = 3.2 * s

    base = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))
    base_draw = ImageDraw.Draw(base)
    base_draw.rounded_rectangle([0, 0, hi - 1, hi - 1], radius=15.0 * s, fill=BG_COLOR)

    # Mask for gradient-stroked vector elements (centered strokes matching Compose/Qt)
    mask = Image.new("L", (hi, hi), 0)
    md = ImageDraw.Draw(mask)

    # Phone outline (left): (9, 14) size (16, 36), radius 3.5
    _draw_stroked_round_rect(md, 9 * s, 14 * s, 25 * s, 50 * s, 3.5 * s, stroke)

    # Desktop monitor (right): (31, 17) size (24, 23), radius 3.0
    _draw_stroked_round_rect(md, 31 * s, 17 * s, 55 * s, 40 * s, 3.0 * s, stroke)

    # Monitor stand
    _draw_thick_polyline(md, [(43 * s, 40 * s), (43 * s, 46.5 * s)], stroke)
    _draw_thick_polyline(md, [(36.5 * s, 46.5 * s), (49.5 * s, 46.5 * s)], stroke)

    # Stepped circuit line connecting phone node to monitor node
    circuit_pts = [
        (20.5 * s, 32.5 * s),
        (28.5 * s, 32.5 * s),
        (32.5 * s, 28.5 * s),
        (39.5 * s, 28.5 * s),
    ]
    _draw_thick_polyline(md, circuit_pts, 2.8 * s)

    gradient = _create_gradient_overlay(hi)
    base.paste(gradient, (0, 0), mask)

    # Crisp solid accents on top
    draw = ImageDraw.Draw(base)

    # Phone speaker notch
    notch_r = (2.2 * s) / 2.0
    draw.line([(14.5 * s, 18.5 * s), (19.5 * s, 18.5 * s)], fill=NAVY, width=max(1, int(round(2.2 * s))))
    draw.ellipse([14.5 * s - notch_r, 18.5 * s - notch_r, 14.5 * s + notch_r, 18.5 * s + notch_r], fill=NAVY)
    draw.ellipse([19.5 * s - notch_r, 18.5 * s - notch_r, 19.5 * s + notch_r, 18.5 * s + notch_r], fill=NAVY)

    # Phone home dot
    hr = 1.5 * s
    draw.ellipse([17 * s - hr, 45.5 * s - hr, 17 * s + hr, 45.5 * s + hr], fill=NAVY)

    # Phone circuit node (centered ring matching Compose Stroke)
    _draw_stroked_circle(draw, 17.5 * s, 32.5 * s, 3.2 * s, 2.6 * s, NAVY, BG_COLOR)

    # Monitor circuit node (centered ring matching Compose Stroke)
    _draw_stroked_circle(draw, 43 * s, 28.5 * s, 3.4 * s, 2.6 * s, TEAL, BG_COLOR)

    resample = getattr(Image, "Resampling", Image).LANCZOS
    return base.resize((size, size), resample)


def generate_assets(out_dir: Path | None = None) -> tuple[Path, Path]:
    target_dir = out_dir or (Path(__file__).resolve().parent / "assets")
    target_dir.mkdir(parents=True, exist_ok=True)

    master = render_brand_mark(512)
    png_path = target_dir / "mobidesk.png"
    ico_path = target_dir / "mobidesk.ico"

    master.save(png_path, format="PNG")
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    master.save(ico_path, format="ICO", sizes=ico_sizes)
    return png_path, ico_path


if __name__ == "__main__":
    png, ico = generate_assets()
    print(f"Generated {png} and {ico}")
