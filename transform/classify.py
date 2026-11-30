"""Classify every in-scope intervention into a drug type and report coverage.

Inputs: latest data/raw/ctgov/studies-*.jsonl, taxonomy/drug_types.yaml,
data/cache/mesh_index.json, data/cache/chembl_codes.json (optional).
Outputs (data/cache/): interventions.parquet, trials.parquet, coverage.json,
flagged_codes.csv. Pass order and precedence: taxonomy/drug_types.yaml header.
"""
import json
import re
from collections import Counter
from pathlib import Path

import pandas as pd
import yaml

from ingest.chembl_codes import code_of

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
DRUG_TYPES = {"DRUG", "BIOLOGICAL", "GENETIC", "COMBINATION_PRODUCT"}

DOSE = re.compile(r"\b\d+(\.\d+)?\s*(mg|mcg|µg|ug|g|ml|mL|iu|IU|units?|%|mg/kg|mg/m2|mmol)\b.*", re.I)
FORM = re.compile(r"\b(mouthwash|rinse|lozenges?|gum|vaginal|nasal|ophthalmic|eye|ear|rectal|suppositor(y|ies)|transdermal|buccal|sublingual|nebuli[sz]ed|powder|granules?|syrup|elixir|emulsion|liposomal|pegylated|for|of|oral|intravenous|iv|subcutaneous|sc|im|topical|inhaled|intranasal|intrathecal|tablets?|capsules?|injection|injectable|infusion|solution|suspension|cream|gel|ointment|spray|patch|eye drops?|drops|extended[- ]release|er|xr|sr|dose|low|high|daily|weekly)\b", re.I)
SALT = re.compile(r"\b(hydrochloride|hcl|sodium|potassium|calcium|magnesium|mesylate|maleate|tartrate|citrate|sulfate|sulphate|phosphate|acetate|besylate|succinate|fumarate|bromide|chloride|monohydrate|dihydrate)\b", re.I)
# A record whose own text says tablet/cream contradicts a biologic resolved from the same code
# (CTX001 oral tablet vs exa-cel; SD-101 allantoin cream vs nelitolimod): code collision.
SOLID_FORM = re.compile(r"\b(tablets?|capsules?|cream|ointment|lotion|topical gel|oral (solution|suspension)|mouthwash)\b", re.I)
ADJUVANT = re.compile(r"vaccin|adjuvant|Hiltonol|Alhydrogel", re.I)
GUARD = re.compile(r"\b(inhibitors?|antagonists?|blockers?|blockade|deficiency)\b", re.I)
SPLIT = re.compile(r"\s*(?:\+|/|,|;|\band\b|\bwith\b|\bplus\b|\bcombined with\b|\bfollowed by\b)\s*", re.I)


def load_taxonomy():
    t = yaml.safe_load((ROOT / "taxonomy" / "drug_types.yaml").read_text())
    comp = lambda rs: [re.compile(r, re.I) for r in rs or []]
    rules = [(k, comp(t["drug_types"][k].get("name")), comp(t["drug_types"][k].get("description")))
             for k in t["precedence"]]
    excl = comp(t["exclude"]["name"])
    nonspec = comp(t["exclude"]["nonspecific"])
    over = [(re.compile(o["pattern"], re.I), o["type"]) for o in t.get("overrides", [])]
    return t, rules, excl, nonspec, over


def mesh_candidates(name):
    base = re.sub(r"\(.*?\)|\[.*?\]|®|™", " ", name).strip()
    parts = [p for p in SPLIT.split(base) if p and p.strip()] or [base]
    for part in parts:
        c = [part, DOSE.sub("", part), FORM.sub(" ", DOSE.sub("", part))]
        c.append(SALT.sub(" ", c[-1]))
        words = c[-1].split()
        c += [" ".join(words[:2]), words[0]] if len(words) > 1 else []
        yield [re.sub(r"\s+", " ", x).strip(" -.").lower() for x in c]


CHEMBL_TYPE = {"Small molecule": "small_molecule", "Oligosaccharide": "small_molecule",
               "Antibody": "monoclonal_antibody", "Protein": "hormone_cytokine",
               "Enzyme": "enzyme_toxin", "Oligonucleotide": "other_oligo", "Cell": "other_cell"}


