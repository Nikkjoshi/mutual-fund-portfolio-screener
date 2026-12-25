# T01 source map — Aditya Birla Sun Life Small Cap Fund and DSP Small Cap Fund

Status: Research complete for T01 packet (not an implementation; no scheme marked `Done`)  
Research date: 2026-12-24  
Worktree: `research/t01-absl-dsp`  
Verification downloads were saved only under ignored `downloads/research_t01/` and extracted under ignored `downloads/research_t01/extracted/`. No tracker, canonical data, or website files were modified.

## Shared finding: both AMCs publish ZIP archives, not direct Excel URLs

Both official monthly-disclosure sources resolve to ZIP archives containing official Excel files:

- **Aditya Birla Sun Life MF (ABSL):** one monthly ZIP containing a single legacy `.xls` workbook with 105–108 sheets (all schemes).
- **DSP MF:** one monthly ZIP containing two `.xlsx` workbooks (equity and debt); the equity workbook contains one sheet per equity scheme. Member names and folder prefixes vary by month.

The current `download_monthly_portfolios.py` expects one Excel response (`validate_workbook()` checks ZIP/`.xls` magic bytes) and the parser resolves one `*xls*` path under `downloads/<month>/<folder>/`. Adding either scheme therefore needs shared ZIP-aware download/parser handling (or a scheme-specific archive connector that preserves the original ZIP and exposes a verified Excel member). Raw ZIPs should be preserved byte-for-byte as the original AMC download; extracted member workbooks should be clearly tied back to the ZIP via the manifest.

Register-based magic bytes were verified on every downloaded/ extracted file:

- ABSL `.xls` members start with OLE2 signature `D0 CF 11 E0 A1 B1 1A E1` (real legacy Excel workbook).
- DSP `.xlsx` members start with `PK\x03\x04` and open as real XLSX workbooks.
- The downloaded archives themselves are real ZIP files (`application/zip` / `application/x-zip-compressed`), not HTML/PDF error pages.

---

## 1. Aditya Birla Sun Life Small Cap Fund

### Source summary

| Field | Finding |
|---|---|
| Proposed connector key | `absl` |
| Exact scheme name as shown by AMC | `Aditya Birla Sun Life Small Cap Fund` (workbook title in caps: `ADITYA BIRLA SUN LIFE SMALL CAP FUND`) |
| Official disclosure landing page | `https://mutualfund.adityabirlacapital.com/forms-and-downloads/portfolio` (HTTP 200; accordion labelled `Monthly Portfolio`) |
| Official product page | `https://mutualfund.adityabirlacapital.com/products/wealth-creation-solutions/aditya-birla-sun-life-small-cap-fund` (HTTP 200; page title `Aditya Birla Sun Life Small Cap Fund | Invest online`) |
| Discovery method | Scrape the landing page for the `li[data-accordian-api]` entry whose accordion label is `Monthly Portfolio`, then GET that JSON API with `&month=&year=0`. Response `ReturnCode == "1"` and `AccordionList[]` entries have `ResourceLink` (month label) and `pdfUrl` (actual ZIP URL despite the field name). Match the label with the requested month/year and download the ZIP. |
| Launch month | `2007-05` (Regular Plan inception May 31, 2007; Direct Plan inception Jan 1, 2013 is a plan inception, not scheme launch) |
| Launch evidence | Official Nov-2026 SID: `https://mutualfund.adityabirlacapital.com/-/media/bsl/files/resources/forms/sid----scheme-information-documents/nov-26/sid---aditya-birla-sun-life-small-cap-fund.pdf` (text: `VI. Inception Date May 31, 2007`; downloaded and extracted with pypdf for verification). Also product page title above. |

### Discovery endpoint (exact request that worked)

The landing page contains this accordion API path:

```text
/postlogin/CustomApi/Resources/FactsheetAccordionById?id=3ccab227-9de5-4494-b78d-2b4f7c0c054a&ctype=%2Fsitecore%2Fcontent%2FRoot%2FBSL%2FLibrary%2FLists%2FFAQ%2FCustomer%20Types%2FIndividual
```

Working GET (no cookies required; `Referer` optional in test):

