# T01 source research: Union Small Cap Fund and Mahindra Manulife Small Cap Fund

Status: Research complete; connector implementation and validation are still T05/T06 work.  
Checked: 2026-12-24  
Scope: Official AMC sources only. Verification downloads were saved under the ignored `downloads/research/` folder and are not committed. No tracker row, canonical data, website data, or other tracked file was modified.

## Summary

| Scheme | Official scheme name in workbook | Launch month | 2026-08..2026-11 | Recommended approach | Blocker |
| --- | --- | --- | --- | --- | --- |
| Union Small Cap Fund | `UNION SMALL CAP FUND` | `2014-06` | 4/4 published and validated | Query Union's OData downloads API, match the scheme-specific monthly portfolio title, download the returned xlsx | None |
| Mahindra Manulife Small Cap Fund | `Mahindra Manulife Small Cap Fund` | `2022-12` | 4/4 published and validated | Call the AMC downloads API, decrypt its JSON payload, find the monthly combined workbook, then select the scheme's sheet inside it | None. Requires `cryptography` (already a project dependency for ITI); depends on an undocumented public frontend API and static frontend encryption constants |

Neither source needs a browser or a manual download. No scheme was marked `Done`.

## Union Small Cap Fund

### Identity and official sources

- Landing page: `https://www.unionmf.com/about-us/downloads`
- Scheme page: `https://www.unionmf.com/funddetail/union-small-cap-fund`
- Exact scheme name in the workbook title: `UNION SMALL CAP FUND`
- Scheme page title: `Union Small Cap Fund`
- Scheme page hidden identifiers (useful for diagnostics): scheme code `UKBCMF14-143G`, AMFI code `129647`
- Discovery API: `https://www.unionmf.com/api/downloads/documents`

The downloads page is an Angular page that uses the API above. Its monthly portfolio archive is under the `pf_disclosure` download group. The fund-detail page's featured latest-workbook link was older (September 2026) when checked, while the archive API already exposed November 2026. The connector should use the archive/API, not the featured link on the fund page.

### Availability and exact URLs

All four target months are published and were downloaded and opened successfully with `openpyxl` (`Microsoft Excel 2007+`, single-sheet xlsx).

| Month | API title | Folder ID | Bytes | SHA-256 |
| --- | --- | --- | ---: | --- |
| 2026-08 | `Monthly Portfolio Report Union Small Cap Fund 31-08-2026` | `e4709461-3dcd-4a47-8a23-605a090d1eef` | 98,967 | `56903455c77588e053c53c2234dad622153229e02b6213a67505b60e8ec53a9b` |
| 2026-09 | `Monthly Portfolio Report Union Small Cap Fund 30-09-2026` | `6c176971-0dee-4e0a-b355-f1ef43da3cb9` | 100,557 | `d36cb5f64b239bd88fa094c4ba78f77fb362b0285c9526ad462a34d9a12e4e81` |
| 2026-10 | `Monthly Portfolio Report Union Small Cap Fund 31-10-2026` | `044ae2e3-62d6-46df-b73c-958cdc61aecf` | 99,294 | `a71849536601372932ee32c9e65857c40852aadea2b0da8cf4a60271db93f8cc` |
| 2026-11 | `Monthly Portfolio Report Union Small Cap Fund 30-11-2026` | `c5a1a546-b5ef-48cb-a093-d85b1b8a4d09` | 98,943 | `c1e141a9bd1d32af449fdb2e4d856c010c81c5ec9784befda148175fc461cf3a` |

Exact download URLs as returned by the API:

```text
2026-08
https://www.unionmf.com/docs/default-source/funddetail-downloads/fund-portfolio/august-2026/monthly-portfolio-report-union-small-cap-fund-31-08-2026.xlsx?sfvrsn=6ca4e258_3

2026-09
https://www.unionmf.com/docs/default-source/funddetail-downloads/fund-portfolio/september-2026/monthly-portfolio-report-union-small-cap-fund-30-09-2026.xlsx?sfvrsn=92767ee7_3

2026-10
https://www.unionmf.com/docs/default-source/funddetail-downloads/fund-portfolio/october-2026/monthly-portfolio-report-union-small-cap-fund-31-10-2026.xlsx?sfvrsn=3ddd550c_3

2026-11
https://www.unionmf.com/docs/default-source/funddetail-downloads/fund-portfolio/november-2026/monthly-portfolio-report-union-small-cap-fund-30-11-2026.xlsx?sfvrsn=8596941e_3
```

The same four URLs also returned HTTP 200 without the `?sfvrsn=...` suffix when tested. That is a fallback pattern only: missing Union documents return HTTP 500 with an HTML error page, not a clean 404. Use catalogue discovery to decide availability rather than probing predicted URLs.

