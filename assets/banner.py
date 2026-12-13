# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools>=4.50", "brotli>=1.1", "uharfbuzz>=0.40"]
# ///
"""Generate the profile banner: assets/banner-light.svg and assets/banner-dark.svg.

    uv run assets/banner.py

Text is shaped with HarfBuzz and converted to SVG paths, so the banner renders
identically everywhere without any fonts installed. Fonts (Newsreader, Geist Mono)
are downloaded once from jsDelivr into ~/.cache/profile-banner.

To change the wording, edit NAME / TAGLINE / TITLE below and re-run. Keep the
README's <img alt> in sync with TITLE.
"""

import io
import urllib.request
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

NAME = "Jeremy Li"
TAGLINE = "AGI research — reasoning and abstraction"
TITLE = "Jeremy Li — AGI research: reasoning and abstraction"

OUT = Path(__file__).resolve().parent
CACHE = Path.home() / ".cache" / "profile-banner"
CDN = "https://cdn.jsdelivr.net/npm/@fontsource"
SERIF = f"{CDN}/newsreader@5.3.1/files/newsreader-latin-400-normal.woff2"
MONO = f"{CDN}/geist-mono@5.3.1/files/geist-mono-latin-400-normal.woff2"

# GitHub Primer colours, so the banner sits naturally on github.com in each theme.
THEMES = {
    "light": dict(fg="#1f2328", muted="#59636e", faint="#d1d9e0", accent="#0969da"),
    "dark": dict(fg="#f0f6fc", muted="#9198a1", faint="#3d444d", accent="#4493f8"),
}

# Canvas and type (SVG user units; the README scales the image to 100% width).
W, H = 1200, 200
X0 = 4  # left edge, aligned with the README body text
NAME_SIZE, NAME_TRACKING, NAME_BASELINE = 104, -0.02, 102
TAG_SIZE, TAG_GAP = 26, 62  # tagline baseline sits TAG_GAP below the name's

# ARC-style motif: the input shows one corner of a pattern; the output completes
# its fourfold mirror symmetry. Inferred cells are outlined in the accent colour.
SEED = [
    "##...",
    "#....",
    ".....",
    ".....",
    ".....",
]
CELL, GAP = 20, 4
ARROW_W = 64


def fetch(url: str) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / url.rsplit("/", 1)[-1]
    if not path.exists():
        with urllib.request.urlopen(url) as r:
            path.write_bytes(r.read())
    return path


class Face:
    def __init__(self, url: str):
        self.tt = TTFont(fetch(url))  # woff2 is decoded via brotli
        self.tt.flavor = None
        buf = io.BytesIO()
        self.tt.save(buf)
        self.hbfont = hb.Font(hb.Face(buf.getvalue()))
        self.upem = self.tt["head"].unitsPerEm
        self.glyphset = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()

    def path(self, text: str, x: float, y: float, size: float, tracking: float = 0.0) -> str:
        """Shape `text` and return it as one SVG path (`tracking` is in em)."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hbfont, buf, {"kern": True, "liga": True})
        s = size / self.upem
        pen = SVGPathPen(self.glyphset, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        cx = 0
        glyphs = list(zip(buf.glyph_infos, buf.glyph_positions))
        for i, (info, pos) in enumerate(glyphs):
            gx = x + (cx + pos.x_offset) * s
            gy = y - pos.y_offset * s
            self.glyphset[self.order[info.codepoint]].draw(TransformPen(pen, (s, 0, 0, -s, gx, gy)))
            cx += pos.x_advance
            if i < len(glyphs) - 1:
                cx += tracking * self.upem
        return pen.getCommands()


def mirror_complete(seed):
    n = len(seed)
    base = [[c == "#" for c in row] for row in seed]
    out = [[False] * n for _ in range(n)]
    for r in range(n):
        for c in range(n):
            if base[r][c]:
                for rr, cc in {(r, c), (r, n - 1 - c), (n - 1 - r, c), (n - 1 - r, n - 1 - c)}:
                    out[rr][cc] = True
    return base, out


def grid(x, y, cells, base, t, inferred=False):
    parts = []
    for r, row in enumerate(cells):
        for c, filled in enumerate(row):
            cx, cy = x + c * (CELL + GAP), y + r * (CELL + GAP)
            if filled and inferred and not base[r][c]:
                parts.append(
                    f'<rect x="{cx + 1}" y="{cy + 1}" width="{CELL - 2}" height="{CELL - 2}" rx="1.5" '
                    f'fill="none" stroke="{t["accent"]}" stroke-width="2"/>'
                )
            elif filled:
                parts.append(f'<rect x="{cx}" y="{cy}" width="{CELL}" height="{CELL}" rx="1.5" fill="{t["fg"]}"/>')
            else:
                parts.append(
                    f'<rect x="{cx + 0.5}" y="{cy + 0.5}" width="{CELL - 1}" height="{CELL - 1}" rx="1.5" '
                    f'fill="none" stroke="{t["faint"]}" stroke-width="1"/>'
                )
    return "\n    ".join(parts)


def build(t, serif: Face, mono: Face) -> str:
    name_d = serif.path(NAME, X0, NAME_BASELINE, NAME_SIZE, NAME_TRACKING)
    tag_d = mono.path(TAGLINE, X0 + 2, NAME_BASELINE + TAG_GAP, TAG_SIZE)

    # Motif, right-aligned and centred on the text block (cap top to tagline baseline).
    n = len(SEED)
    gsize = n * CELL + (n - 1) * GAP
    base, out = mirror_complete(SEED)
    top, bottom = NAME_BASELINE - NAME_SIZE * 0.68, NAME_BASELINE + TAG_GAP
    gy = round((top + bottom) / 2 - gsize / 2)
    gx2 = W - 4 - gsize
    gx1 = gx2 - ARROW_W - gsize
    ay = gy + gsize / 2
    ax0, ax1 = gx1 + gsize + 18, gx2 - 18
    arrow = (
        f'<path d="M{ax0} {ay}H{ax1}M{ax1 - 7} {ay - 6}L{ax1} {ay}L{ax1 - 7} {ay + 6}" '
        f'fill="none" stroke="{t["muted"]}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="title">
  <title id="title">{TITLE}</title>
  <path fill="{t['fg']}" d="{name_d}"/>
  <path fill="{t['muted']}" d="{tag_d}"/>
  <g>
    {grid(gx1, gy, base, base, t)}
  </g>
  {arrow}
  <g>
    {grid(gx2, gy, out, base, t, inferred=True)}
  </g>
</svg>
"""


def main():
    serif, mono = Face(SERIF), Face(MONO)
    for theme, colours in THEMES.items():
        path = OUT / f"banner-{theme}.svg"
        path.write_text(build(colours, serif, mono))
        print(f"wrote {path.relative_to(OUT.parent)}")


if __name__ == "__main__":
    main()