```text
https://mutualfund.adityabirlacapital.com/postlogin/CustomApi/Resources/FactsheetAccordionById?id=3ccab227-9de5-4494-b78d-2b4f7c0c054a&ctype=%2Fsitecore%2Fcontent%2FRoot%2FBSL%2FLibrary%2FLists%2FFAQ%2FCustomer%20Types%2FIndividual&month=&year=0
```

Important API behaviors observed:

- `ReturnCode` is `"1"`, response is JSON with 214 `AccordionList` entries (through Nov 2026 at research time).
- Omitting `&month=&year=0` returned HTTP 500/404 error page; omitting the URL-encoded `ctype` returned an empty `AccordionList`. The connector must include both parameters.
- The UUID/id could change if the AMC rebuilds the page; discover the API path from the landing page rather than treating the UUID as permanent.

### Month-by-month availability, 2026-08 through 2026-11

All four months are officially published and were downloaded/validated. No `not_published` or `source_error` month in this window.

API-provided URL host is `abcscprod.azureedge.net`. That hostname did **not resolve** in this research environment (`Could not resolve host` / DNS NXDOMAIN), so the same official media path was also downloaded from the AMC domain `mutualfund.adityabirlacapital.com`; all four returned HTTP 200 and valid ZIPs. Recorded exact paths:

| Portfolio month | API label | Exact API-provided URL | Tested AMC-host download URL | ZIP member (single `.xls`) |
|---|---|---|---|---|
| 2026-08 | `Monthly Portfolios as on August 31, 2026` | `https://abcscprod.azureedge.net/-/media/bsl/files/resources/monthly-portfolio/2026/monthly-portfolio-31082026_abslmf.zip` | `https://mutualfund.adityabirlacapital.com/-/media/bsl/files/resources/monthly-portfolio/2026/monthly-portfolio-31082026_abslmf.zip` | `31082026_ABSLMF_MonthlyDisclosure.xls` |
| 2026-09 | `Monthly Portfolios as on September 30, 2026` | `https://abcscprod.azureedge.net/-/media/bsl/files/resources/monthly-portfolio/2026/30092026_abslmf_monthlydisclosure.zip` | `https://mutualfund.adityabirlacapital.com/-/media/bsl/files/resources/monthly-portfolio/2026/30092026_abslmf_monthlydisclosure.zip` | `30092026_ABSLMF_MonthlyDisclosure.xls` |
| 2026-10 | `Monthly Portfolios as on October 31, 2026` | `https://abcscprod.azureedge.net/-/media/bsl/files/resources/monthly-portfolio/2026/31102026_abslmf--monthlydisclosure.zip` (double hyphen) | `https://mutualfund.adityabirlacapital.com/-/media/bsl/files/resources/monthly-portfolio/2026/31102026_abslmf--monthlydisclosure.zip` | `31102026_ABSLMF_MonthlyDisclosure.xls` |
| 2026-11 | `Monthly Portfolios as on November 30, 2026` | `https://abcscprod.azureedge.net/-/media/bsl/files/resources/monthly-portfolio/2026/30112026_abslmf_monthlydisclosure.zip` | `https://mutualfund.adityabirlacapital.com/-/media/bsl/files/resources/monthly-portfolio/2026/30112026_abslmf_monthlydisclosure.zip` | `30112026_ABSLMF_MonthlyDisclosure.xls` |

Downloaded ZIP sizes / SHA-256 (research copies under ignored `downloads/research_t01/absl/`):

- `monthly-portfolio-31082026_abslmf.zip`: 1,755,538 bytes, sha256 `30a2b953a6d518b3653ff7b5f08f8ffa48591c0841d9abc5572b784b91f5f47e`
- `30092026_abslmf_monthlydisclosure.zip`: 2,194,065 bytes, sha256 `529d07916e835e3d97fab4c039cdff704008e68b7c9846e886975f6460611596`
- `31102026_abslmf--monthlydisclosure.zip`: 2,163,285 bytes, sha256 `364cc48284f0c0a3473a027b6a3a2829a48ef501145ecd07290aeedcf5920921`
- `30112026_abslmf_monthlydisclosure.zip`: 1,809,152 bytes, sha256 `a8ac694ce36d64ea5dc1d778cdb5ef64201a1dd1a698d52d83a717375c0b2b1e`

