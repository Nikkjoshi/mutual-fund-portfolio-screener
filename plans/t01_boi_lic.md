# T01 source packet — Bank of India Small Cap Fund and LIC MF Small Cap Fund

Research date: 2026-12-24  
Branch: `research/t01-boi-lic`  
Scope: official AMC sources only for target months 2026-08 through 2026-11.  
No tracker, canonical data, or website files were edited. Verification downloads
were saved only under the ignored `downloads/research/` directory.

## Summary

| Scheme | Source automation | Target months 2026-08..11 | Workbook |
| --- | --- | --- | --- |
| Bank of India Small Cap Fund | Official Sitefinity AJAX API (`/AjaxService.asmx/GetDocuments`), POST JSON, no auth | All 4 resolve and download (`.xlsx`) | One combined all-scheme workbook per month; small-cap sheet is `YB34` |
| LIC MF Small Cap Fund | Official LIC MF form-POST endpoints returning HTML fragments, no auth | All 4 resolve and download (`.xlsx`) | One single-sheet scheme-specific workbook per month (`LEESCF`) |

No target month was `not_published` or `source_error` for either scheme. **LIC MF
is a good T02 tracer**; see the recommendation at the end.

---

## 1. Bank of India Small Cap Fund

### Official identity

- AMC: Bank of India Mutual Fund / Bank of India Investment Managers Private Limited
- Scheme name in AMC SID/product page: **Bank of India Small Cap Fund**
- Scheme name in workbook `Index` sheet: **Bank Of India Small Cap Fund** (capital `Of`, sentence case `Small Cap Fund`)
- Scheme name in sheet `YB34` row 2: **Bank Of India SMALL CAP FUND** (all-caps SMALL CAP FUND)
- AMC product page: <https://www.boimf.in/products/equity-funds/bank-of-india-small-cap-fund>
  (states `Date of Allotment : December 19, 2018`; SID also says scheme code
  `BOIA/O/E/SCF/18/09/0014`)
- Launch month: **2018-12** (date of allotment 2018-12-19). The AMC monthly archive
  itself extends back to 2015, but the scheme only exists from its 2018-12 launch.

### Disclosure landing page and direct source

- Landing page recorded in the official SID: <https://www.boimf.in/investor-corner#t2>
  (Investor Corner, **Monthly Portfolio** tab). The tab content is populated by
  JavaScript, not present in the initial HTML.
- Direct disclosure API (discovered in the page's `AjaxCall.js`, function
  `NoCategoryCall`):
  - URL: `https://www.boimf.in/AjaxService.asmx/GetDocuments`
  - Method: `POST`
  - Headers: `Content-Type: application/json;charset=utf-8` (no cookies, tokens,
    or Origin/Referer required in testing)
  - Body:
    ```json
    {"pagno":0,"category":null,"fromDate":null,"toDate":null,"LibraryName":"InvestorCorner","folderName":"MONTHLY PORTFOLIO","CategoryValue":"no"}
    ```
  - Response: Sitefinity double-encoded JSON, `{"d":"<JSON string>"}`; parse
    `json.loads(response["d"])` to get `{"Documents":[...],"Length":349}`.
    `Documents` is a list of objects with `DocName`, `FolderUrl`,
    `CustomFolderDate`, `FolderTitle`. A single POST returned all 349 documents;
    implement paging defensively if `Length` ever exceeds the returned list.

### Discovery method

- Query the API and select the document whose normalized `DocName` is the
  monthly portfolio for the target month, e.g. `MONTHLY-PORTFOLIO - 31-AUGUST-2026`.
- Do **not** rely on a predictable URL: filenames vary (`31-AUGUST-2026`,
  `30-SEP-2026`, `31-OCTOBER-2026`, `30-NOVEMBER-2026`) and each URL carries a
  `?sfvrsn=...` cache token. Use `FolderUrl` from the API response.
- Filter to `DocName` starting with `MONTHLY-PORTFOLIO` and an Excel extension.
  The same `Documents` list also contains older fortnightly liquid-fund PDFs
  (`BOI AXA LIQUID PORTFOLIO...`), old `.xlsb`/`.xls` monthly files, and one
  typo-named 2024 document (`3A1-AUGUST-2024`), so match month/year robustly
  rather than assuming a strict slug.
