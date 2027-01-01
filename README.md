# Mutual Fund Portfolio Movement Screener

Start with [PROJECT_MANIFEST.yaml](PROJECT_MANIFEST.yaml) for a short map of every important file, what it reads, and what it creates. Future coding agents should read [AGENTS.md](AGENTS.md) first.

## File map

| File | Plain-language purpose |
| --- | --- |
| `download_monthly_portfolios.py` | Downloads original monthly portfolio files from AMCs. |
| `build_normalized_holdings_dataset.py` | Converts original AMC files into the reusable machine-readable holdings layer. |
| `build_consolidated_holdings_workbook.py` | Exports the normalized holdings into an optional human-review workbook. |
| `stocks-to-read-ui/generate_portfolio_movement_data.py` | Converts normalized holdings into movement data for the website. |
| `stocks-to-read-ui/generate_scheme_holdings_data.py` | Converts normalized holdings into scheme-by-scheme history for the website. |
| `build_daily_eod_market_data.py` | Builds daily NSE/BSE prices, LTP, and market capitalisation. |
| `publish_eod_pull_request.py` | Validates EOD-only proposals and requests protected squash auto-merge. |
| `stocks-to-read-ui/index.html` | Opens the screener website. |
| `wrangler.jsonc` | Tells Cloudflare which static website folder to publish. |
| `run_data_refresh.py` | Runs the monthly pipeline safely and reports whether new UI data is ready. |
| `stage_category_scheme_expansion.py` | Reuses existing combined AMC disclosures to stage additional scheme categories offline. |
| `data/normalized_holdings.json` | Versioned machine history used by incremental GitHub refreshes. |
| `P0_AUTOMATION_KANBAN.md` | Shows completed work, dependencies, human decisions, and next feedback loops. |
| `tracking/monthly_disclosure_tracker.xlsx` | Tracks monthly disclosure coverage by fund house and scheme. |

The website loads monthly portfolio movements, scheme holdings history, and daily EOD market data, joined by ISIN.

Click the Market cap (₹ cr) heading to sort highest to lowest; click again to
reverse. Sorting stays active when changing categories, months, or filters.
Unavailable market caps stay last. On phones, use the Market cap button above
the stock cards.

The Price column's info tooltip and Methodology show the EOD date separately
from monthly factsheets. These are not live quotes. The main screen has no
market-price age widget or calendar-day warning.

Eligible company names in Portfolio Changes and Holdings History open their
Screener.in company page in a new tab. A small arrow marks linked names;
BSE-only, missing or historical-only ticker identities remain plain text.
To keep the mutual fund page active in Brave on Mac, hold Command while
clicking a company name (Ctrl-click on Windows/Linux). An ordinary click may
activate the new tab; the browser controls focus.

“Request another scheme” opens Gmail compose in a new tab, addressed to
`ailearnings610@gmail.com`, with the selected category in the subject and a
scheme-request message template. Gmail may ask the user to sign in first.

## Backend model

The backend runs as batch Python jobs: original AMC files → normalized holdings
JSON → movement/history datasets → the static website. Official NSE/BSE EOD
files are a separate daily branch joined by ISIN. There is no request-time
application API or database dependency for the current screener.

