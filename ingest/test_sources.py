"""Download the tests-layer sources (reference/test_sources.yaml) and extract their text.

Writes data/raw/sources/<id>.pdf (or .html, or .xml for Europe PMC full text) and <id>.txt. The text is normalized (whitespace
collapsed, hyphenated line breaks joined, curly quotes straightened) so quotes in
taxonomy/test_needs.yaml can be checked with a plain substring match.
Skips files already downloaded unless --force; --text re-extracts text from cached downloads.

Run: uv run python -m ingest.test_sources [--force | --text]
"""
import re
import subprocess
import sys
import time
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "sources"
HEADERS = {"User-Agent": "Mozilla/5.0 (therapeutics-pipeline-tracker reference client)"}


def normalize(text):
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = text.replace("–", "-").replace("—", "-").replace("­", "").replace("ﬁ", "fi").replace("ﬂ", "fl")
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
    return re.sub(r"\s+", " ", text)


NUMBER_LINE = re.compile(r"(?m)^[ \t]*\d{1,4}[ \t]*$")


def pdf_raw(path):
    """Reading-order text (two-column papers come out in order). Lines holding only a number are
    dropped: draft FDA guidances number every line, and page numbers would otherwise split quotes."""
    raw = subprocess.run(["pdftotext", str(path), "-"], capture_output=True, text=True, check=True).stdout
    return NUMBER_LINE.sub("", raw)


def text_of(path):
    if path.suffix == ".pdf":
        return pdf_raw(path)
    html = path.read_text(errors="ignore")
    if path.suffix == ".xml":   # Europe PMC JATS: drop reference list and tables' markup, keep text
        html = re.sub(r"(?s)<ref-list.*?</ref-list>", " ", html)
    html = re.sub(r"(?s)<(script|style).*?</\1>", " ", html)
    return re.sub(r"<[^>]+>", " ", html)


def fetch(sid, src, force=False, retext=False):
    txt = OUT / f"{sid}.txt"
    if txt.exists() and not force:
        if retext:   # re-extract text from the cached download
            path = next(p for p in OUT.glob(f"{sid}.*") if p.suffix != ".txt")
            txt.write_text(normalize(text_of(path)))
            return "re-extracted"
        return "cached"
    for wait in (0, 10, 30, 60):   # EMA rate-limits (429)
        time.sleep(wait)
        r = requests.get(src["url"], headers=HEADERS, timeout=120)
        if r.status_code != 429:
            break
    r.raise_for_status()
    ext = "pdf" if r.content[:4] == b"%PDF" else "xml" if b"<article" in r.content[:2000] else "html"
    path = OUT / f"{sid}.{ext}"
    path.write_bytes(r.content)
    t = normalize(text_of(path))
    txt.write_text(t)
    return f"{path.suffix[1:]} {len(t):,} chars"


def main():
    force, retext = "--force" in sys.argv, "--text" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    srcs = yaml.safe_load((ROOT / "reference" / "test_sources.yaml").read_text())
    for sid, src in srcs.items():
        try:
            print(f"{sid:24} {fetch(sid, src, force, retext)}")
        except Exception as e:   # report and continue; the quote test fails for missing text
            print(f"{sid:24} FAILED {e}")


if __name__ == "__main__":
    main()
