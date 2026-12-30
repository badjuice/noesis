"""Draw the app icons (PNG) from the pixel logo in static/img/favicon.svg, for installing Noesis as an app.

    python3 tools/make_icons.py

Writes static/img/icon-192.png, icon-512.png (the logo on a light square), icon-maskable-512.png (more margin,
for Android's round and squircle masks) and apple-touch-icon.png (180 px, for iPhone and iPad). Run it again
when the logo changes. Needs Pillow (already used by the app).
"""
import re
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SVG = ROOT / "static/img/favicon.svg"
OUT = ROOT / "static/img"
BACKGROUND = (244, 246, 251, 255)


def shapes():
    """(colour, [(x, y, w, h), …]) from the SVG's paths, which are all 'MxYhWv1h-Wz' pixel runs."""
    svg = SVG.read_text()
    for fill, d in re.findall(r'<path fill="(#[0-9a-fA-F]{6})" d="([^"]+)"', svg):
        rects = [(int(x), int(y), int(w)) for x, y, w in re.findall(r"M(\d+) (\d+)h(\d+)v1h-\d+z", d)]
        yield tuple(int(fill[i:i + 2], 16) for i in (1, 3, 5)) + (255,), rects


def icon(size, logo_share, rounded):
    scale = 8  # draw large, then shrink: crisp pixel edges at any size
    big = size * scale
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    if rounded:
        draw.rounded_rectangle((0, 0, big - 1, big - 1), radius=big * 0.22, fill=BACKGROUND)
    else:
        draw.rectangle((0, 0, big, big), fill=BACKGROUND)
    # The logo is 16 × 12 pixels (rows 2 to 13 of a 16 × 16 grid).
    cell = big * logo_share / 16
    left, top = (big - 16 * cell) / 2, (big - 12 * cell) / 2 - 2 * cell
    for colour, rects in shapes():
        for x, y, w in rects:
            draw.rectangle((left + x * cell, top + y * cell, left + (x + w) * cell - 1, top + (y + 1) * cell - 1), fill=colour)
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    icon(192, 0.78, True).save(OUT / "icon-192.png")
    icon(512, 0.78, True).save(OUT / "icon-512.png")
    icon(512, 0.6, False).save(OUT / "icon-maskable-512.png")
    icon(180, 0.74, False).save(OUT / "apple-touch-icon.png")
    print("icons written to", OUT)