GitHub Actions runs validation and refresh jobs; merges to protected `main`
trigger Cloudflare publication. Monthly refreshes propose human-reviewed data
PRs. D09's EOD-only automatic merge path is integrated through PR #15; it
requires the scoped secret and repository auto-merge setting before it can
publish unattended. The operating board records setup and live proof.
Normalized history and website datasets are versioned in Git; raw sources stay local or in 30-day run artifacts until
durable archival is implemented. The current workflow triggers, evidence and
remaining backend work are owned by [the operating board](P0_AUTOMATION_KANBAN.md#backend-and-automation-snapshot).

## Supported categories

The website has Small Cap (13 schemes), Large Cap (5), Mid Cap (6), and Multi
Cap (6). Each category has independent movement aggregates and holdings history;
Small Cap remains the default. Direct links use, for example,
`index.html?category=multi_cap&view=holdings`.

The 17 additional schemes reuse combined ITI, TRUSTMF, Bank of India, Aditya
Birla Sun Life, Mahindra Manulife, and DSP workbooks already downloaded.
They add 78 scheme-months and 61 adjacent-month comparisons through November
2026. Coverage starts in June for ITI/TRUSTMF and August for the other four
AMCs. Earlier history remains unavailable, not zero. Large & Mid Cap is a
separate category and is not included; Bandhan remains blocked.

Stage the expansion without downloads or publication:

```bash
python3 stage_category_scheme_expansion.py --output-dir outputs/category-expansion
```

The source resolver checks `downloads/` before
`outputs/small-cap-expansion/downloads/`, verifies original manifest hashes,
rebases stale absolute paths only inside those roots, and rejects conflicting
copies. The report records selected files, archive members, sheets, and source
rows. See [the category plan](plans/add_large_mid_multi_cap_schemes.md) for the
scheme/source map and explicit source-selection options. This staging command
does not promote its outputs. Normal monthly refreshes retain all registered
categories through the canonical history.

## Publish the website

Production: [Mutual Fund Portfolio Movement Screener](https://mutual-fund-portfolio-screener.nikhileshjoshi610.workers.dev/).

Cloudflare's non-production build runs `npx wrangler preview`. The required
empty `previews` block in `wrangler.jsonc` enables branch previews; static
assets remain configured at the top level. Do not add production routes,
schedules, or stateful production bindings to that block.

The website is a static application. Its production release path is:

1. Push this repository to GitHub using `main` as the production branch.
2. Cloudflare's connected GitHub build starts automatically.
3. Cloudflare reads `wrangler.jsonc` and publishes the contents of `stocks-to-read-ui`.
4. Every later push to `main` becomes a new production release.

For a manual Cloudflare deployment, run `npx wrangler deploy` from the repository root.

Raw AMC downloads, generated Excel outputs, and raw exchange files are intentionally excluded from Git. The generated website datasets remain tracked because the static website needs them.

See [ROADMAP.md](ROADMAP.md) for the P0, reliability, and automation phases.

## Run a safe monthly refresh

Use the controller to run the complete monthly pipeline with already-downloaded
AMC files. Its default behavior stages and validates the results without
changing the live website data:

```bash
python3 run_data_refresh.py monthly --month 2026-11 --skip-download
```

The run report is written under `outputs/refresh/monthly-YYYY-MM/`. If every
stage succeeds, its status is `ready_for_publication` or `no_changes`.
Supplying `--publish` atomically replaces the live UI datasets, so it should
be used only after the staged report has been reviewed.

The run first creates `normalized_holdings.json`. That is the shared machine
layer for the website, optional Excel export, and future Supabase loading. On a
cloud runner, add `--skip-workbook`; this avoids the desktop-only Excel export
without changing the generated website data.

The manual GitHub workflow **Refresh monthly portfolios** uses the versioned
history under `data/`, downloads only the selected month, and opens a pull
request if the website data changed. It does not deploy from its temporary
branch; Cloudflare deploys after the reviewed pull request reaches `main`.

### Verify the monthly pipeline offline

```bash
python3 -m unittest discover -s tests -p test_monthly_refresh_end_to_end.py -v
```

These CI-safe tests generate synthetic shared-AMC XLSX/ZIP disclosures for all
30 schemes and run the real controller, normalization and both UI generators in
a temporary replica. They verify pre-launch blanks, explicit zero holdings,
ISIN review, incremental no-ops and safe rejection of missing sources or invalid
hashes/months. They do not contact AMCs or modify real downloads/website data.
The full suite runs with `python3 -m unittest discover -s tests -v`.
The separate browser date-policy unit tests run with
`node --test tests/test_market_data_freshness.cjs`; GitHub validation runs both.

## Download monthly portfolios

This is milestone 1 of the screener: fetch each AMC's original monthly Excel
portfolio disclosure and record exactly where it came from. It tracks:

- Invesco India Smallcap Fund
- ITI Small Cap Fund
- TRUSTMF Small Cap Fund
- Helios Small Cap Fund
- Abakkus Small Cap Fund
- Carnelian Small Cap Fund
- LIC MF Small Cap Fund
- Bank of India Small Cap Fund
- Union Small Cap Fund
- Mahindra Manulife Small Cap Fund
- PGIM India Small Cap Fund
- DSP Small Cap Fund
- Aditya Birla Sun Life Small Cap Fund

The seven added schemes are validated from `2026-08` through `2026-11`. Their
earlier history remains unavailable rather than zero, and their launch months
are preserved separately from the coverage start. Bandhan Small Cap Fund
remains excluded because its official dated posts do not expose a reliable
public workbook anchor.

## Run it

```bash
python3 -m pip install -r requirements.txt
python3 download_monthly_portfolios.py --month 2026-11
```

If `--month` is omitted, the previous calendar month is used. To run one
adapter while debugging:

```bash
python3 download_monthly_portfolios.py --month 2026-10 --fund invesco
python3 download_monthly_portfolios.py --month 2026-11 --fund carnelian
python3 download_monthly_portfolios.py --month 2026-11 --dry-run
```

Files are preserved unchanged under `downloads/YYYY-MM/<fund>/`. Every run
writes `downloads/YYYY-MM/manifest.json` with the source page, final download
URL, local path, byte count, SHA-256 checksum, and an overall run summary.
Dry runs write `manifest.dry-run.json`, so they cannot replace the audit
manifest from a real download.

The terminal reports each fund immediately as it is checked. At the end it
prints one of these overall results:

- `COMPLETE`: every selected portfolio was downloaded successfully.
- `PARTIAL`: some files succeeded, but one or more are pending or need attention.
- `FAILED`: no files succeeded and at least one source produced an error.

For a scheduled job that must return a non-zero exit code when a website or
adapter breaks, add `--strict`:

```bash
python3 download_monthly_portfolios.py --month 2026-11 --strict
```

## Track coverage across fund houses

Use `tracking/monthly_disclosure_tracker.xlsx` to pick the next fund house or
scheme and track it through to completion. The workbook has one row per scheme,
so a fund house can expand into as many scheme rows as needed.

- **Tracker:** all 59 AMFI-listed fund houses, with monthly links, category
  columns, status, blockers, and month coverage.
- **Summary:** live counts by status and category.
- **Guide:** how to add a scheme and what `Done` means.

`Done` means the scheme's monthly files download, normalize, and pass
validation. It does not mean every scheme from that fund house is covered.

## Status meanings

- `downloaded`: a real Excel file was downloaded and its signature validated.
- `not_published`: the official source is healthy, but that scheme/month is absent.
- `source_error`: the source changed, rejected the request, or returned a non-Excel file.

These distinctions matter for a monthly job: a disclosure that is not due yet
should not look like a broken scraper, and a broken scraper must never look like
"no portfolio changes".

Bandhan is intentionally matched at the **Small Cap scheme** level. Its generic
Portfolio Summary page sometimes shows a newer debt workbook, which is not a
valid substitute. Official dated Bandhan posts return HTTP 200 but expose no
public workbook anchor, and the encrypted browser attachment service remains
unresolved. If the scheme post exists but a public workbook cannot be resolved,
the adapter reports `source_error` rather than downloading the wrong workbook.

## Next milestone

The downloaded workbooks are the immutable input layer. The next layer should
normalize scheme sheets and compare two adjacent months by ISIN to produce:

1. new scrip additions,
2. quantity increases, and
3. quantity reductions/exits.

ISIN should be the primary key; company names are not stable enough by themselves.

## Build normalized holdings and the optional workbook

Build the reusable data layer directly from the original downloads:

```bash
python3 build_normalized_holdings_dataset.py --months 2026-09 2026-10
```

Then create the optional human-review workbook from that same data:

```bash
python3 build_consolidated_holdings_workbook.py \
  --normalized-input outputs/normalized_holdings.json
```

The workbook contains one checking sheet for each configured supported
scheme. Each sheet lists the security name, current ISIN, industry, and raw
monthly quantities. A zero holding displays as a dash. Months before a scheme
launched or before its validated coverage start remain blank and are not
treated as zero holdings. The workbook does not contain previous-ISIN notes,
review notes, quantity-change calculations, or change-type classifications;
those belong in the later screening layer. Bandhan remains excluded until a
reliable public workbook acquisition path is available.

The builder reads the original files without editing them. Same-name securities
whose ISIN changes are retained as one row and flagged for corporate-action
review instead of being silently classified as an exit plus a new purchase.

## Generate website movement data

```bash
python3 stocks-to-read-ui/generate_portfolio_movement_data.py \
  outputs/normalized_holdings.json \
  stocks-to-read-ui/portfolio_movement_data.js
```

## Build daily EOD market data

Daily price and market-cap data has a separate lifecycle from the monthly
portfolio comparisons. Generate it after the exchanges have published their
end-of-day files:

```bash
python3 build_daily_eod_market_data.py
```

The generator reads the current ISIN universe from
`stocks-to-read-ui/portfolio_movement_data.js`, uses NSE prices first and BSE prices only when an
ISIN has no NSE quote, and calculates full market capitalisation using issued
shares from the NSE/BSE interoperability security master. It writes:

- `stocks-to-read-ui/daily_eod_market_data.js`: the atomic daily UI payload;
- `market-data/manifest.json`: coverage, unmatched ISINs, and source hashes;
- `market-data/raw/YYYY-MM-DD/`: unchanged official source files.

The latest complete trading day is selected automatically, including across
weekends and exchange holidays. To reproduce a historical run:

```bash
python3 build_daily_eod_market_data.py --date 2026-12-08 --lookback-days 0
```

`ltp` is the exchange's final `LastPric` value. Market cap uses `ClsPric`, the
official closing price. A failed or incomplete download exits non-zero without
replacing the last good `daily_eod_market_data.js` snapshot.

The GitHub workflow **Refresh daily EOD market data** runs the focused EOD tests,
builds a candidate snapshot in an isolated staging directory, and applies the
same date, coverage, and unmatched-ISIN publication gates. It retains the
official exchange files, manifest, and run log as a 30-day workflow artifact.
When a valid changed snapshot exists, `publish_eod_pull_request.py` rechecks
current input identities, dates, coverage and the two-file diff. It creates an
immutable `automation/eod-<date>-<run>-<attempt>` branch and requests squash
auto-merge only for that exact PR head after protected `main`'s required checks.
Code and monthly holdings changes keep their normal review path.

The configured runs are 9:45 PM IST Monday-Friday (16:15 UTC), plus a daily
7:30 AM IST catch-up (02:00 UTC). Saturday catches late Friday files. GitHub
schedules are best effort; check/deploy completion is not guaranteed at an exact
clock time. Manual dispatch remains available from `main` only. The EOD date remains
available in the Price tooltip and Methodology if an update is delayed.

Duplicate dates, holidays and unchanged snapshots create no PR. A changed
candidate replaces earlier proposals only when their credential owner, managed
marker and exact EOD-only file list match; old PRs close without deleting their
branches or audit history. An unknown EOD proposal fails visibly for inspection
rather than silently suppressing new prices. If `main` advances during a build,
the job stops and the next run rebuilds from current inputs.

### Activate unattended EOD publication (D09)

PR #15 was approved and merged on 2026-12-28; integrated CI and the connected
Cloudflare production build passed. The scheduled workflow is on `main`, but
its publication preflight requires the following one-time setup. D09 in
[the operating board](P0_AUTOMATION_KANBAN.md) owns actual setup and live
changed-snapshot evidence; integration alone does not complete the task.

1. Create a [fine-grained personal access token](https://github.com/settings/personal-access-tokens/new)
   with **Only select repositories** set to `mutual-fund-portfolio-screener`.
   Grant **Contents: Read and write** and **Pull requests: Read and write**;
   metadata read access is automatic. No Administration or Workflows write
   permission is needed for daily data proposals. Set and record its expiry;
   renew the secret before expiry.
2. Store it as **EOD_AUTOMATION_TOKEN** in the repository's
   [Actions secrets](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/settings/secrets/actions).
   Paste it directly into GitHub, never chat or a repository file. The workflow
   uses it for checkout/push and PR/merge operations, so required CI can run
   without a daily bot-workflow approval. Missing/expired credentials fail;
   there is no `GITHUB_TOKEN` fallback.
3. In [repository settings](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/settings),
   enable **Allow auto-merge** and keep squash merging available. Preserve
   protected `main`: up-to-date required `test`, resolved conversations, and
   force-push/deletion restrictions. No branch-protection bypass is used.
4. After the secret and repository setting are configured, dispatch **Refresh
   daily EOD market data** from `main`. Verify a real changed snapshot through required
   CI, automatic merge, Cloudflare production deployment and the served EOD
   date. A successful no-op does not prove automatic publication. Continue
   observing scheduled runs, including a no-op/failure path, before closeout.

The run log, step summary and audit artifact expose failures. Use GitHub's
Actions notification preferences to receive failed-run notifications. No new
email/webhook service is configured. Check credential expiry, the run logs and
pending EOD PRs when investigating a missing morning update.

Offline verification (synthetic snapshots, real temporary Git remotes and
simulated GitHub responses; no network or production writes):

```bash
python3 -m unittest tests.test_daily_eod_market_data tests.test_eod_publication tests.test_daily_eod_workflow -v
```

Known source-to-exchange ISIN aliases (for example the S.P. Apparels source ISIN
mapped to its current exchange ISIN) and explicitly known unmatched securities
are recorded in the generated methodology and manifest coverage audit. Known
unmatched securities keep null prices rather than invented values. See
`docs/decisions/2026-12-25-expanded-market-data-coverage.md`.

Ticker lookup also reads `scheme_holdings_data.json` beside the movement input,
or the explicit `--holdings-data` path. Exact-ISIN exchange quotes and then the
security master supply ticker metadata for unchanged/history-only holdings.
This does not expand the movement-price coverage denominator or add holdings
price columns. Historical tickers are identified in tooltips; unavailable
quotes or tickers display `—` while stock rows and reported quantities remain.
Bosch's verified split/ISIN alias applies only from 23 December 2026; source
holdings quantities are never rewritten. TVS's matured preference share uses
its own ticker, never the ordinary-equity quote. The 99% price and market-cap
gates remain unchanged. See [the category/ticker decision](docs/decisions/2026-12-27-category-expansion-and-ticker-coverage.md).