### Workbook structure and equity-section identification

- Format: legacy Excel `.xls` (OLE2), single member per ZIP. Expanded sizes: Aug 3,875,328 bytes; Sep 8,235,008 bytes; Oct 6,424,880 bytes; Nov 4,049,408 bytes. (xlrd emits a harmless “file size not 512 + multiple of sector size” warning because of trailing bytes, but opens all four workbooks normally.)
- Sheets: 105–108 sheets depending on month. Use the `Index` sheet to locate the scheme sheet robustly:
  - `Index` row 3 headers: `Scheme Code | Scheme Short code | Scheme Name`
  - Row 31 (all four months): `AB028 | BSLTA1 | ADITYA BIRLA SUN LIFE SMALL CAP FUND`
  - Scheme sheet name: `BSLTA1`. Do not select by a loose name match because the workbook also contains index funds with “Small Cap” in their names (e.g., `NSMALL50`).
- `BSLTA1` layout:
  - Row 1: `BSLTA1` and title `ADITYA BIRLA SUN LIFE SMALL CAP FUND` (column C)
  - Row 2: scheme description
  - Row 3: `Portfolio Statement as on <Month> <day>, <year>` (must match requested month)
  - Row 4 headers: column C `Name of the Instrument / Issuer`, D `ISIN`, E `Industry^ / Rating`, F `Quantity`, G `Market value (Rs. in Lakhs)`, H `% to AUM`, I `YTM %`, J `YTC %`
  - Data rows start at column C (column B holds an internal security/issuer code such as `100189`; column A is blank). Header labels therefore do not start in column A.
  - Equity section: row 6 `Equity & Equity Related`, row 7 `a) Listed/awaiting listing on Stock Exchanges`; equity holdings run from row 8 until the first `Total` row (row 92 Sep, rows 94 Aug/Oct/Nov). After that are `Others`, TREPS/reverse repo, cash/derivatives and notes; those are not equity holdings.
  - Equity holding counts (ISIN rows in the section): Aug 86, Sep 84, Oct 86, Nov 86.
  - `% to AUM` is stored as a decimal fraction (e.g., `0.0329299842428806` = 3.29%). Scale consistently in the normalizer.
- Sample reconciliation row (appears in every month, quantity unchanged):

| Month | Source row | Security | ISIN | Industry | Quantity | Market value (Rs. lakh) | `% to AUM` raw |
|---|---|---|---|---|---|---|---|
| 2026-08 | 8 | TD Power Systems Ltd. | INE419M01035 | Electrical Equipment | 2,638,838 | 20,503.77 | 0.0329299842428806 |
| 2026-09 | 8 | TD Power Systems Ltd. | INE419M01035 | Electrical Equipment | 2,638,838 | 20,742.59 | 0.0338951952248514 |
| 2026-10 | 9 | TD Power Systems Ltd. | INE419M01035 | Electrical Equipment | 2,638,838 | 18,838.66 | 0.0320926145565121 |
| 2026-11 | 10 | TD Power Systems Ltd. | INE419M01035 | Electrical Equipment | 2,638,838 | 17,198.63 | 0.0269594942115672 |

### Recommended connector approach and blockers

