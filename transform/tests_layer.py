"""Tests layer: expand taxonomy/test_needs.yaml into one row per (drug type, test, source).

Writes data/cache/test_matrix.csv (drug_type, family, test, test_label, method, tracker, stage,
source, source_tier, source_status, page, quote, link).
Run: uv run python -m transform.tests_layer
"""
import pandas as pd
import yaml

from transform.classify import CACHE, ROOT

load = lambda p: yaml.safe_load((ROOT / p).read_text())


def matrix():
    needs, cat, src = load("taxonomy/test_needs.yaml"), load("taxonomy/tests.yaml"), load("reference/test_sources.yaml")
    types = load("taxonomy/drug_types.yaml")["drug_types"]
    rows = []
    for n in needs["needs"]:
        ts = [x for t in n["types"] for x in (needs["groups"][t[6:]] if t.startswith("group:") else [t])]
        t, s = cat["tests"][n["test"]], src[n["source"]]
        for dt in ts:
            rows.append({"drug_type": dt, "family": types[dt]["family"], "test": n["test"], "test_label": t["label"],
                         "method": cat["methods"][t["method"]], "tracker": "; ".join(t.get("tracker", [])),
                         "stage": n["stage"], "source": n["source"], "source_tier": s["tier"], "source_status": s["status"],
                         "page": n.get("page"), "quote": n["quote"], "link": s.get("link", s["url"])})
    return pd.DataFrame(rows).drop_duplicates(["drug_type", "test", "source", "quote"])


def main():
    m = matrix()
    CACHE.mkdir(parents=True, exist_ok=True)
    m.to_csv(CACHE / "test_matrix.csv", index=False)
    per = m.groupby("drug_type").agg(tests=("test", "nunique"), sources=("source", "nunique"),
                                     guidance_only=("source_tier", lambda x: set(x) == {"guidance"}))
    print(f"{len(m)} rows, {m.drug_type.nunique()} types, {m.test.nunique()} tests, {m.source.nunique()} sources")
    print(per.sort_values("tests").to_string())


if __name__ == "__main__":
    main()
