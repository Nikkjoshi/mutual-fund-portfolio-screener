# PGIM, Bandhan, and Mahindra disclosure implementation

Last updated: 2026-12-25. Scope: August–November 2026. Research started
2026-12-24; implementation status below reflects the integration branch.

## PGIM — public catalogue implemented, four months verified

- Official source page: https://www.pgimindia.com/mutual-funds/disclosures/Portfolios/Monthly-Portfolio
- GET section directory: https://www.pgimindia.com/api/v1/brochure/disclosure/section
- Select header `Portfolios` / section `Monthly Portfolio` dynamically. Current IDs are `2` / `SECTION_747960037`.
- POST ordinary plaintext JSON to https://www.pgimindia.com/api/v1/brochure/published/disclosure with `headerId`, `sectionId`, `source: "W"`, `branchCode: null`.
- Response `data[].content[]` holds `title`, `year`, `month`, `displayStatus`, and `pdfPath`. Select exact scheme-prefix and requested month/year; reject conflicting titles, duplicate different URLs, malformed content, and nonofficial/non-Excel URLs.
- Scheme workbook: sheet `Small Cap`, title in B1, statement date in the first 20 rows, instrument/name B, ISIN C, industry D, quantity E, market value F, `% to Net Assets` G.
- Both PGIM and Mahindra store percentage points: PGIM November first equity row has `3.31` for 3.31%; multiply by 0.01 when normalized storage is fractional.
- Launch: July 29, 2021, for both plans, per official [October 2026 factsheet, page 20](https://www.pgimindia.com/api/v1/brochure/about-us/image/Factsheet-October2026.pdf#page=20).
- The catalogue is AMC-wide and can be reused for large-cap, mid-cap, debt, and other schemes by changing the scheme selector; do not guess filename dates.

All four source URLs below were returned by the catalogue and publicly downloaded, with correct workbook title and statement month:

| Month | Public official URL | Bytes | SHA-256 |
|---|---|---:|---|
| 2026-08 | https://www.pgimindia.com/api/v1/brochure/about-us/image/PGIM%20INDIA%20SMALL%20CAP%20FUND%20Aug%202026.xlsx | 87285 | befe6f20eb1b93069bee32316b7b46cef5ab2e03f1076380d026ee9272646174 |
| 2026-09 | https://www.pgimindia.com/api/v1/brochure/about-us/image/PGIM%20INDIA%20SMALL%20CAP%20FUND%20Sep%202026.xlsx | 87350 | 31042f08c43c69b99a15a279e5812408f4822d182c0cf6e336000ffe1fbf01f0 |
| 2026-10 | https://www.pgimindia.com/api/v1/brochure/about-us/image/PGIM%20INDIA%20SMALL%20CAP%20FUND%20Oct%202026.xlsx | 192041 | 9a2c1f498f12cdcaeabbbb519961bb09b1b1ea6c3b6711df2f845690b380dfd5 |
| 2026-11 | https://www.pgimindia.com/api/v1/brochure/about-us/image/PGIM%20INDIA%20SMALL%20CAP%20FUND%20Nov%202026.xlsx | 87105 | 06cb59bc72e09ad8554cb0e984df81617d6cd6f9faa2b789163e0984f0410300 |

## Mahindra — official recurring downloads API implemented, four months verified

- Official source: https://www.mahindramanulife.com/downloads (`#mandatory-disclosures` section).
- Discovery endpoint: https://investorapi.mahindramanulife.com/api/v1/web/preLogin/downloads
- The response is encrypted JSON (`{"payload": "<base64 ciphertext>"}`). The adapter decrypts the base64 AES-256-CBC payload with the public frontend constants, parses the category tree, follows `MANDATORY DISCLOSURES > Portfolio Disclosure > Monthly Portfolio Disclosure`, and matches the exact month-labelled title such as `Monthly Portfolio Disclosure - November, 2026`.
- The official `fileUrl` is downloaded with GET and preserved unchanged under `downloads/YYYY-MM/mahindra/`. The combined workbook is identified by title and sheet rather than by a fixed filename: the Small Cap sheet is `MMF21`, with B3 equal to `Mahindra Manulife Small Cap Fund` and B2 equal to the statement month-end.
- The adapter fails visibly as `SourceError` if the API, decryption, category tree, workbook URL, or sheet/title checks change. A healthy catalogue with no matching month is `NotPublished`.
- This replaces the earlier bounded four-URL catalogue approach; discovery now works for recurring months without hard-coded UUID file URLs.
- Columns: name B, ISIN C, industry/rating D, quantity E, value in lakhs F, percentage points G. November Divi's has 251220 shares and 5.43%, agreeing with the official [November factsheet](https://www.mahindramanulife.com/digital-factsheet/November-2026/Equity-funds/Small-Cap-Fund.html).

| Month | Public official URL resolved by API | Bytes | SHA-256 |
|---|---|---:|---|
| 2026-08 | https://mahindramanulife.com/uploads/download/ec5032da-3319-40f3-8e54-770bebae0ff1.xlsx | 1744945 | f9bf49b225eb3eafdec0e38081777c7e0d024bf6872d114369b12a62517572f7 |
| 2026-09 | https://mahindramanulife.com/uploads/download/f8b7dba2-32b7-4188-99a7-8764ac6e15ac.xlsx | 1744396 | 0d299a11960daad0b53555be3be21646d2d476c14a5b32cb6d8afed888c8f017 |
| 2026-10 | https://mahindramanulife.com/uploads/download/74690f29-5b55-4a21-80c6-5838d2452a39.xlsx | 1596125 | c21b7b8cc132fd43d61f4ef37b0f65b7e2f082c6f680a665a5080d05efe084da |
| 2026-11 | https://mahindramanulife.com/uploads/download/fda98b5f-7d02-448a-9147-e16afb9dafeb.xlsx | 1593482 | f97e18a8e11d5a2ed01dd5e8addfbb66fafa2985435a968b60512f0dbbed5820 |

## Bandhan — blocked and deferred (T09)

- Public listing: https://bandhanmutual.com/downloads/portfolio-summary/monthly
- Dated CMS post pattern: `https://cmsnew.bandhanmutual.com/monthly-and-half-yearly-bandhan-small-cap-fund-{last_day}-{month_name_lower}-{year}/`.
- Fresh check on 2026-12-25 for 2026-08 through 2026-11: all four dated posts returned HTTP 200 with the expected dated title, but exposed no public `.xls`/`.xlsx` anchors. The encrypted JavaScript attachment service remains unresolved after two attempts.
- The adapter therefore reports `source_error` for a linkless or unverifiable dated post, which is the intended visible failure. A genuine post 404 is `NotPublished`.
- Existing files under ignored `downloads/bandhan/` are preserved, but they are not treated as repeatable public-download provenance and Bandhan remains excluded from supported datasets.
- Decision: keep Bandhan out of required supported coverage and tracker status `Blocked` until a normal public workbook anchor with source-page provenance (or an authorized connected file-library source) is reliably available. Do not use encrypted-service reconstruction, manual/unofficial substitutes, or another scheme's workbook.
- See `docs/decisions/2026-12-25-defer-bandhan-small-cap.md`.

## Implementation and verification record

- Adapter module: `download_pgim_bandhan_mahindra_portfolios.py`; `build_adapters(base)` returns `pgim`, `bandhan`, and `mahindra` adapters.
- Focused tests: `tests/test_pgim_bandhan_mahindra_portfolios.py` covers exact selection, absent month, broken schema, wrong date, nonofficial URL, duplicate ambiguity, Bandhan linkless/404 handling, and Mahindra API/decryption/category/title selection.
- All four PGIM and all four Mahindra files were resolved through the implemented adapters, downloaded unchanged under `downloads/2026-08..2026-11/{pgim,mahindra}/`, and reconciled against raw workbook rows.
- `data/amc_disclosure_sources.json` records the official entry points and recurring discovery methods.
- Integration owner completed canonical dataset refresh and staged UI publication on `feat/add-small-cap-schemes`; production release remains a separate approval gate.
