# Pinned map data

| File | What | Source |
|---|---|---|
| `countries-110m.json` | Country outlines for the world map (`site/geo.py`), longitude and latitude rounded to 0.01 degree | Natural Earth 1:110m Cultural Vectors, Admin 0 Countries, `ne_110m_admin_0_countries.geojson` from https://github.com/nvkelso/natural-earth-vector (`geojson/`), downloaded 2026-12-04, md5 `21abb20e7c74fc0c66b8dd955f8f7f73` (also stored in the file) |
| `derive.py` | Builds `countries-110m.json` from that GeoJSON | This repo |
| `ctgov_countries.yaml` | ClinicalTrials.gov country name to ISO code (the shape it colors, the region it counts toward) and a short display name | This repo, checked by hand against the names the site lists carry |

Natural Earth is in the public domain (https://www.naturalearthdata.com/about/terms-of-use/): no
attribution is required, and the map credits it anyway on the methods page.

Pinned rather than fetched for the same reason as the word list: the build reads no file outside the
repo and draws the same map on every host. Antarctica and the French Southern and Antarctic Lands are
dropped; no trial lists a site there. Two shapes have no ISO code in Natural Earth (Northern Cyprus,
Somaliland) and carry Natural Earth's own three-letter code, which no ClinicalTrials.gov name maps to.