1. **Discovery adapter:** Fetch the landing page, locate the `Monthly Portfolio` accordion's `data-accordian-api`, call it with `&month=&year=0`, parse `AccordionList`, and match `ResourceLink` with month/year (label format `Monthly Portfolios as on <Month> <day>, <year>`). Raise `NotPublished` when the API is healthy but the month label is absent.
2. **Download handling:** Treat `pdfUrl` as a ZIP URL. Try the API-provided `abcscprod.azureedge.net` URL first; if DNS/network fails, retry the same path on `https://mutualfund.adityabirlacapital.com` (all four verified HTTP 200). Validate the ZIP, require the expected single `*ABSLMF_MonthlyDisclosure.xls` member (or exactly one `.xls` member), verify the OLE2 signature, preserve the original ZIP unchanged, and record archive member name/SHA-256 in the manifest.
3. **Parser:** Select the `BSLTA1` sheet via the `Index` mapping (`AB028` / exact scheme name), verify row 1 title and row 3 date, detect the header row, then read only rows between `Equity & Equity Related` and the first `Total`. Map columns by header text/index (data starts column C, not A). Use `% to AUM` as a decimal fraction.
4. **Blockers/risks:**
   - **Archive handling is missing in the current downloader/parser:** current code validates a single workbook and `resolve_download()` only looks for `*xls*` files; ZIP support must be added shared or per-scheme.
   - **Legacy `.xls` parsing requires LibreOffice or xlrd:** the existing `build_consolidated_holdings_workbook.py::workbook_bytes()` requires `soffice` to convert `.xls` to `.xlsx`; `soffice` is not installed in this research environment. I verified the four workbooks with `xlrd 2.0.2` installed in a temporary directory. Either ensure LibreOffice is present in the execution runtime or add `xlrd` to the parser/dependencies and test it.
   - **Sitecore API fragility:** the endpoint path is under `/postlogin/`, requires `ctype` and `month=&year=0`, and returns HTML error pages/HTTP 500 if parameters are missing. Scrape the API path from the page and treat unexpected JSON/HTML as `SourceError`.
   - **CDN DNS:** `abcscprod.azureedge.net` failed DNS resolution here; the AMC-host fallback worked, but production network behavior should be verified.

---

## 2. DSP Small Cap Fund

### Source summary

| Field | Finding |
|---|---|
| Proposed connector key | `dsp` |
| Exact scheme name as shown by AMC | `DSP Small Cap Fund` (workbook sheet row 1 and product page) |
| Official disclosure landing page | `https://www.dspim.com/mandatory-disclosures/portfolio-disclosures` (HTTP 200; section `Month End Portfolio Disclosures`) |
| Discovery method | Server-rendered HTML link scrape. In the `Month End Portfolio Disclosures` `<details>` section, match anchors whose text is `Portfolio Details as on <Month> <day>, <year>` and whose href ends in `.zip`; resolve and download. No JSON API observed for month-end equity portfolios on this page. |
| Launch month | `2007-06` (regular plan date of allotment June 14, 2007; Direct Plan date Jan 1, 2013 is a plan inception, not scheme launch) |
| Launch evidence | Official DSP factsheet `https://dspim.com/downloads/dsp-small-cap-fund-mar-2026.pdf` (text: `Date of allotment June 14, 2007`; downloaded and verified with pypdf). Also official scheme page/brochure snippets show `Date of allotment: Jun 14, 2007` / `Inception Date Jun 14, 2007`. |

### Month-by-month availability, 2026-08 through 2026-11

All four months are officially published and were downloaded/validated. No `not_published` or `source_error` month in this window. Every ZIP contains a debt workbook and an equity workbook; the table lists the equity workbook member containing sheet `SMALLCAP`.

| Portfolio month | Page label | Exact ZIP URL | Equity workbook member inside ZIP | ZIP size / SHA-256 |
|---|---|---|---|---|
| 2026-08 | `Portfolio Details as on August 31, 2026` | `https://www.dspim.com/media/pages/mandatory-disclosures/portfolio-disclosures/8a6dbe504f-1792748292/dsp-monthend-portfolio-as-on-31-aug-2026.zip` | `DSP EquityFOF ISIN Portfolio as on 31 Aug 2026.xlsx` (no folder prefix; note `EquityFOF` spelling) | 1,190,264 bytes / `d50870ae6638d8b7f2a0e0fe0162ed12ee43914d9aac0e368429f87f3fc91f60` |
| 2026-09 | `Portfolio Details as on September 30, 2026` | `https://www.dspim.com/media/pages/mandatory-disclosures/portfolio-disclosures/7737577fda-1797836008/dsp-monthend-portfolio-as-on-30-september-2026.zip` | `dsp-monthend-portfolio-as-on-30-september-2026/DSP Equity FOF ISIN Portfolio as on 30 Sep 2026.xlsx` | 1,149,434 bytes / `4a5632a6dbde0d13be9b0fd29274602992e9cfa99590ec5acd0c793f34c59ee4` |
| 2026-10 | `Portfolio Details as on October 31, 2026` | `https://www.dspim.com/media/pages/mandatory-disclosures/portfolio-disclosures/7064cd3e18-1797836031/dsp-monthend-portfolio-as-on-31-october-2026.zip` | `dsp-monthend-portfolio-as-on-31-october-2026/DSP Equity FOF ISIN Portfolio as on 31 Oct 2026.xlsx` | 1,141,333 bytes / `f77a72445a5ad80c990b40e0e7f4f017d6c05ad59878dbf8c60ad269cc825b18` |
| 2026-11 | `Portfolio Details as on November 30, 2026` | `https://www.dspim.com/media/pages/mandatory-disclosures/portfolio-disclosures/4e32342e92-1797836058/dsp-monthend-portfolio-as-on-30-november-2026.zip` | `dsp-monthend-portfolio-as-on-30-november-2026/DSP Equity ISIN Portfolio as on 30 Nov 2026.xlsx` (renamed from `Equity FOF ISIN` in earlier months) | 1,436,081 bytes / `43c82592866058cdca3a838a2379994c1e2a48e483db290b86b89193d3956dcb` |