### Recommended discovery and connector

1. Query the OData endpoint:
   `GET https://www.unionmf.com/api/downloads/documents?$filter=contains(Title,'Monthly Portfolio Report Union Small Cap Fund')`
   (URL-encode the query). This returned 55 rows on 2026-12-24, including exactly one current-format row for each target month.
2. Parse the title/date from `Title` (for example `30-11-2026`) and require an `.xlsx` `Url`. For detailed date matching, parse the title's day-month-year explicitly; `Yearfilter` is a UTC publication timestamp that often lands on the previous day because it represents IST midnight (`2026-11-29T18:30:00Z` for 30 November 2026). Historical 2022-10 and 2022-11 each had two catalogue rows; target 2026 months were unique. If a duplicate ever appears, prefer the `/funddetail-downloads/fund-portfolio/` path or raise a source error.
3. Prepend `https://www.unionmf.com` to the returned relative `Url`. Keep the full returned URL, including `sfvrsn`, as provenance; the version suffix can change when the AMC republishes a file.
4. Download with GET, validate the xlsx bytes before saving, and preserve the original file unchanged under `downloads/YYYY-MM/union/`.

Fallback folder-filter query, if title search changes:

```text
https://www.unionmf.com/api/downloads/documents?$filter=FolderId eq <folder-id>&$orderby=Ordinal
```

Use the folder IDs in the availability table. The page's `pf_disclosure` list contains those monthly folder IDs. `$filter=contains(Title,'Monthly Portfolio Report Union Small Cap Fund')` is less coupled to the page markup; note that `substringof(...)` returned HTTP 500, so use `contains` if an OData filter is needed.

Status rules:

- API succeeds and catalogue is healthy, but no monthly row matches the requested scheme/month: `not_published`.
- API error, malformed JSON, download non-2xx, non-xlsx data, or workbook structure/scheme mismatch: `source_error`.
- An HTTP 500 from a guessed direct URL is not evidence of `not_published`.

### Workbook format and parsing

- Single sheet: `Small Cap`.
- Workbook layout observed in all four files (A1:AZ215 for 2026-11; max column may report 256 because of formatting, but data columns end at I):
  - Row 7, column C: `MONTHLY PORTFOLIO STATEMENT OF UNION SMALL CAP FUND AS ON NOVEMBER 30, 2026` (month changes by file).
  - Row 9 headers: C `Name of the Instrument`, D `ISIN`, E `Rating / Industry`, F `Quantity`, G `Market value\n(Rs. in Lakhs)`, H `% to NAV`, I `YTM %`.
  - Row 10: second header/blank line.
  - Row 11: `EQUITY & EQUITY RELATED`.
  - Row 12: `a) Listed/awaiting listing on Stock Exchanges`.
  - Listed equity holdings start at row 13. The first `Total` row after the listed holdings varies by month (rows 92, 97, 94, 90 for 2026-08..2026-11). Stop at that total rather than hard-coding an end row.
  - Below it are unlisted/foreign/REIT sections, debt, money market, TREPS/others, cash/receivables, and `GRAND TOTAL (AUM)` around row 140. Do not treat those non-equity rows as equity holdings.
- Column B is an AMC instrument code (for example `100332`), useful as auxiliary data; A is blank in the observed rows.
- Sample holding, 2026-11 row 13: `Navin Fluorine International Ltd.`, ISIN `INE048G01026`, industry `Chemicals & Petrochemicals`, quantity `120777`, market value `12549.33` lakh, `% to NAV` `4.33`.
- Same first row in the earlier files: ISIN `INE048G01026`, quantity `112777` (2026-08), `112777` (2026-09), `118777` (2026-10), `120777` (2026-11), confirming stable structure.
- Locate the sheet/title dynamically by the expected scheme name and month, verify the expected headers and equity markers, and raise a source error if they move.

### Launch month and evidence

- Launch month: `2014-06`.
- Official evidence: Union Small Cap Fund presentation, page 15, `Date Of Inception: 10th June 2014`:
  `https://www.unionmf.com/docs/default-source/funddetail-downloads/presentation/union-small-cap-fund.pdf`
- The scheme is an established scheme, so the 2026-08..2026-11 coverage start is not its launch month.

### Union blockers and risks

- No source blocker for T05.
- Main implementation risks are OData filter behavior and republished file version suffixes. Discovery must come from the catalogue, not guessed URLs or the fund page's featured link.
- Workbook layout is straightforward but month-specific row counts must not be hard-coded.

## Mahindra Manulife Small Cap Fund

### Identity and official sources

