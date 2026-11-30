"""Page-split normalized text of a tests-layer source. PDFs: one entry per PDF page (pdftotext form
feeds); XML/HTML sources: a single entry (locators there are section titles)."""
from functools import lru_cache

from ingest.test_sources import OUT, normalize, pdf_raw


@lru_cache(maxsize=None)
def pages(sid):
    pdf = OUT / f"{sid}.pdf"
    if pdf.exists():
        return tuple(normalize(p) for p in pdf_raw(pdf).split("\f"))
    return ((OUT / f"{sid}.txt").read_text(),)