class Classifier:
    def __init__(self, chembl=None):
        self.t, self.rules, self.excl, self.nonspec, self.over = load_taxonomy()
        self.mesh = json.loads((CACHE / "mesh_index.json").read_text())
        self.fallback = [(f["prefix"], f["type"]) for f in self.t["mesh_fallback"]]
        self.rank = {k: i for i, k in enumerate(self.t["precedence"])}
        self.fam = {k: v["family"] for k, v in self.t["drug_types"].items()}
        # Specific vaccine platforms, used on the description when only the generic "vaccine" rule fired
        self.vaccine_rules = [(k, nr) for k, nr, _ in self.rules if self.fam[k] == "vaccines" and k != "vaccine_other"]
        path = CACHE / "chembl_codes.json"
        self.chembl = chembl if chembl is not None else (json.loads(path.read_text()) if path.exists() else {})

    def rules_only(self, names):
        for k, nr, _ in self.rules:
            if any(r.search(names) for r in nr):
                return k
        return None

    def by_name(self, names):
        # Overrides fix a known name clash; the rest of a combination name still counts
        # ("AK104 + nab-paclitaxel" is a bispecific trial, R-CHOP rule).
        for r, typ in self.over:
            m = r.search(names)
            if m:
                rest = self.rules_only(names[:m.start()] + " " + names[m.end():])
                if rest and self.rank[rest] < self.rank[typ]:
                    return rest, "name"
                return typ, "override"
        k = self.rules_only(names)
        return (k, "name") if k else (None, None)

    def by_mesh(self, name, other_names=()):
        """Each component of a combination name; highest-precedence type wins."""
        hits = []
        for cands in (list(mesh_candidates(name)) if name else []) + [[o.lower()] for o in other_names]:
            for c in cands:
                if c in self.mesh:
                    trees = self.mesh[c]
                    for pre, typ in self.fallback:
                        # "PARP inhibitor" is not an enzyme product; "IL-6 receptor" is a target
                        if typ == "enzyme_toxin" and GUARD.search(name or c):
                            continue
                        # MeSH files engineered antibodies (nanobodies, Fab', Fc fusions) under Immunoglobulins:
                        # only an uncoded, generic name ("immune globulin") is plasma-derived
                        if typ == "polyclonal_plasma" and code_of(name or c):
                            continue
                        # CpG / poly I:C named as a vaccine adjuvant
                        if typ == "other_oligo" and ADJUVANT.search(name or c):
                            continue
                        if any(tr.startswith(pre) for tr in trees):
                            if typ != "skip":
                                hits.append(typ)
                            break
                    break
        return (min(hits, key=self.rank.get), "mesh") if hits else (None, None)

    def by_code(self, name, desc):
        """ChEMBL code -> INN -> name rules (or MeSH). Returns (type, coarse, flag): type from the
        INN, else ChEMBL's coarse molecule type (used only after the MeSH passes)."""
        k = code_of(name)
        if not k:
            return None, None, None
        c = self.chembl.get(k)
        if not c or c["status"] != "resolved":
            return None, None, f"code_{c['status']}" if c else "code_not_checked"
        inn = c.get("pref_name")
        dt = (self.by_name(inn)[0] or self.by_mesh(inn)[0]) if inn else None
        coarse = None if dt else CHEMBL_TYPE.get(c.get("molecule_type"))
        if (dt or coarse) not in (None, "small_molecule") and SOLID_FORM.search(f"{name} {desc}"):
            return None, None, "code_form_conflict"
        if dt or coarse:
            return dt, coarse, None
        return None, None, "code_resolved_untyped"

    def __call__(self, iv):
        """Returns (drug_type, pass, flag)."""
        name = iv.get("name") or ""
        others = iv.get("otherNames") or []
        clean = re.sub(r"\s+", " ", re.sub(r"\(.*?\)|[®™]", " ", name)).strip().lower()
        if any(r.search(name) for r in self.excl):
            return "excluded", "exclude", None
        if any(r.search(clean) for r in self.nonspec):
            return "excluded", "nonspecific", None
        desc = iv.get("description") or ""
        code_dt, coarse, flag = self.by_code(name, desc)
        # The drug's own name decides first; "other names" are a fallback because
        # registrants sometimes list combination partners there (adagrasib -> "Pembrolizumab").
        dt, how = self.by_name(name)
        if dt and how == "override" and code_dt and self.rank[code_dt] < self.rank[dt]:
            return code_dt, "chembl", None
        if dt == "vaccine_other":
            text = f"{' | '.join(others)} | {desc}"
            for k2, nr in self.vaccine_rules:
                if any(r.search(text) for r in nr):
                    return k2, "description", None
            if code_dt and self.fam.get(code_dt) == "vaccines":
                return code_dt, "chembl", None
        if dt:
            return dt, how, None
        if code_dt:
            return code_dt, "chembl", None
        for step in (lambda: self.by_mesh(name),
                     lambda: self.by_name(" | ".join(others)) if others else (None, None),
                     lambda: self.by_mesh("", others) if others else (None, None)):
            dt, how = step()
            if dt:
                return dt, how, None
        # ChEMBL's coarse type is reliable for small molecules; for "Cell", "Protein" and the like the
        # description is more specific (BPX-501 "donor T cells" beats molecule_type Cell -> other_cell)
        if coarse == "small_molecule":
            return coarse, "chembl", None
        for k2, _, dr in self.rules:
            if any(r.search(desc) for r in dr):
                return k2, "description", flag and "code_via_description"
        if coarse:
            return coarse, "chembl", None
        return None, None, flag