- If the API is healthy and no monthly document matches the month:
  `not_published`. HTTP/parse/shape error or multiple conflicting matches:
  `source_error`.

### Target-month availability and exact URLs

| Month | Status | AMC DocName | Exact download URL |
| --- | --- | --- | --- |
| 2026-08 | `downloaded` | `MONTHLY-PORTFOLIO - 31-AUGUST-2026` | `https://www.boimf.in/docs/default-source/investorcorner/monthly-portfolio/monthly-portfolio---31-august-2026.xlsx?sfvrsn=63f438_4` |
| 2026-09 | `downloaded` | `MONTHLY-PORTFOLIO - 30-SEP-2026` | `https://www.boimf.in/docs/default-source/investorcorner/monthly-portfolio/monthly-portfolio---30-sep-2026.xlsx?sfvrsn=8dbd0a0e_3` |
| 2026-10 | `downloaded` | `MONTHLY-PORTFOLIO - 31-OCTOBER-2026` | `https://www.boimf.in/docs/default-source/investorcorner/monthly-portfolio/monthly-portfolio---31-october-2026.xlsx?sfvrsn=3af3c327_3` |
| 2026-11 | `downloaded` | `MONTHLY-PORTFOLIO - 30-NOVEMBER-2026` | `https://www.boimf.in/docs/default-source/investorcorner/monthly-portfolio/monthly-portfolio---30-november-2026.xlsx?sfvrsn=ce3c19a_3` |

All four are real OOXML workbooks (`Microsoft Excel 2007+`, `PK` signature, not
HTML/PDF/error pages), ~573–580 KB each. Every target month had exactly one
matching monthly document in the API response.

### Workbook structure (verified on all 4 files)

- Combined workbook for **all Bank of India schemes**, one sheet per scheme code,
  plus `Index` and `F & O Disclosure`.
  - 2026-08 has 26 sheets; 2026-09/10/11 have 27 sheets (new scheme sheet `YB45`).
  - Sheet names are scheme codes: `YB01`, `YB02`, ..., `YB34`, ..., `F & O Disclosure`.
- `Index` sheet:
  - Row 1: `Scheme Code` | `Scheme Names`.
  - Row 15 in all 4 months: `YB34` | `Bank Of India Small Cap Fund\n(An open ended equity scheme predominantly investing in small cap stocks)` | `Click`.
  - Resolve the sheet code dynamically from `Index` by matching
    `Bank Of India Small Cap Fund` (case-insensitive) instead of hardcoding
    `YB34`; `YB34` was stable across the 4 target months.
- `YB34` sheet layout (identical structure across 4 months):
  - B2: `Bank Of India SMALL CAP FUND (An open ended equity scheme predominantly investing in small cap stocks)`
  - B6: `Monthly Portfolio Statement as on <Month> DD,YYYY` (e.g. `August 31,2026`)
  - Row 7 header (columns B–H):
    - B `Name of the Instrument`
    - C `ISIN`
    - D `Industry / Rating`
    - E `Quantity`
    - F `Market/Fair Value (Rs. in Lacs)`
    - G `% to Net Assets` (stored as fraction, e.g. `0.0301` = 3.01%)
    - H `YTM`
  - Row 8: `Equity & Equity related`
  - Row 9: `(a) Listed / awaiting listing on Stock Exchanges`
  - Data starts at row 10. ISIN rows are 12-character strings (e.g. `INE01IU01018`),
    quantity in E is numeric.
  - End of the equity section is the row `(b) Unlisted` (followed by NIL
    subtotal), **not** the first `Sub Total` row. See the structural quirks below.

### Equity section quirks and parser risks