Notes:

- All four ZIPs also contain a debt workbook (`DSP ISIN DEBT Portfolio as on ...xlsx` or `DSP Debt ISIN Portfolio as on ...xlsx`); ignore it for this scheme.
- Member paths and names vary across months: August has no folder prefix and `EquityFOF`; September/October have folder prefixes and `Equity FOF`; November says `Equity ISIN` without `FOF`. Do not hardcode member filenames.

### Workbook structure and equity-section identification

- Format: real `.xlsx` (OOXML ZIP, `PK\x03\x04`), opened with openpyxl. Equity workbook expanded sizes: Aug 820,603 bytes; Sep 790,347 bytes; Oct 792,677 bytes; Nov 3,784,432 bytes.
- Sheet: exact name `SMALLCAP` in all four months. The workbook also has similarly named sheets such as `SMALLCAP250 Q50 IDX`, `SMALLCAP250 ETF`, `SMALLCAP250 IDX`; selecting exact `SMALLCAP` is required (and verify title cell says `DSP Small Cap Fund`).
- `SMALLCAP` layout:
  - Row 1: `DSP Small Cap Fund`
  - Row 2: `Portfolio as on <Month> <day>, <year>` (verify against requested month)
  - Row 4 headers: A `Sr. No.`, B `Name of Instrument`, C `ISIN`, D `Rating/Industry`, E `Quantity`, F `Market value (Rs. In lakhs)`, G `% to Net Assets`, H `Maturity Date`, I `Put/Call Option`, J `YTM (%)` (columns K+ contain side-panel sector weights; ignore beyond J)
  - Row 6: `EQUITY & EQUITY RELATED`
  - Row 7: `Listed / awaiting listing on the stock exchanges`
  - Equity holdings: rows 8 until first row where column B is `Total` (row 91 Aug, 92 Sep, 93 Oct, 93 Nov); ISIN in column C must match `IN[A-Z0-9]{10}`. From row 93/94 onward are `MONEY MARKET INSTRUMENTS` (TREPS), cash/cash equivalents, `GRAND TOTAL`, notes and riskometer text — ignore.
  - Equity holding counts: Aug 83, Sep 84, Oct 85, Nov 85.
  - `% to Net Assets` is stored as a decimal fraction (e.g., `0.0512` = 5.12%). Scale consistently in the normalizer.
- Sample reconciliation row (appears in every month, quantity unchanged):

| Month | Source row | Security | ISIN | Industry | Quantity | Market value (Rs. lakh) | `% to Net Assets` raw |
|---|---|---|---|---|---|---|---|
| 2026-08 | 8 | Lumax Auto Technologies Limited | INE872H01027 | Auto Components | 5,333,347 | 110,853.62 | 0.0512 |
| 2026-09 | 8 | Lumax Auto Technologies Limited | INE872H01027 | Auto Components | 5,333,347 | 110,757.62 | 0.0516 |
| 2026-10 | 8 | Lumax Auto Technologies Limited | INE872H01027 | Auto Components | 5,333,347 | 107,877.61 | 0.0533 |
| 2026-11 | 8 | Lumax Auto Technologies Limited | INE872H01027 | Auto Components | 5,333,347 | 133,296.34 | 0.0626 |

