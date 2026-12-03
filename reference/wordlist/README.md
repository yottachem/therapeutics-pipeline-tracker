# Pinned word list

`american-english` is the common-English word list the drug-name index is filtered against
(`transform/news.py`). A candidate name from the trials and approvals is thrown out when any
space or hyphen separated part of it is a word in this list, which is what keeps "factor x",
"treatment for" and "in vivo car-t therapy" out of the index.

| | |
|---|---|
| Source | Debian/Ubuntu package `wamerican` 2020.12.07-2 (noble/main), file `/usr/share/dict/american-english` |
| Upstream | SCOWL (Spell Checker Oriented Word Lists), Kevin Atkinson |
| Lines | 104,334 (102,173 words over 2 characters, the ones the filter uses) |
| md5 | `16de2454dee65e9ceed77f9c1cd8a15e` |
| License | `COPYRIGHT` in this folder, 245 lines of stacked permissive notices (SCOWL, Moby Words II in the public domain, WordNet/Princeton, Alan Beale's lists). Every one is notice retention, which is why that file travels with the list |

## Why it is in the repo

It used to be read from the host at `/usr/share/dict/words`, and the two hosts that build this
repo do not have the same list. This Mac has Webster's Second International from 1934 (235,976
lines); an Ubuntu runner has nothing until a package is installed. Measured on 2026-12-03, the
two lists build indexes that differ by about 11%: 27,034 names shared, 2,401 only from web2,
3,426 only from this list.

web2 is also the worse list for this job. It carries 1934 chemistry vocabulary (acetyl, cysteine,
maleate, methyl, hydrochloride, salicylate, alfa), so it discards real drug names such as
"acetyl cysteine" and "peginterferon alfa-2b"; and it carries almost no plurals, so it keeps
formulation noise such as "capecitabine tablets" and "zanaflex capsules" that this list removes.

Pinning it here means the index is the same on every host and in CI, and the build reads no file
outside the repo. `tests/test_refresh.py` holds that second part.

## Replacing it

Download the package and copy the file, do not edit it by hand:

```
apt-get download wamerican && dpkg-deb -x wamerican_*.deb x
cp x/usr/share/dict/american-english reference/wordlist/american-english
cp x/usr/share/doc/wamerican/copyright reference/wordlist/COPYRIGHT
```

Then rebuild the index (`rm data/cache/news_names.json && uv run python -m transform.news`) and
record what moved, because a different list is a different index.