- **Additional equity block after the first `Sub Total` (2026-09 and 2026-10):**
  - 2026-09: rows 10–93 are the main listed block (84 ISIN rows), row 94 is
    `Sub Total` (`313160.34` lacs, `85.29%`); row 95 is blank; row 96 is
    `HEG Graphite Ltd **`, ISIN `INE0Y9J01020`, `Miscellaneous`, qty `300000`,
    `1404.75` lacs, `0.38%`; row 97 is a second `Sub Total`; row 98 is
    `(b) Unlisted`; row 100 `Total` `314565.09` lacs = both blocks summed.
  - 2026-10: same pattern; row 93 is `HEG Graphite Ltd **`, ISIN `INE0Y9J01020`,
    qty `300000`, `1404.75` lacs, `0.38%`; `Total` `350363.16` lacs includes it.
  - Therefore collect **all ISIN rows between `(a) Listed / awaiting listing...`
    and `(b) Unlisted`**, skipping blank rows and `Sub Total` rows. Counts then
    match independently reported stock counts: 2026-08 = 87, 2026-09 = 85,
    2026-10 = 82, 2026-11 = 83.
- **Corrupted security name cell in 2026-11:** row 92 has
  `12. Investment in Repo of Corporate Debt Securities during the monthly ended 30 November 2026 is Nil`
  in the `Name of the Instrument` column, but its other columns are a real
  holding: ISIN `INE14UN01029` (same ISIN as Vidya Wires Limited in Aug/Sep),
  `Industrial Products`, qty `499873`, `357.91` lacs, `0.09%`. It sits before the
  row 93 `Sub Total` (`400500.87` lacs) and is included in the total. This is a
  source-workbook defect, not a download error; parser/tests must either flag it
  or resolve the name from ISIN/other months rather than publishing the footnote
  text as a security name. This is a concrete T04 parser test case.
- `**` in a security name is defined at the bottom as `Thinly Traded / Non Traded
  Security` (e.g. HEG Graphite in Sep/Oct). Keep/strip markers deliberately.
- `00.00%` appears as a literal string for one tiny holding in some months
  (e.g. 2026-08 Aye Finance `13.16` lacs, 2026-09 Aye Finance `11.43` lacs);
  coerce percent defensively.
- Older archive months (2021–2022) use `.xlsb`/`.xls`; all four target months are
  `.xlsx` and supported by openpyxl. Preserve original files unchanged.

### Verification samples and hashes

| Month | Row | Security | ISIN | Industry | Qty | Market value (Rs. lacs) | % to NAV | Saved file SHA-256 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-08 | 10 | Sky Gold And Diamonds Limited | `INE01IU01018` | Consumer Durables | 1233308 | 9954.03 | 3.01% | `7f9008494b5134a57f80467661896e4358f6f6e1c99534331c7a66f0f8e00e85` |
| 2026-09 | 10 | Hero Motors Ltd | `INE012G01022` | Auto Components | 6775335 | 10335.77 | 2.82% | `1378ddf3e97af90d324a2423f03f4c5313589d9e39a242735da345e112ed48d6` |
| 2026-10 | 10 | City Union Bank Limited | `INE491A01021` | Banks | 5920000 | 12680.64 | 3.44% | `12781f266243fcf5918ae887a07ad2ccd4da679338eb05c91d1458a15da2794c` |
| 2026-11 | 10 | City Union Bank Limited | `INE491A01021` | Banks | 6200000 | 14260.00 | 3.51% | `7450f649777cad123e8bb43baa72b986285c39dd934d76e3c5631eda1d529644` |

### Recommended connector approach (Bank of India)

1. Add a `Boi`/`BankOfIndia` adapter that POSTs the JSON payload above to
   `AjaxService.asmx/GetDocuments`, parses the double-encoded `d`, and selects
   the single monthly document matching target month/year by normalized `DocName`
   (and `.xlsx` for current-months validation). Use `FolderUrl` as-is.
2. On no match: `NotPublished`. On HTTP/JSON/parse error or ambiguous match:
   `SourceError`.
3. Download, validate workbook signature, preserve original file, record
   `FolderUrl`, title, bytes, SHA-256.
4. Parser: resolve scheme sheet code from `Index` (`Bank Of India Small Cap Fund`),
   verify B2/B6 and row-7 headers, then collect all valid ISIN rows in the
   `Equity & Equity related` section from row 10 until `(b) Unlisted`, skipping
   `Sub Total`/blank rows. Do not stop at the first `Sub Total`.
5. Blockers: none for 2026-08..11. Risks: combined-workbook sheet mapping; extra
   equity block in Sep/Oct; Nov row-92 name corruption; API response is a
   double-encoded JSON string and currently returned all 349 docs in one page.

---

## 2. LIC MF Small Cap Fund

### Official identity