### Recommended connector approach and blockers

1. **Discovery adapter:** Fetch the landing page HTML, isolate the `Month End Portfolio Disclosures` section, find anchors whose visible text matches `Portfolio Details as on <Month> <day>, <year>` and URL is a `.zip`, then match requested year/month. Do not rely on URL slug patterns. Raise `NotPublished` if the page is healthy but the month label is absent.
2. **Download handling:** Download the ZIP, validate archive integrity, preserve the original ZIP byte-for-byte, and locate the equity workbook by inspecting members/workbooks (select the `.xlsx` member containing sheet `SMALLCAP` with title `DSP Small Cap Fund`, not by fixed filename). Record archive URL, member path, member SHA-256, and workbook metadata in the manifest.
3. **Parser:** Open the extracted equity `.xlsx` with openpyxl, select exact `SMALLCAP`, verify B1/B2 scheme and portfolio date, read rows after `EQUITY & EQUITY RELATED` / `Listed / awaiting listing on the stock exchanges` and stop at first `Total` row. Map columns B–G for name, ISIN, industry, quantity, market value, percent.
4. **Blockers/risks:**
   - **Archive support required:** same shared blocker as ABSL — current downloader/parser handles one Excel path, not a ZIP with changing member names/paths.
   - **Filename/path drift already observed:** August `DSP EquityFOF ISIN ...`, September/October `DSP Equity FOF ISIN ...`, November `DSP Equity ISIN ...`; folder prefix appears from September onward. Content-based member selection is essential.
   - **Page/HTML coupling:** discovery depends on the server-rendered `<details>`/anchor labels; if page markup changes, fail visibly as `SourceError` rather than falling back to a debt zip, factsheet PDF, or another scheme's file. Avoid selecting the overlapping fortnightly debt zip or scheme-performance `.xlsx` links.
   - **Workbook sheet ambiguity:** multiple `SMALLCAP250...` sheets exist; exact sheet + title + date validation prevents wrong-sheet parsing.

---

## Cross-scheme recommendations for T02 / T03 / T08 / integration owner

- Add a small shared helper/contract for archive-backed official disclosures: adapter returns/discoverer resolves URL + archive member selector; downloader validates ZIP and member Excel signatures, preserves the original ZIP unchanged, and writes enough manifest metadata (`archive_url`, `member_name`, member bytes/hash, maybe extracted path) for the parser. Consider storing the extracted member workbook next to the preserved ZIP (unchanged copy) if existing parser plumbing expects a workbook path, or teaching the parser to read the member directly from the ZIP.
- Keep status semantics strict:
  - healthy source + month not listed → `not_published`
  - HTTP/network/API/HTML parse failure, invalid ZIP, missing expected member/workbook, changed header/sheet/title/date, or wrong scheme name → `source_error`
  - never convert missing months to zero; never substitute PDFs, factsheets, debt workbooks, or index-fund sheets for the small-cap equity portfolio.
- Both schemes have full four-month coverage for 2026-08 through 2026-11 in this research; launch history is much older (ABSL 2007-05, DSP 2007-06), so T02-style coverage-start handling applies when onboarding only the validated window. Do not set `launch_month` to the first downloaded month.
- Suggested focused tests once connectors are implemented:
  - ABSL API fixture with `AccordionList` month labels → exact ZIP URL; missing month → `NotPublished`; malformed/missing API fields or non-ZIP → `SourceError`; ZIP member is OLE2 `.xls`; `BSLTA1` sheet parser reconciles TD Power/INE419M01035 and excludes non-equity rows.
  - DSP HTML fixture with month-end anchor labels → exact ZIP URL; missing month → `NotPublished`; malformed archive/member/worksheet → `SourceError`; member selection across `EquityFOF`/`Equity FOF`/`Equity ISIN` names; `SMALLCAP` parser reconciles Lumax/INE872H01027 and excludes `SMALLCAP250` sheets and post-`Total` cash/TREPS rows.

No scheme is marked `Done`; `tracking/monthly_disclosure_tracker.xlsx` and canonical/generated data were not touched.
