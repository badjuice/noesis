"""Avatars for people without a photo, in the style each technician picks (Preferences → Appearance).

Everything comes from the person's name, so the same person always looks the same, on every page and every
computer; nothing is stored. Styles:

- initials  coloured initials (the colour picked from the name: av-0 … av-7)
- gradient  the initials on a gradient of two colours
- mono      the initials in grey, for a quiet page
- pattern   a symmetric pattern of squares, like a fingerprint of the name
- shapes    a few overlapping geometric shapes
- pixel     a small pixel-art face (hair, eyes, mouth, skin and colours picked from the name)

The generated ones are small inline SVGs (a few dozen squares at most), so a list with many people stays light.
"""
import hashlib

from django.utils.html import format_html
from django.utils.safestring import mark_safe

STYLES = ("initials", "gradient", "mono", "pattern", "shapes", "pixel")
GENERATED = {"pattern", "shapes", "pixel"}
HUES = 8


def digest(name):
    return hashlib.sha256((name or "").strip().casefold().encode()).digest()


def hue_class(name):
    """A stable colour for a person, picked from their name: av-0 … av-7 (the same as the |avatar_hue filter)."""
    n = sum(ord(ch) * (i + 1) for i, ch in enumerate((name or "").strip().casefold()))
    return f"av-{n % HUES}"


def initials(name):
    words = [w for w in (name or "").split() if w[:1].isalpha()]
    if not words:
        return "?"
    return (words[0][0] + (words[-1][0] if len(words) > 1 else "")).upper()


def _hsl(h, s, l):
    return f"hsl({h % 360} {s}% {l}%)"


def _svg(body, size=16, bg=None):
    back = f'<rect width="{size}" height="{size}" fill="{bg}"/>' if bg else ""
    return (f'<svg viewBox="0 0 {size} {size}" shape-rendering="crispEdges" aria-hidden="true" focusable="false">'
            f"{back}{body}</svg>")


def pattern(name):
    """5 × 5 squares, mirrored left to right, in one colour on a pale ground."""
    d = digest(name)
    hue = d[0] * 360 // 256
    fg, bg = _hsl(hue, 58, 46), _hsl(hue, 45, 92)
    cells = []
    for row in range(5):
        for col in range(3):
            if d[1 + row * 3 + col] & 1:
                for x in {col, 4 - col}:
                    cells.append(f'<rect x="{x + 0.5}" y="{row + 0.5}" width="1" height="1"/>')
    return _svg(f'<g fill="{fg}">{"".join(cells)}</g>', size=6, bg=bg)


def shapes(name):
    """Three shapes (a circle, a square turned, a triangle), placed and coloured from the name."""
    d = digest(name)
    hue = d[0] * 360 // 256
    pick = lambda i, lo, hi: lo + d[i] * (hi - lo) // 255
    c1, c2, c3 = _hsl(hue + 40, 70, 58), _hsl(hue + 160, 60, 48), _hsl(hue + 250, 65, 64)
    body = (
        f'<circle cx="{pick(1, 4, 16)}" cy="{pick(2, 4, 16)}" r="{pick(3, 5, 9)}" fill="{c1}" opacity=".9"/>'
        f'<rect x="{pick(4, 2, 12)}" y="{pick(5, 2, 12)}" width="{pick(6, 6, 10)}" height="{pick(6, 6, 10)}" '
        f'transform="rotate({pick(7, 0, 90)} 10 10)" fill="{c2}" opacity=".85"/>'
        f'<path d="M{pick(8, 0, 10)} 20 L{pick(9, 8, 20)} {pick(10, 4, 12)} L20 20Z" fill="{c3}" opacity=".85"/>'
    )
    return (f'<svg viewBox="0 0 20 20" aria-hidden="true" focusable="false"><rect width="20" height="20" '
            f'fill="{_hsl(hue, 40, 90)}"/>{body}</svg>')


SKINS = ["#f6d5b8", "#eebd96", "#d69b72", "#b6774f", "#8d5537", "#5f3a24"]
HAIRS = ["#2b2118", "#4a3020", "#7a4a26", "#b07a3c", "#d8b25c", "#a33a26", "#6b6b6b", "#e8e4dc"]


def pixel(name):
    """A 10 × 10 pixel face: background, hair (one of four cuts), eyes, mouth, sometimes glasses or cheeks."""
    d = digest(name)
    hue = d[0] * 360 // 256
    skin, hair = SKINS[d[1] % len(SKINS)], HAIRS[d[2] % len(HAIRS)]
    rects = []

    def px(x, y, w, h, fill):
        rects.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>')

    px(2, 2, 6, 7, skin)            # face
    px(1, 5, 1, 2, skin)            # ears
    px(8, 5, 1, 2, skin)
    cut = d[3] % 4
    if cut == 0:                    # short
        px(2, 1, 6, 2, hair); px(1, 2, 1, 3, hair); px(8, 2, 1, 3, hair)
    elif cut == 1:                  # fringe
        px(2, 1, 6, 1, hair); px(2, 2, 6, 1, hair); px(1, 2, 2, 4, hair); px(7, 2, 2, 4, hair)
    elif cut == 2:                  # long
        px(2, 1, 6, 2, hair); px(1, 2, 1, 7, hair); px(8, 2, 1, 7, hair)
    else:                           # bun / tall
        px(4, 0, 2, 1, hair); px(2, 1, 6, 2, hair); px(1, 2, 1, 2, hair); px(8, 2, 1, 2, hair)
    eye = "#1d1d1f"
    px(3, 5, 1, 1, eye); px(6, 5, 1, 1, eye)
    if d[4] % 4 == 0:               # glasses
        frame = _hsl(hue + 180, 30, 30)
        px(2, 4, 3, 1, frame); px(5, 4, 3, 1, frame)
    mouth = d[5] % 3
    lip = "#a8434a"
    if mouth == 0:
        px(4, 7, 2, 1, lip)
    elif mouth == 1:
        px(3, 7, 1, 1, lip); px(4, 8, 2, 1, lip); px(6, 7, 1, 1, lip)
    else:
        px(4, 7, 2, 1, "#5a2228")
    if d[6] % 3 == 0:               # cheeks
        px(2, 6, 1, 1, "#e98c8c"); px(7, 6, 1, 1, "#e98c8c")
    px(3, 9, 4, 1, _hsl(hue + 30, 55, 45))  # collar
    return _svg("".join(rects), size=10, bg=_hsl(hue, 50, 82))


ART = {"pattern": pattern, "shapes": shapes, "pixel": pixel}


def render(name, style="initials", size_class="", extra=""):
    """The avatar as HTML: <span class="avatar …">…</span>."""
    style = style if style in STYLES else "initials"
    cls = f"avatar {size_class} {hue_class(name)} {extra}".split()
    if style in GENERATED:
        cls.append("avatar-art")
        return format_html('<span class="{}" aria-hidden="true">{}</span>', " ".join(cls), mark_safe(ART[style](name)))
    if style != "initials":
        cls.append(f"avatar-{style}")
    return format_html('<span class="{}" aria-hidden="true">{}</span>', " ".join(cls), initials(name))
