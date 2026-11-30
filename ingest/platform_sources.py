"""Download the platforms-layer sources (reference/platform_sources.yaml) and extract their text.

Same handling as ingest.test_sources (normalized text, so quotes in taxonomy/test_platforms.yaml can be checked
with a plain substring match), written to data/raw/platform_sources/<id>.<ext> and <id>.txt.
PMC articles are fetched as Europe PMC full-text XML (pmcid: in the source entry); the page link stays the article.

Run: uv run python -m ingest.platform_sources [--force]
"""
import sys
import time

import requests
import yaml

from ingest.test_sources import HEADERS, ROOT, normalize, text_of

OUT = ROOT / "data" / "raw" / "platform_sources"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/{}/fullTextXML"
BROWSER = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
                         "Version/18.0 Safari/605.1.15 (research script)"}


def fetch(sid, src, force=False):
    txt = OUT / f"{sid}.txt"
    if txt.exists() and not force:
        return "cached"
    url = EPMC.format(src["pmcid"]) if src.get("pmcid") else src.get("fetch_url") or src["url"]
    r = None
    for h in (HEADERS, BROWSER):  # some vendor sites refuse a bare client name
        r = requests.get(url, headers=h, timeout=120)
        if r.status_code == 429:
            time.sleep(20)
            r = requests.get(url, headers=h, timeout=120)
        if r.ok:
            break
    r.raise_for_status()
    ext = "pdf" if r.content[:4] == b"%PDF" else "xml" if b"<article" in r.content[:3000] else "html"
    path = OUT / f"{sid}.{ext}"
    path.write_bytes(r.content)
    t = normalize(text_of(path))
    txt.write_text(t)
    return f"{ext} {len(t):,} chars"


def main():
    force = "--force" in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    OUT.mkdir(parents=True, exist_ok=True)
    srcs = yaml.safe_load((ROOT / "reference" / "platform_sources.yaml").read_text()) or {}
    for sid, src in srcs.items():
        if only and sid not in only:
            continue
        try:
            print(f"{sid:28} {fetch(sid, src, force)}")
        except Exception as e:  # report and continue; the quote test fails for missing text
            print(f"{sid:28} FAILED {e}")


if __name__ == "__main__":
    main()
