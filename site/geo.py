"""Server-rendered SVG maps for the geography page: a world map of countries and a tile map of US states.

World: Natural Earth 1:110m outlines (reference/geo/countries-110m.json), Equal Earth projection, which is
equal-area, so a country's shade is not inflated or shrunk by its drawn size the way Mercator does. Countries
too small to draw at 1:110m (Singapore, Hong Kong, Malta) are in the table under the map, not on it.

US: one square per state plus DC, in a fixed grid that keeps rough geography. Every state is the same size,
so Rhode Island and Delaware are as readable as Texas, which an outline map of the US cannot do.

Each shape carries data-k (its key in the page's data) and a <title>, which the browser shows on hover.
The page script recolors shapes by class (m0 = no trial listed a site there, m1..m5 = the five bins).
"""
import json
import math
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEO = ROOT / "reference" / "geo" / "countries-110m.json"

A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796
M = math.sqrt(3) / 2


def equal_earth(lon, lat):
    lam, phi = math.radians(lon), math.radians(lat)
    t = math.asin(M * math.sin(phi))
    t2 = t * t
    t6 = t2 * t2 * t2
    x = 2 * math.sqrt(3) * lam * math.cos(t) / (3 * (9 * A4 * t6 * t2 + 7 * A3 * t6 + 3 * A2 * t2 + A1))
    y = t * (A4 * t6 * t2 + A3 * t6 + A2 * t2 + A1)
    return x, y


def countries():
    return json.loads(GEO.read_text())["countries"]


def world(fill, *, width=1000, desc=""):
    """fill: {iso: (class, title)}. Shapes not in fill are drawn as m0 with their own name as the title."""
    shapes = countries()
    proj = [[[equal_earth(lon, lat) for lon, lat in ring] for ring in c["rings"]] for c in shapes]
    xs = [p[0] for rs in proj for r in rs for p in r]
    ys = [p[1] for rs in proj for r in rs for p in r]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    k = width / (x1 - x0)
    height = round((y1 - y0) * k)
    out = [f'<svg class="chart map" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(desc)}">',
           f"<desc>{escape(desc)}</desc>"]
    for c, rings in zip(shapes, proj):
        d = "".join("M" + "L".join(f"{(x - x0) * k:.1f},{(y1 - y) * k:.1f}" for x, y in r) + "Z" for r in rings)
        cls, title = fill.get(c["iso"], ("m0", c["name"]))
        out.append(f'<path class="{cls}" data-k="{escape(c["iso"])}" d="{d}"><title>{escape(title)}</title></path>')
    out.append("</svg>")
    return "".join(out)


# (row, column) per state, a common tile-grid layout: Alaska top left, Hawaii bottom left, Maine top right.
US_TILES = {
    "AK": (0, 0), "ME": (0, 10),
    "VT": (1, 9), "NH": (1, 10),
    "WA": (2, 0), "ID": (2, 1), "MT": (2, 2), "ND": (2, 3), "MN": (2, 4), "IL": (2, 5), "WI": (2, 6), "MI": (2, 7),
    "NY": (2, 8), "RI": (2, 9), "MA": (2, 10),
    "OR": (3, 0), "NV": (3, 1), "WY": (3, 2), "SD": (3, 3), "IA": (3, 4), "IN": (3, 5), "OH": (3, 6), "PA": (3, 7),
    "NJ": (3, 8), "CT": (3, 9),
    "CA": (4, 0), "UT": (4, 1), "CO": (4, 2), "NE": (4, 3), "MO": (4, 4), "KY": (4, 5), "WV": (4, 6), "VA": (4, 7),
    "MD": (4, 8), "DE": (4, 9),
    "AZ": (5, 1), "NM": (5, 2), "KS": (5, 3), "AR": (5, 4), "TN": (5, 5), "NC": (5, 6), "SC": (5, 7), "DC": (5, 8),
    "OK": (6, 3), "LA": (6, 4), "MS": (6, 5), "AL": (6, 6), "GA": (6, 7),
    "HI": (7, 0), "TX": (7, 3), "FL": (7, 8),
}


def us_tiles(fill, *, size=46, gap=4, desc=""):
    """fill: {abbr: (class, title)}."""
    rows = 1 + max(r for r, _ in US_TILES.values())
    cols = 1 + max(c for _, c in US_TILES.values())
    w, h = cols * (size + gap) - gap, rows * (size + gap) - gap
    out = [f'<svg class="chart map tiles" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(desc)}">',
           f"<desc>{escape(desc)}</desc>"]
    for ab, (r, c) in US_TILES.items():
        cls, title = fill.get(ab, ("m0", ab))
        x, y = c * (size + gap), r * (size + gap)
        out.append(f'<g class="{cls}" data-k="{ab}"><title>{escape(title)}</title>'
                   f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="3"/>'
                   f'<text x="{x + size / 2}" y="{y + size / 2 + 4}" text-anchor="middle">{ab}</text></g>')
    out.append("</svg>")
    return "".join(out)
