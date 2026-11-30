"""Lead-sponsor display: the registered ClinicalTrials.gov name stays visible, with the sponsor behind it.

Two separate jobs, both deliberately boring:

  simplify(name)  trims the legal-entity tail of a registered name ("Qilu Pharmaceutical Co., Ltd." ->
                  "Qilu Pharmaceutical"). Nothing else is rewritten, so the name a reader sees is still the
                  registered one.
  group(name)     returns the group a registered name rolls up to, from reference/sponsor_groups.yaml.
                  Unlisted names are their own group. A group only changes how rows are ranked and stacked:
                  every registered name is still printed with its own trial count (Josh, 2026-11-30).

Each group member carries its basis: own_name (the registered name is or contains the group's name),
stated (the registered name itself names the parent, e.g. "Kite, A Gilead Company"), or ownership (an
outside fact, which must carry a note, a source URL and a verbatim quote from that source).
"""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "reference" / "sponsor_groups.yaml"
BASES = ("own_name", "stated", "ownership")

# Legal-entity tails, longest first. Only a trailing run of these is trimmed.
TAIL = (r"Co\.?,?\s*Ltd\.?", r"Co\.?\s*Ltd\.?", r"Pty\s*Ltd\.?", r"Ltd\.?", r"LLC", r"L\.L\.C\.", r"Inc\.?",
        r"Incorporated", r"Corporation", r"Corp\.?", r"Limited(?:\s+Liability\s+Company)?", r"PLC", r"plc",
        r"A/S", r"AB", r"AG", r"SE", r"S\.A\.S\.?", r"SAS", r"S\.A\.", r"S\.p\.A\.", r"SpA", r"B\.V\.",
        r"N\.V\.", r"NV", r"GmbH", r"SRL", r"S\.r\.l\.", r"Sàrl", r"Sarl", r"K\.K\.", r"GK", r"ApS", r"Oy")
TAIL_RE = re.compile(r"(?:[,\s]+(?:" + "|".join(TAIL) + r"))+\s*$")


def simplify(name):
    """Registered name without its trailing legal-entity words. Never returns an empty string."""
    out = TAIL_RE.sub("", name.strip()).strip(" ,.")
    return out or name.strip()


def load():
    """{group key: {label, members: {registered name: member}}}, or {} when the file is absent."""
    return (yaml.safe_load(FILE.read_text()) or {}).get("groups", {}) if FILE.exists() else {}


def index(groups=None):
    """{registered name: (group key, label)} for every listed member."""
    out = {}
    for key, g in (groups if groups is not None else load()).items():
        for m in g["members"]:
            out[m["name"]] = (key, g["label"])
    return out


def group(name, idx):
    """(key, label) for a registered name: its group when listed, otherwise the simplified name itself."""
    if name in idx:
        return idx[name]
    s = simplify(name)
    return f"self:{s}", s