- Landing page: `https://www.mahindramanulife.com/downloads`
- Official SID PDF: `https://mahindramanulife.com/uploads/download/a3c08f0d-5fde-4839-9103-3a70f4c7476f.pdf` (title: `Mahindra Manulife Small Cap Fund SID`)
- Exact scheme name in the workbook: `Mahindra Manulife Small Cap Fund`
- Official one-pager checked for allotment date: `https://www.mahindramanulife.com/digital-one-pager/November-2026/Innerpages/SmallCap-Fund/index.html`
- Discovery API: `https://investorapi.mahindramanulife.com/api/v1/web/preLogin/downloads`

The downloads page is a React SPA. Its frontend bundle calls the API above to fetch the complete downloads tree. The response is encrypted; the connector must decrypt it, but needs no browser.

### Availability and exact URLs

All four target months are present in the `2026` folder of `MANDATORY DISCLOSURES > Portfolio Disclosure > Monthly Portfolio Disclosure` and were downloaded and opened with `openpyxl` (`Microsoft Excel 2007+`).

| Month | API title | Bytes | SHA-256 |
| --- | --- | ---: | --- |
| 2026-08 | `Monthly Portfolio Disclosure - August, 2026` | 1,744,945 | `f9bf49b225eb3eafdec0e38081777c7e0d024bf6872d114369b12a62517572f7` |
| 2026-09 | `Monthly Portfolio Disclosure - September, 2026` | 1,744,396 | `0d299a11960daad0b53555be3be21646d2d476c14a5b32cb6d8afed888c8f017` |
| 2026-10 | `Monthly Portfolio Disclosure - October, 2026` | 1,596,125 | `c21b7b8cc132fd43d61f4ef37b0f65b7e2f082c6f680a665a5080d05efe084da` |
| 2026-11 | `Monthly Portfolio Disclosure - November, 2026` | 1,593,482 | `f97e18a8e11d5a2ed01dd5e8addfbb66fafa2985435a968b60512f0dbbed5820` |

Exact `fileUrl` values returned by the API:

```text
2026-08
https://mahindramanulife.com/uploads/download/ec5032da-3319-40f3-8e54-770bebae0ff1.xlsx

2026-09
https://mahindramanulife.com/uploads/download/f8b7dba2-32b7-4188-99a7-8764ac6e15ac.xlsx

2026-10
https://mahindramanulife.com/uploads/download/74690f29-5b55-4a21-80c6-5838d2452a39.xlsx

2026-11
https://mahindramanulife.com/uploads/download/fda98b5f-7d02-448a-9147-e16afb9dafeb.xlsx
```

These filenames are generic monthly disclosure UUIDs, not scheme-specific names. The API returns no-`www` URLs for these four months (some earlier 2026 months use `www`), and both hosts served the xlsx on GET when tested. Use the returned `fileUrl` verbatim. Use GET, not HEAD: HEAD requests returned an HTML SPA fallback rather than the workbook in testing, so validate the actual GET body as an xlsx.

### Recommended discovery and connector

1. Request:
   `GET https://investorapi.mahindramanulife.com/api/v1/web/preLogin/downloads`
   with headers `Accept: application/json`, `platform: web`, a normal browser `User-Agent`, and preferably `Origin: https://www.mahindramanulife.com` and `Referer: https://www.mahindramanulife.com/downloads`. The first three headers worked in testing.
2. The HTTP body is JSON of the form `{"payload": "<base64 ciphertext>"}`. Decode the base64 payload, decrypt with AES-256-CBC, PKCS7-unpad, then parse the UTF-8 JSON.
   - Key (32 bytes): `mahindra2024mahindra2024mahindra`
   - IV (16 bytes): `hasnainsheikh202`
   - Reuse the same `cryptography` dependency and decrypt pattern already used by the existing ITI adapter in `download_monthly_portfolios.py`.
3. Decrypted JSON has top-level keys `status` (observed `1`), `message`, `correlationId`, and `data`. `data` is the list of top-level download categories.
4. Walk the category tree to `MANDATORY DISCLOSURES` -> `Portfolio Disclosure` -> `Monthly Portfolio Disclosure` (category ID `52` observed) -> year `2026` (category ID `1660` observed). File entries have `title`, `fileUrl`, `status`, and `downloadId`; target entries currently have `status: 1`.
5. Match the month by title, for example `Monthly Portfolio Disclosure - November, 2026`. Download `fileUrl` with GET and preserve the unchanged workbook under `downloads/YYYY-MM/mahindra/`.
6. The file is a combined workbook containing all Mahindra Manulife schemes, not just Small Cap. One monthly download supplies the scheme sheet.

Status rules:

- API succeeds and decrypts, the disclosure category tree is healthy, but no matching monthly file/title exists for the requested year/month: `not_published`.
- API unreachable, missing required header/shape, decryption or JSON parse failure, missing expected category because the API structure changed, missing/empty `fileUrl`, download failure, non-xlsx body, or missing/misplaced Small Cap sheet: `source_error`. A missing category tree is not proof that the month is unpublished.
- If an entry exists but its file is unavailable, report `source_error`, not zero holdings or `not_published`.

### Workbook format and parsing

- All four files are real xlsx workbooks with 27 sheets: `MMF01`..`MMF05`, `MMF07`..`MMF28` (no `MMF06`). Sheet names are fund codes and could reorder or be renamed.
- In all four target months, Small Cap is sheet `MMF21`. Do not rely on that code alone: locate the sheet whose row 3, column B equals `Mahindra Manulife Small Cap Fund`.
- Layout in the four files:
  - Row 1: B1 `MAHINDRA MANULIFE MUTUAL FUND` (A1 `MMF21` in the current sheet).
  - Row 2: B2 `Monthly Portfolio Statement as on November 30, 2026` (month changes).
  - Row 3: B3 exact scheme name `Mahindra Manulife Small Cap Fund`.
  - Row 4: B4 scheme description (`AN OPEN ENDED EQUITY SCHEME PREDOMINANTLY INVESTING IN SMALL CAP STOCKS`).
  - Row 6 headers: B `Name of the Instrument`, C `ISIN`, D `Industry* / Rating`, E `Quantity`, F `Market/Fair Value (Rs. in Lakhs)`, G `% to Net Assets`, H `Yield to Maturity`.
  - Row 7: `Equity & Equity related`.
  - Row 8: `(a) Listed / awaiting listing on Stock Exchanges`.
  - Listed equity holdings start at row 9. The first `Sub Total` row after them varies by month (rows 90, 94, 93, 91 for 2026-08..2026-11). Stop there and do not include later sections.
  - After the equity subtotal are `(b) Unlisted`, further `Total` rows, money market/TREPS, margin, receivables, and grand total. Some later rows have no ISIN (for example TREPS), reinforcing that parsing must stay inside the listed-equity section.
- Column A contains the AMC's short code for each equity holding (for example `DIVI02`), useful as auxiliary data; H is empty (`None`) for equity rows.
- Sample holding, 2026-11 `MMF21` row 9: `Divi's Laboratories Limited`, ISIN `INE361B01024`, industry `Pharmaceuticals & Biotechnology`, quantity `251220`, market/fair value `30544.58` lakh, `% to Net Assets` `5.43`.
- Also 2026-11 row 10: `Multi Commodity Exchange of India Limited`, ISIN `INE745G01043`, industry `Capital Markets`, quantity `552570`, value `22659.24`, `% to Net Assets` `4.03`.
- The first row changes across months: 2026-08 and 2026-09 start with `Multi Commodity Exchange of India Limited` (`INE745G01043`, quantities `925300` and `751300`); 2026-10 and 2026-11 start with `Divi's Laboratories Limited` (`INE361B01024`, quantities `262500` and `251220`). This is expected market movement, not a layout change.

### Launch month and evidence

- Launch month: `2022-12`.
- Official evidence:
  - SID page 19: `date of allotment (December 12, 2022)`.
  - Official November 2026 one-pager: `Date of allotment: December 12, 2022`, and `Inception/Allotment date: 12-Dec-22`.
- This is an established scheme; the 2026-08..2026-11 coverage window is not its launch month.

### Mahindra blockers and risks

- No hard source blocker for T06. The incremental dependency is already present for ITI: `cryptography>=46,<51` in `requirements.txt`.
- The API is an undocumented frontend API, and the AES key/IV are static constants found in the frontend bundle. A frontend change could break decryption; treat that as a visible `source_error` and never fall back to manual or unofficial data.
- The combined workbook depends on a scheme sheet finding by row 3 name; future sheet renames/reordering are expected to be handled by scanning, and missing scheme name should fail visibly.
- Do not use HEAD or response Content-Type alone for validation; validate the downloaded xlsx bytes and parsed structure.

## Verification completed for both AMCs

- Resolved and downloaded all four target months for each AMC (eight files total), not only one month.
- Verified each file is a real Office Open XML workbook (`Microsoft Excel 2007+`, `PK\x03\x04`), opened each with `openpyxl`, checked scheme/month titles, headers, equity section markers, and sample ISIN/quantity rows.
- SHA-256 values above were calculated from the exact downloaded bytes.
- No tracked files were changed by the verification downloads; `downloads/` is gitignored. The only deliverable change from this research is this plan file. T05/T06 implementation, normalization, tracker status updates, staged website checks, and release remain future tasks.
