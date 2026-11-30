"""Find candidate quotes in a downloaded source: python -m probe.find_quote <source_id> '<regex>' [max]
Prints the PDF page (1-based) and the sentence(s) around each match, normalized as the quote test sees them."""
import re
import sys

from ingest.test_sources import OUT, normalize
from transform.source_pages import pages

sid, pat = sys.argv[1], re.compile(sys.argv[2], re.I)
mx = int(sys.argv[3]) if len(sys.argv) > 3 else 8
n = 0
for i, p in enumerate(pages(sid), 1):
    for m in pat.finditer(p):
        a = max(p.rfind(". ", 0, m.start()) + 2, m.start() - 250)
        b = p.find(". ", m.end())
        b = len(p) if b < 0 else min(b + 1, m.end() + 300)
        print(f"[{i}] {p[a:b]}\n")
        n += 1
        if n >= mx:
            sys.exit()
