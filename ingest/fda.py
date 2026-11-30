"""Download FDA approval sources to data/raw/fda/.

- Drugs@FDA data files (zip, weekly): NDAs and their original-approval submissions.
  https://www.fda.gov/drugs/drug-approvals-and-databases/drugsfda-data-files
- Purple Book monthly data download (CSV): every licensed biologic, CDER and CBER
  (therapeutic proteins, antibodies, biosimilars, vaccines, cell and gene therapies, blood
  products, allergenics). The file's second table is the full product list.
  https://purplebooksearch.fda.gov/downloads

Run: uv run python -m ingest.fda
"""
import re
from datetime import date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "fda"
DRUGSATFDA = "https://www.fda.gov/media/89850/download"
PURPLE_PAGE = "https://purplebooksearch.fda.gov/downloads"
HEADERS = {"User-Agent": "Mozilla/5.0 (therapeutics-pipeline-tracker data client)"}
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]


def latest_purple_book_url():
    html = requests.get(PURPLE_PAGE, headers=HEADERS, timeout=60).text
    links = set(re.findall(r'https://[^"]*PurpleBook/(\d{4})/purplebook-search-([A-Za-z]+)-data-download\.csv', html))
    year, month = max(links, key=lambda x: (int(x[0]), MONTHS.index(x[1].lower())))
    return (f"https://www.accessdata.fda.gov/drugsatfda_docs/PurpleBook/{year}/"
            f"purplebook-search-{month}-data-download.csv"), f"{year}-{MONTHS.index(month.lower()) + 1:02d}"


def fetch(url, path):
    r = requests.get(url, headers=HEADERS, timeout=300)
    r.raise_for_status()
    path.write_bytes(r.content)
    print(f"{path.name}: {len(r.content):,} bytes")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fetch(DRUGSATFDA, OUT / f"drugsatfda-{date.today()}.zip")
    url, month = latest_purple_book_url()
    fetch(url, OUT / f"purplebook-{month}.csv")


if __name__ == "__main__":
    main()
