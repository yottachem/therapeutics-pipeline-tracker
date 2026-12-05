# Company figures: build notes (2026-12-04)

A small gray figure after each lead sponsor in the "Most active lead sponsors" tables: market value for a listed
company, the parent's value (named) for a subsidiary, the latest SEC Form D amount for a US private company.
Sources on hover. Asked for 2026-12-04; design choices are Josh's (EA decision log, 2026-12-04): cite annual
reports for non-SEC listed companies, parent's figure labeled as the parent, muted suffix plus hover.

## How it works

| Piece | File |
|---|---|
| Registry | `reference/companies.yaml`: every sponsor group label, its status, symbols, cited counts and ownership |
| Fetch | `ingest/companies.py` -> `data/raw/companies/companies-YYYY-MM-DD.json` (newest carried in the snapshot) |
| Layer | `transform/companies.py`, called by `transform/panel.py`; each sponsor row gets `company` |
| Page | suffix in `site/templates/type.html.j2`, Methods "Company figures", status row, footer date |
| Tests | `tests/test_companies.py` |

1. Shares, SEC filers: company facts `dei:EntityCommonStockSharesOutstanding`. Company facts omit counts tagged by
   share class, so where they lag the newest 10-K/10-Q/20-F the count is read from that filing's XBRL instance
   (Regeneron, Bicycle, AstraZeneca, Novo Nordisk, Genmab, Takeda, Grifols, ProKidney, 4DMT). ADS/ADR lines,
   pre-funded warrants and preference shares are not added (Genmab and Takeda report ADSs on the cover too).
   A company whose classes trade separately maps class to listing in the registry (`classes`, Grifols A and B).
2. Shares, non-SEC listed: `shares:` in the registry, cited from the annual report or exchange filing with a
   verbatim quote; refresh yearly.
3. Prices: Yahoo chart endpoint, last daily close; GBp to GBP; FX from the same endpoint. Splits of the last two
   years come with the price; a split after the count's date is applied to the count and stated on hover.
4. Staleness: no figure when the price is over 31 days old or the count over 15 months old.
5. Form D: latest offering's amount sold, never a sum (ReCode filed 2022 $160M and 2023 $260M for overlapping
   rounds). CIK only when name and city match.

## Results (2026-12-04)

- 286 registry entries; 265 sponsor labels shown; 233 carry a figure or word, 123 a dollar figure.
  SEC: 71 share counts; 116/116 prices; 20 non-SEC counts cited from company or exchange filings.
- Precision: 37 values against an independent listing (12 US vs Nasdaq's quote page, 25 non-US vs
  companiesmarketcap.com): 34 within 3%, all US within 1%. Three high: Genmab +9.6% (20-F count as of
  2025-12-31), Zealand +7.3% and Sino Biopharm +5.1% (both on primary counts dated 2026-09-30 and 2026-11-30;
  the comparison site's count was not checked).
- Henlius and AIM Vaccine are priced on listed H shares only; their unlisted shares are not priced (stated on
  hover), so AIM Vaccine reads far below a whole-company value.

## Open

- No cited count yet: Bayer and ALK-Abello (sites refuse fetches), Scancell (only a redistributor's summary
  read), Medigen and Oneness (MOPS), GemVax, S.Biomedics, Pharmicell, GC Cell, Raphas (DART); Aspen (IPO, no
  cover-page count yet). Refresh cited counts yearly; Tasly and Biokin are dated 2025-12-31.
- Unsourced parent: Sunshine Guojian (only a 2020 release says "subsidiary of 3SBio").
- `check` entries (Apellis, Sinovac, NKGen, Barinthus, NEC Bio, InDex, Beijing Northland, Liaoning, CKD Bio).
- CI needs the `CONTACT_EMAIL` Actions secret; without it the fetch step fails and the last snapshot is kept.
