"""Derive countries-110m.json from Natural Earth's ne_110m_admin_0_countries.geojson (source and checksum in this folder's notes).

Keeps the ISO code, the name and the outline rings, rounded to 0.01 degree (the 110m data is coarser than that),
keeps holes (Lesotho is a hole in South Africa; paths use fill-rule evenodd), and drops Antarctica and the French Southern and Antarctic Lands, which no trial lists. Projection happens at
build time (site/geo.py), so this file stays in longitude and latitude.

Run: uv run python reference/geo/derive.py <path to ne_110m_admin_0_countries.geojson>
"""
import hashlib
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "countries-110m.json"
DROP = {"ATA", "ATF"}


def main(src):
    raw = Path(src).read_bytes()
    g = json.loads(raw)
    out = []
    for f in g["features"]:
        p = f["properties"]
        if p["ADM0_A3"] in DROP:
            continue
        geom = f["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        rings = [[[round(x, 2), round(y, 2)] for x, y in ring] for poly in polys for ring in poly]
        iso = p["ISO_A2_EH"] if p["ISO_A2_EH"] != "-99" else p["ADM0_A3"]
        out.append({"iso": iso, "name": p["NAME"], "rings": rings})
    out.sort(key=lambda c: c["name"])
    OUT.write_text(json.dumps({"source": "Natural Earth 1:110m Admin 0 Countries",
                               "md5": hashlib.md5(raw).hexdigest(), "countries": out}, separators=(",", ":")))
    print(f"{len(out)} countries -> {OUT} ({OUT.stat().st_size / 1e3:.0f} KB)")


if __name__ == "__main__":
    main(sys.argv[1])
