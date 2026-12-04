# Geography tab: build notes (2026-12-04)

Where industry trials list their sites, by country and US state, for all drug types or one at a time.
Asked for 2026-12-04 ("a regional/geographic presentation of the sites involved, as another tab").

## What it counts

The trials layer's own set: therapeutic trials with an industry lead sponsor, by registered start year,
2016-20 against 2021-25. Each trial counts once in every country where it lists a site, and once in every
US state, so a 12-country trial counts in all 12. Shares are of trials that list any site. Change follows
the site's base rule (2016-20 base of 20 for full strength, 15-19 marked *, fewer shows –).

| Piece | File |
|---|---|
| Fetch | `ingest/ctgov_sites.py` -> `data/raw/ctgov/sites-YYYY-MM-DD.json` (LocationCountry, LocationState only, ~14 MB; refuses to write under 95% of the scope) |
| Country names | `reference/geo/ctgov_countries.yaml`: 200 ClinicalTrials.gov names -> ISO code and display name, plus the codes too small to draw |
| Outlines | `reference/geo/countries-110m.json` from Natural Earth 1:110m (public domain), built by `reference/geo/derive.py`, md5 pinned in `tests/test_geography.py` |
| Layer | `transform/geography.py`, called by `transform/panel.py` (key `geography`) |
| Page | `site/geo.py` (Equal Earth world map, US tile grid), `site/templates/geography.html.j2` |
| Tests | `tests/test_geography.py` |

Regions: United States, China, Europe (EU-27, UK, Switzerland, Norway, Iceland, Liechtenstein), Elsewhere.

## Results, snapshot 2026-12-04

| | 2016-20 | 2021-25 |
|---|---|---|
| Trials listing a site | 14,311 | 14,746 of 15,499 |
| List a US site | 56% | 51% |
| List a site in China | 16% | 31% |
| List a site in Europe | 40% | 33% |
| Two or more countries | | 34% |

CAR-T is the outlier: 56% of its 2021-25 trials list a site in China, 35% in the US.

## Choices

- Equal Earth projection, so shade is not inflated by drawn area. Countries too small at 1:110m
  (Singapore, Hong Kong, Malta and 29 others) are in the table, not on the map.
- US as a tile grid, one square per state and DC, so small states read as clearly as large ones.
- One indigo ramp, five steps plus a "none listed" gray, validated light and dark (`validate_palette.js --ordinal`).
  Bins are quantiles of the selection's counts rounded to round numbers, so each selection gets its own legend.
- Served HTML shows all drug types; the selector recolors in place and reads `#<type or family id>`.
  Each drug type page links to its own view from the end of the trials layer.

## Monthly

`sites` is a fetch step (after `biomarker_ids`). A failure keeps last month's file and the page dates it.
A ClinicalTrials.gov country name not in the yaml lands in `unmapped`; a test fails if any name with 20 or
more trials in a period has no code, so add it to the yaml when that test names one.