- AMC: LIC Mutual Fund Asset Management Limited
- Scheme name in portal dropdown: **LICMF Small Cap Fund** (scheme code **`LEESCF`**)
- Scheme name in workbook: **LIC MF SMALL CAP FUND** (sheet title row 1, worksheet name `LEESCF`)
- Scheme name in fact sheet: **LIC MF Small Cap Fund**
- Official fact sheet October 2026 confirms
  `Date of Inception/ Allotment : June 21, 2017` (official PDF at
  <https://www.licmf.com/assets/downloads/monthly_fact_sheet/2026-2027/11/lic-mf-factsheet-31st-october-2026-294800677.pdf>).
- Launch month: **2017-06** (inception 2017-06-21).
- Portal archive coverage observed for `LEESCF` is much narrower than launch:
  monthly files are returned for 2023-07 through 2026-11, except 2025-08
  (2023-01..06 returned no file; 2023-07 onward monthly files exist through
  2026-11 with that one gap). Treat **2017-06 as launch month** and keep any
  intended website coverage start (e.g. 2026-08 for T02) separate.

### Disclosure landing page and direct source

- Landing page: <https://www.licmf.com/downloads/monthly-portfolio>
  (monthly portfolio tab with category/scheme/year/month dropdowns; content is
  loaded via jQuery AJAX POSTs to same-origin `/downloads/...` endpoints).
- Discovery endpoints (all `POST`, `application/x-www-form-urlencoded`, no auth
  or cookies; responses are HTML fragments/options):
  1. `https://www.licmf.com/downloads/portfolio-filter-options`
     - `fund_category=Equity&filter=category`
     - Returns `<option>` list; LIC small cap is
       `<option value='LEESCF'>LICMF Small Cap Fund</option>`.
  2. `https://www.licmf.com/downloads/portfolio-funds`
     - `scheme_code=LEESCF`
     - Returns the display fund name string (returned blank/whitespace in one
       test; not required for file resolution).
  3. `https://www.licmf.com/downloads/portfolio-filter-options`
     - Years: `scheme_code=LEESCF&filter=fund_name&type=monthly_portfolio`
       → options `2023`, `2024`, `2025`, `2026`.
     - Months: `year=2026&filter=year&type=monthly_portfolio&scheme_code=LEESCF`
       → options `1`..`11`.
     - Caution: the month dropdown lists all months even where the file lookup
       returns empty (e.g. 2025-08), so use the file endpoint as ground truth.
  4. **File lookup:** `https://www.licmf.com/downloads/portfolio-files`
     - `scheme_code=LEESCF&fund_name=LICMF Small Cap Fund&type=monthly_portfolio&month=<M>&year=<YYYY>`
       (`fund_name` optional for resolution; when supplied it appears in the caption).
     - Returns an HTML fragment with one anchor:
       `<a href="/assets/downloads/portfolio/monthly/2026/8/LEESCF09-09-2026-09:58:30.xlsx">...`
       and caption `LICMF Small Cap Fund - Monthly Portfolio Equity as on August 31, 2026`.
     - Join against `https://www.licmf.com`. The filename suffix is an upload
       timestamp **not predictable** from the month; always query the endpoint.
       The literal `:` in the filename should be percent-encoded (`%3A`) in the
       HTTP request path; raw-colon and `%3A` both map to the same asset.

### Target-month availability and exact URLs

Discovery request example: POST `/downloads/portfolio-files` with
`scheme_code=LEESCF`, `type=monthly_portfolio`, `month=<8|9|10|11>`, `year=2026`.

| Month | Status | Caption | Exact href (relative to `https://www.licmf.com`) |
| --- | --- | --- | --- |
| 2026-08 | `downloaded` | LICMF Small Cap Fund - Monthly Portfolio Equity as on August 31, 2026 | `/assets/downloads/portfolio/monthly/2026/8/LEESCF09-09-2026-09:58:30.xlsx` |
| 2026-09 | `downloaded` | LICMF Small Cap Fund - Monthly Portfolio Equity as on September 30, 2026 | `/assets/downloads/portfolio/monthly/2026/9/LEESCF09-10-2026-15:47:01.xlsx` |
| 2026-10 | `downloaded` | LICMF Small Cap Fund - Monthly Portfolio Equity as on October 31, 2026 | `/assets/downloads/portfolio/monthly/2026/10/LEESCF06-11-2026-14:12:53.xlsx` |
| 2026-11 | `downloaded` | LICMF Small Cap Fund - Monthly Portfolio Equity as on November 30, 2026 | `/assets/downloads/portfolio/monthly/2026/11/LEESCF09-12-2026-19:00:54.xlsx` |

All four are real OOXML workbooks (`Microsoft Excel 2007+`, `PK` signature, not
HTML/PDF/error pages), ~121–122 KB each.

### Workbook structure (verified on all 4 files)

Single worksheet per workbook, named **`LEESCF`** (matches scheme code). Column A
is blank; table starts in column B.

- B1: `LIC MF SMALL CAP FUND`
- B3: `Monthly Portfolio Statement as on <Month> DD,YYYY`
  (e.g. `August 31,2026`)
- Row 4 header (columns B–H):
  - B `Name of the Instrument`
  - C `ISIN`
  - D `Industry / Rating`
  - E `Quantity`
  - F `Market/Fair Value (Rounded, Rs. In Lacs)`
  - G `Rounded, % to Net Assets` (fraction, e.g. `0.0486` = 4.86%)
  - H `Yield`
- B5: `Equity & Equity related`
- B6: `(a)Listed / Awaiting listing on Stock Exchanges`
- Data begins at row 7; every listed-equity data row has a 12-char ISIN in C,
  numeric Quantity in E, numeric market value in F, and fraction in G.
- Listed equity ends at the first `Sub Total` row (e.g. row 63 in 2026-08).
  Then B64 `(b) Unlisted` with NIL subtotal, then B67 `TOTAL`, then
  `Treps / Reverse Repo`, `Net Receivables / (Payables)`, `GRAND TOTAL`, and
  footnotes/NAV/riskometer text further down.
- No extra equity block or subtotal split was found in LIC workbooks across the
  4 months; layout is identical in all 4 files.
- openpyxl emits harmless `Defined names for sheet index X cannot be located`
  warnings on these files but reads them correctly; still validate B1/B3/row-4
  headers rather than relying on warning-free parsing.
- Small quirks:
  - 2026-08 last row `GSPL Transmission Ltd. #` (`INE1TUG01013`) has a `#`
    marker; 2026-11 includes a rights-entitlement row near the end:
    `SML MAHINDRA LIMITED RTS OFF 3506 INR ** #`, ISIN `INE294B20019`, qty
    `8486`, `100.98` lacs, `0.11%`. Both sit inside the listed equity section
    with valid ISIN/quantity/value; decide explicitly whether the normalized
    dataset keeps `#`/rights rows or flags them, but the parser should not crash
    on names containing `#`/`*`.
  - Counts include these rows: 2026-08 = 56, 2026-09 = 55, 2026-10 = 48,
    2026-11 = 38 ISIN rows in the listed equity section.

### Verification samples and hashes

| Month | Row | Security | ISIN | Industry | Qty | Market value (Rs. lacs) | % to NAV | Saved file SHA-256 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-08 | 7 | Garware Hi-Tech Films Ltd. | `INE291A01017` | Industrial Products | 56660 | 4044.11 | 4.86% | `51e912b4a8f31d8c34805e5d44caa43f2d576c74a7d6f2b3ea362999ba1ead6e` |
| 2026-09 | 7 | Garware Hi-Tech Films Ltd. | `INE291A01017` | Industrial Products | 56660 | 3974.98 | 4.72% | `d1b53b062970c5bd62310cd5f696f7d1c4dac1362591aea0946d1c38a3cc16da` |
| 2026-10 | 7 | Garware Hi-Tech Films Ltd. | `INE291A01017` | Industrial Products | 56660 | 3951.75 | 4.91% | `f533dc3a7d39eae58edca8b031ba5f57666180452a908aa2a79f1bd10d15df34` |
| 2026-11 | 13 | Garware Hi-Tech Films Ltd. | `INE291A01017` | Industrial Products | 40160 | 3033.49 | 3.42% | `e3c422d9d2acd4a0339df2ee48adceac358395549aa0cfa54924f61f23c2e6a9` |

### Recommended connector approach (LIC MF)

1. Add a `Licmf`/`LIC` adapter. Resolve scheme code via
   `POST /downloads/portfolio-filter-options` (`fund_category=Equity`,
   `filter=category`) and select `LEESCF` / text `LICMF Small Cap Fund`. Keep
   the code/name mapping explicit; optionally assert the option still exists so
   a portal rename surfaces as a source error.
2. For target month, POST `/downloads/portfolio-files` with
   `scheme_code=LEESCF`, `fund_name=LICMF Small Cap Fund`,
   `type=monthly_portfolio`, `month`, `year`. Parse the returned fragment for
   anchor href(s). Require exactly one matching `LEESCF*.xlsx` link; check the
   caption/date if present.
3. Empty fragment after one retry → `NotPublished`; HTTP error/timeout, non-HTML
   response, or unexpected multiple/malformed links → `SourceError`.
   **Important:** one empty response was observed for an actually-available
   month (2026-06) during probing, then 6/6 subsequent calls returned the file;
   a brief retry (e.g. one retry with short delay) avoids misclassifying a
   transient empty fragment as `not_published`.
4. Download from `https://www.licmf.com` + href (quote `:` as `%3A` if needed),
   validate workbook signature, preserve original file, record href/title/bytes/
   SHA-256. Do not hardcode the timestamped filename across runs.
5. Parser: single sheet `LEESCF`; verify B1 title, B3 statement date, row-4 exact
   headers; locate B5 `Equity & Equity related` and B6
   `(a)Listed / Awaiting listing on Stock Exchanges`; collect rows from row 7 to
   the first `Sub Total`; require valid ISIN/Quantity/Market value; convert G
   fraction to percent. Treat missing sheet/headers/equity section as visible
   parse failure.
6. Blockers: none for 2026-08..11. Risks: transient empty fragment (retry);
   timestamped filenames; colon in asset filenames; portal display name
   `LICMF` vs workbook/factsheet `LIC MF`; older archive has gaps (2023-01..06
   and 2025-08) unrelated to target window; rights/`#` name rows should be
   handled deliberately.

---

## Recommendation for T02 tracer

**Use LIC MF Small Cap Fund as the T02 provisional tracer.** It has the lowest
friction of the two packets:

- Discovery is three simple unauthenticated form POSTs returning plain HTML
  fragments; no encryption, tokens, JS rendering, or combined-workbook indexing.
- Each month is one small, scheme-specific workbook with a single consistent
  sheet (`LEESCF`) and identical header/equity-section layout across all four
  target months; all four downloaded and parsed cleanly (56/55/48/38 listed
  ISIN rows).
- All four target months are currently available (`downloaded`).
- Easy independent source reconciliation (e.g. Garware Hi-Tech Films Ltd,
  `INE291A01017`, qty `56660` in Aug–Oct 2026 and `40160` in Nov 2026), and a
  clean demonstration of partial-history safety: actual launch is 2017-06,
  portal archive coverage is partial (2023-07 onward with gaps), and T02 can set
  website coverage start at 2026-08 without claiming launch or treating earlier
  months as zero.

Bank of India is also automatable for T04, but it needs scheme-code lookup from
the combined workbook `Index`, handles a second equity block after the first
`Sub Total` in Sep/Oct, and must deal with the corrupted name cell in Nov 2026
row 92 (ISIN `INE14UN01029`, qty `499873`) — good follow-up tests once T02 has
proven the onboarding path.

## Evidence files saved locally (ignored, not committed)

Saved under `downloads/research/` in this worktree (ignored by git):

- `lic/2026-08.xlsx`, `lic/2026-09.xlsx`, `lic/2026-10.xlsx`, `lic/2026-11.xlsx`
- `boi/2026-08.xlsx`, `boi/2026-09.xlsx`, `boi/2026-10.xlsx`, `boi/2026-11.xlsx`
- `lic_monthly_portfolio.html`, `lic_funds_equity.html`, `lic_factsheet_oct2026.pdf`
- `boi_investor_corner.html`, `boi_AjaxCall.js`, `boi_monthly_api.json`, `boi_urls.tsv`, `boi_smallcap_page.html`

No unknown URL or status was invented; all URLs and availability statements above
were exercised during this research on 2026-12-24.
