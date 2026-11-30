"""Platforms layer: per test, the methods that measure it and the named commercial products per method.

Inputs: taxonomy/test_platforms.yaml, reference/platform_sources.yaml, taxonomy/tests.yaml.
Every method and product carries a source id and a verbatim quote from that source's fetched text
(ingest.platform_sources); tests/test_platforms.py checks each quote against the text, so nothing reaches a
page uncited. A test with no entry shows "no platform source found yet", never a guess.

Writes data/cache/platforms.csv (one row per test x method x product, or per test x method where a method has
no named product).
Run: uv run python -m transform.platforms
"""
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "cache" / "platforms.csv"


def load():
    tax = yaml.safe_load((ROOT / "taxonomy" / "test_platforms.yaml").read_text())
    srcs = yaml.safe_load((ROOT / "reference" / "platform_sources.yaml").read_text()) or {}
    tests = yaml.safe_load((ROOT / "taxonomy" / "tests.yaml").read_text())
    return tax, srcs, tests


def rows():
    tax, srcs, tests = load()
    out = []
    for test, entries in (tax.get("platforms") or {}).items():
        for i, e in enumerate(entries):
            m = tax["methods"][e["method"]]
            base = {"test": test, "test_label": tests["tests"][test]["label"], "method": e["method"],
                    "method_label": m["label"], "method_order": i, "tracker": m.get("tracker"),
                    "method_source": e["source"], "method_quote": e["quote"], "method_page": e.get("page")}
            prods = e.get("products") or []
            if not prods:
                out.append({**base, "product": None, "vendor": None, "product_source": None,
                            "product_quote": None, "product_page": None})
            for p in sorted(prods, key=lambda p: (p["vendor"].lower(), p["name"].lower())):
                out.append({**base, "product": p["name"], "vendor": p["vendor"], "product_source": p["source"],
                            "product_quote": p["quote"], "product_page": p.get("page")})
    df = pd.DataFrame(out)
    for col, field in (("method_source", "method"), ("product_source", "product")):
        df[f"{field}_tier"] = df[col].map(lambda s: srcs[s]["tier"] if isinstance(s, str) else None)
    return df


def main():
    df = rows()
    df.to_csv(OUT, index=False)
    tax, _, tests = load()
    print(f"{len(df)} rows -> {OUT.relative_to(ROOT)}; {df['test'].nunique()} of {len(tests['tests'])} tests "
          f"covered, {int(df['product'].notna().sum())} named products")


if __name__ == "__main__":
    main()
