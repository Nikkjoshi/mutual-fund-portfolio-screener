# PGIM, Bandhan, and Mahindra disclosure implementation

Verified 2026-12-24. Scope: August–November 2026; no production or canonical-data changes.

## PGIM — public catalogue implemented, four months verified

- Official source page: https://www.pgimindia.com/mutual-funds/disclosures/Portfolios/Monthly-Portfolio
- GET section directory: https://www.pgimindia.com/api/v1/brochure/disclosure/section
- Select header `Portfolios` / section `Monthly Portfolio` dynamically. Current IDs are `2` / `SECTION_747960037`.
- POST ordinary plaintext JSON to https://www.pgimindia.com/api/v1/brochure/published/disclosure with `headerId`, `sectionId`, `source: "W"`, `branchCode: null`.
- Response `data[].content[]` holds `title`, `year`, `month`, `displayStatus`, and `pdfPath`. Select exact scheme-prefix and requested month/year; reject conflicting titles, duplicate different URLs, malformed content, and nonofficial/non-Excel URLs.
- Scheme workbook: sheet `Small Cap`, title in B1, statement date in the first 20 rows, instrument/name B, ISIN C, industry D, quantity E, market value F, `% to Net Assets` G.
- Both PGIM and Mahindra store percentage points: PGIM November first equity row has `3.31` for 3.31%; multiply by 0.01 if normalized storage is fractional.
- Launch: July 29, 2021, for both plans, per official [October 2026 factsheet, page 20](https://www.pgimindia.com/api/v1/brochure/about-us/image/Factsheet-October2026.pdf#page=20).
- The catalogue is AMC-wide and can be reused for large-cap, mid-cap, debt, and other schemes by changing the scheme selector; do not guess filename dates.

All four source URLs below were returned by the catalogue and publicly downloaded, with correct workbook title and statement month:

| Month | Public official URL | Bytes | SHA-256 |
|---|---|---:|---|
| 2026-08 | https://www.pgimindia.com/api/v1/brochure/about-us/image/PGIM%20INDIA%20SMALL%20CAP%20FUND%20Aug%202026.xlsx | 87285 | befe6f20eb1b93069bee32316b7b46cef5ab2e03f1076380d026ee9272646174 |
| 2026-09 | https://www.pgimindia.com/api/v1/brochure/about-us/image/PGIM%20INDIA%20SMALL%20CAP%20FUND%20Sep%202026.xlsx | 87350 | 31042f08c43c69b99a15a279e5812408f4822d182c0cf6e336000ffe1fbf01f0 |
| 2026-10 | https://www.pgimindia.com/api/v1/brochure/about-us/image/PGIM%20INDIA%20SMALL%20CAP%20FUND%20Oct%202026.xlsx | 192041 | 9a2c1f498f12cdcaeabbbb519961bb09b1b1ea6c3b6711df2f845690b380dfd5 |
| 2026-11 | https://www.pgimindia.com/api/v1/brochure/about-us/image/PGIM%20INDIA%20SMALL%20CAP%20FUND%20Nov%202026.xlsx | 87105 | 06cb59bc72e09ad8554cb0e984df81617d6cd6f9faa2b789163e0984f0410300 |

## Mahindra — bounded public URL catalogue implemented, four months verified

- Official source: https://www.mahindramanulife.com/downloads (`#mandatory-disclosures` section).
- Current server HTML and Small Cap scheme-page HTML expose no ordinary workbook anchors. Automatic catalogue discovery remains unverified; protected discovery was not used.
- Four previously recorded official URLs supplied by the integration agent were independently downloaded via public GET and checked for exact sheet `MMF21`, B3 `Mahindra Manulife Small Cap Fund`, and B2 statement month-end.
- Adapter exposes `discovery_mode=verified_public_url_catalogue`, `supported_months`, and `limitation`. Requests outside the four verified months fail visibly with `SourceError`; no extrapolation to unpublished/future files.
- These are all-scheme workbooks, reusable for other schemes by verified sheet/title selection.
- Columns: name B, ISIN C, industry/rating D, quantity E, value in lakhs F, percentage points G. November Divi's has 251220 shares and 5.43%, agreeing with the official [November factsheet](https://www.mahindramanulife.com/digital-factsheet/November-2026/Equity-funds/Small-Cap-Fund.html).

| Month | Public official URL | Bytes | SHA-256 |
|---|---|---:|---|
| 2026-08 | https://mahindramanulife.com/uploads/download/ec5032da-3319-40f3-8e54-770bebae0ff1.xlsx | 1744945 | f9bf49b225eb3eafdec0e38081777c7e0d024bf6872d114369b12a62517572f7 |
| 2026-09 | https://mahindramanulife.com/uploads/download/f8b7dba2-32b7-4188-99a7-8764ac6e15ac.xlsx | 1744396 | 0d299a11960daad0b53555be3be21646d2d476c14a5b32cb6d8afed888c8f017 |
| 2026-10 | https://mahindramanulife.com/uploads/download/74690f29-5b55-4a21-80c6-5838d2452a39.xlsx | 1596125 | c21b7b8cc132fd43d61f4ef37b0f65b7e2f082c6f680a665a5080d05efe084da |
| 2026-11 | https://mahindramanulife.com/uploads/download/fda98b5f-7d02-448a-9147-e16afb9dafeb.xlsx | 1593482 | f97e18a8e11d5a2ed01dd5e8addfbb66fafa2985435a968b60512f0dbbed5820 |

## Bandhan — blocked, preserve existing files

- Public listing: https://bandhanmutual.com/downloads/portfolio-summary/monthly
- Dated CMS post pattern: `https://cmsnew.bandhanmutual.com/monthly-and-half-yearly-bandhan-small-cap-fund-{last_day}-{month_name_lower}-{year}/`.
- Live November post currently returns HTTP 403. Its ordinary listing is a JavaScript shell. The replacement adapter uses only ordinary official workbook anchors on a verified dated post; missing/malformed pages and linkless dated posts remain visible `SourceError`. A genuine post 404 is `NotPublished`.
- Existing August–November workbooks remain intact in `downloads/bandhan/`, but their repeatable public download provenance was not independently established here. They must not silently become evidence that automated acquisition is complete.
- Required next input: a normal official browser download/public workbook URL with source-page provenance, or an authorized connected file-library source. No encrypted-service reconstruction, key/IV extraction, decryption, or unofficial substitutions were attempted.

## Integration contract and verification

- New module: `download_pgim_bandhan_mahindra_portfolios.py`; `build_adapters(base)` returns `pgim`, replacement `bandhan`, `mahindra` Adapter instances; it has no top-level downloader import.
- Seven focused fake-HTTP tests cover exact selection, absent month, broken schema, wrong date, nonofficial URL, duplicate ambiguity, Bandhan no-link/404/403 behavior, and Mahindra bounded coverage.
- `python3.12 -m unittest discover -s tests -p test_pgim_bandhan_mahindra_portfolios.py` passes.
- All eight feasible downloads were live-resolved through the implemented adapters; workbook headers and dates inspected, hashes recorded above.
- Integration agent owns manifest registration, shared source registry, scheme parser registration, staged datasets, and canonical/publication approval. Bandhan must remain outside required supported coverage until its acquisition blocker is resolved.
