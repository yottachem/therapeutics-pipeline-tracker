"""Geography layer: where industry trials list their sites, per drug type, per family and overall.

Input: the newest data/raw/ctgov/sites-*.json (ingest.ctgov_sites), joined on NCT id to the same trial frame
every other trial figure uses (transform.panel.trials_frame: therapeutic, industry lead sponsor, by registered
start year). Country names are ClinicalTrials.gov's; reference/geo/ctgov_countries.yaml gives each its ISO code
(which shape it colors on the map, and which region it counts toward) and a short display name.

Counting rules (shown on the methods page):
- A trial counts once in every country where it lists at least one site, so country counts add up to more
  than the trial total: a trial in 12 countries counts in each.
- Shares are of the trials in that period that list any site. Trials that list none (most withdrawn trials,
  and trials registered before their sites were chosen) are counted apart and named on the page.
- Change per country follows the site's change rule (2021-25 against a 2016-20 base of at least 20).
- US states: trials with a US site, counted once per state.

Run: called by transform.panel; standalone `uv run python -m transform.geography` prints the top countries.
"""
import json
import re
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "ctgov"
EARLY, RECENT = range(2016, 2021), range(2021, 2026)
# Europe as the region column reads it: the EU-27, the UK and the EFTA states
EUROPE = set("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE "
             "GB CH NO IS LI".split())
# ClinicalTrials.gov spells US states out; the tile map keys them by postal code
US_NAMES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR", "California": "CA", "Colorado": "CO",
    "Connecticut": "CT", "Delaware": "DE", "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA",
    "Hawaii": "HI", "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
    "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI",
    "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV",
    "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY", "North Carolina": "NC",
    "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA",
    "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX",
    "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV",
    "Wisconsin": "WI", "Wyoming": "WY",
}
REGIONS = [("US", "United States"), ("CN", "China"), ("EU", "Europe"), ("XX", "Elsewhere")]


def latest():
    fs = sorted(RAW.glob("sites-*.json"))
    if not fs:
        raise FileNotFoundError("no data/raw/ctgov/sites-*.json: run ingest.ctgov_sites")
    return fs[-1]


def snapshot():
    m = re.search(r"\d{4}-\d{2}-\d{2}", latest().stem)
    return m.group(0) if m else None


def countries():
    """{ctgov name: {"iso": code or None, "name": display name}}."""
    return yaml.safe_load((ROOT / "reference" / "geo" / "ctgov_countries.yaml").read_text())["countries"]


def countries_small():
    """ISO codes of countries with sites but no shape at 1:110m (Singapore, Hong Kong, Malta): table only."""
    return yaml.safe_load((ROOT / "reference" / "geo" / "ctgov_countries.yaml").read_text()).get("too_small", [])


def region(iso):
    return "US" if iso == "US" else "CN" if iso == "CN" else "EU" if iso in EUROPE else "XX"


def frames():
    sites = json.loads(latest().read_text())["trials"]
    cmap = countries()
    n = pd.Series({k: v["n"] for k, v in sites.items()}, name="sites")
    c = pd.DataFrame([(k, name) for k, v in sites.items() for name in v["c"]], columns=["nct", "country"])
    c["iso"] = c.country.map(lambda x: (cmap.get(x) or {}).get("iso"))
    c["region"] = c.iso.map(region)
    s = pd.DataFrame([(k, st) for k, v in sites.items() for st in v.get("us", {})], columns=["nct", "state"])
    return n, c, s


def counts(ncts, c):
    return c[c.nct.isin(ncts)].groupby("country").nct.nunique()


def block(early, recent, n, c, s, us_names):
    """One selection: early and recent are sets of NCT ids."""
    listed_e = {x for x in early if n.get(x, 0) > 0}
    listed_r = {x for x in recent if n.get(x, 0) > 0}
    ce, cr = counts(listed_e, c), counts(listed_r, c)
    cc = {k: [int(ce.get(k, 0)), int(cr.get(k, 0))] for k in set(ce.index) | set(cr.index)}
    st = s[s.state.isin(us_names)].assign(abbr=lambda d: d.state.map(us_names))
    se = st[st.nct.isin(listed_e)].groupby("abbr").nct.nunique()
    sr = st[st.nct.isin(listed_r)].groupby("abbr").nct.nunique()
    ss = {k: [int(se.get(k, 0)), int(sr.get(k, 0))] for k in set(se.index) | set(sr.index)}
    rc, ec = c[c.nct.isin(listed_r)], c[c.nct.isin(listed_e)]
    per_trial = rc.groupby("nct").country.nunique()
    reg = lambda d: {r: int(d[d.region.eq(r)].nct.nunique()) for r, _ in REGIONS}
    return {"trials": len(recent), "listed": len(listed_r), "listed_early": len(listed_e),
            "multi": int((per_trial >= 2).sum()), "regions": reg(rc), "regions_early": reg(ec), "c": cc, "s": ss}


def build(ind, types, fams, us_names=US_NAMES):
    """ind: industry trial frame with year, drug_type (list) and family (list). Returns the panel's geography."""
    n, c, s = frames()
    period = lambda d, yrs: set(d[d.year.isin(yrs)].nct)
    sels = [("all", "All drug types", "", ind)]
    by_fam, by_type = ind.explode("family"), ind.explode("drug_type")
    for f, fv in sorted(fams.items(), key=lambda kv: kv[1]["order"]):
        sels.append((f, fv["label"], "Drug family", by_fam[by_fam.family.eq(f)]))
    for k, v in sorted(types.items(), key=lambda kv: kv[1]["label"]):
        if v.get("display") != "family_total_only":
            sels.append((k, v["label"], fams[v["family"]]["label"], by_type[by_type.drug_type.eq(k)]))
    out = {}
    for sid, label, group, d in sels:
        out[sid] = {"label": label, "group": group, **block(period(d, EARLY), period(d, RECENT), n, c, s, us_names)}
    cmap = countries()
    names = {k: {"iso": v.get("iso"), "name": v.get("name", k)} for k, v in cmap.items()}
    return {"snapshot": snapshot(), "selections": out, "countries": names,
            "unmapped": sorted(set(c.country) - set(cmap)), "regions": dict(REGIONS)}