def main():
    clf = Classifier()
    t, fam = clf.t, clf.fam
    therapeutic = {f for f, v in t["families"].items() if v.get("therapeutic", True)}
    src = sorted((ROOT / "data" / "raw" / "ctgov").glob("studies-*.jsonl"))[-1]

    iv_rows, trial_rows = [], []
    for line in src.open():
        s = json.loads(line)
        types, n_candidates = [], 0
        # One entry per drug per trial: merge repeats of the same name (uniqueness rule)
        merged = {}
        for iv in s["interventions"]:
            if iv.get("type") not in DRUG_TYPES:
                continue
            m = merged.setdefault(((iv.get("name") or "").strip().lower(), iv["type"]),
                                  {"type": iv["type"], "name": iv.get("name"), "otherNames": [], "description": ""})
            m["otherNames"] += [o for o in iv.get("otherNames") or [] if o not in m["otherNames"]]
            m["description"] = " ".join(filter(None, [m["description"], iv.get("description")]))
        for iv in merged.values():
            dt, how, flag = clf(iv)
            iv_rows.append({"nct": s["nct"], "iv_type": iv["type"], "name": iv.get("name"),
                            "drug_type": dt, "family": fam.get(dt), "pass": how, "flag": flag})
            if dt != "excluded":
                n_candidates += 1
            if dt and dt != "excluded":
                types.append(dt)
        fams = {fam[x] for x in types}
        trial_rows.append({
            "nct": s["nct"], "start": s["start"], "phases": "|".join(s["phases"]),
            "status": s["status"], "sponsor": s["sponsor"].get("name"), "sponsor_class": s["sponsor"].get("class"),
            "drug_types": "|".join(sorted(set(types))), "families": "|".join(sorted(fams)),
            "therapeutic": bool(fams & therapeutic), "has_candidate": n_candidates > 0,
        })

    iv = pd.DataFrame(iv_rows)
    tr = pd.DataFrame(trial_rows)
    CACHE.mkdir(parents=True, exist_ok=True)
    iv.to_parquet(CACHE / "interventions.parquet")
    tr.to_parquet(CACHE / "trials.parquet")

    # Flagged code names: unresolved in ChEMBL and unclassified, for later verification
    fl = iv[iv.flag.notna() & iv.drug_type.isna()].merge(tr[["nct", "sponsor", "sponsor_class"]], on="nct")
    fl["code"] = fl.name.map(code_of)
    (fl.groupby(["code", "flag"])
       .agg(example_name=("name", "first"), trials=("nct", "nunique"), sponsor=("sponsor", "first"),
            industry=("sponsor_class", lambda x: bool((x == "INDUSTRY").any())))
       .reset_index().sort_values("trials", ascending=False)
       .to_csv(CACHE / "flagged_codes.csv", index=False))

    cand = iv[iv.drug_type != "excluded"]
    tr_c = tr[tr.has_candidate]
    ind = tr_c.sponsor_class == "INDUSTRY"
    unclassified = cand[cand.drug_type.isna()]
    count = lambda col, rows: dict(Counter(x for v in rows[col] for x in v.split("|") if x).most_common())
    cov = {
        "source": src.name,
        "trials_in_scope": len(tr),
        "trials_with_candidate_intervention": int(len(tr_c)),
        "trials_classified": int((tr_c.drug_types != "").sum()),
        "trials_therapeutic": int(tr.therapeutic.sum()),
        "trial_coverage": round(float((tr_c.drug_types != "").mean()), 4),
        "industry_trial_coverage": round(float((tr_c[ind].drug_types != "").mean()), 4),
        "interventions": int(len(iv)),
        "interventions_excluded": iv[iv.drug_type == "excluded"]["pass"].value_counts().to_dict(),
        "intervention_coverage": round(float(cand.drug_type.notna().mean()), 4),
        "by_pass": cand["pass"].fillna("unclassified").value_counts().to_dict(),
        "flags": iv.flag.value_counts().to_dict(),
        "families_all": count("families", tr),
        "families_industry": count("families", tr[tr.sponsor_class == "INDUSTRY"]),
        "drug_types_all": count("drug_types", tr),
        "drug_types_industry": count("drug_types", tr[tr.sponsor_class == "INDUSTRY"]),
        "top_unclassified": unclassified.name.str.lower().str.strip().value_counts().head(150).to_dict(),
    }
    (CACHE / "coverage.json").write_text(json.dumps(cov, indent=1))
    print(json.dumps({k: v for k, v in cov.items() if k not in ("top_unclassified", "drug_types_all", "drug_types_industry")}, indent=1))


if __name__ == "__main__":
    main()
