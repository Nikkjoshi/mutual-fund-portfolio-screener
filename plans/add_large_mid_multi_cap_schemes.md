# Add large-cap, mid-cap, and multi-cap schemes from existing raw disclosures

Status: Completed and released — all ten active tasks verified, including production
Last updated: 2026-12-27

Released on 2026-12-27 through [PR #10](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/10),
merged as `bbbb4984ff1837b1b6b55365800065384c27f090`. Required GitHub CI,
the connected Cloudflare preview, and the
[production build](https://dash.cloudflare.com/f991edfa9240f6cc56e7ffb866123915/workers/services/view/mutual-fund-portfolio-screener/production/builds/aa71da1e-c744-4b81-aec5-75d358700974)
passed. Production version: `361eb8bd-8ac7-476e-a5ee-07c5a9e66170`.
The [public Multi Cap holdings view](https://mutual-fund-portfolio-screener.nikhileshjoshi610.workers.dev/index.html?category=multi_cap&view=holdings)
and all seven other category/view combinations passed browser acceptance,
including ticker lookup and missing-field row retention, with no page errors.
All seven live website asset files matched the verified candidate by SHA-256.
The initial preview failure was resolved by adding the required empty
`previews` block; production settings and financial data were unchanged by
that hosting correction.

## Verified implementation checkpoint

C01a, C01b, and C04–C10 pass local acceptance. Offline staging provides
30 schemes (13/5/6/6), 78 added scheme-months, and 61 added comparisons.
All 5,105 added ISIN/quantity records were reconciled to original source cells;
Small Cap facts and original download hashes are unchanged. November's normal
monthly refresh retains all four categories. All 144 tests pass when supplied
the original AMC fixtures (no skips). Browser acceptance covers all eight
category/view combinations, navigation, ticker search, desktop/mobile,
local-file fallback, missing source states, and unavailable market fields.

C09 also resolves holdings tickers independently from quote coverage:
701/701 ticker identities, 604/608 priced/market-cap movement identities on
2026-12-24, four audited missing quotes, and no unexpected gaps. The user
approved retaining rows and quantities with `—` for unavailable fields.
The 99% gates and movement-only price scope are unchanged; see the
[category/ticker decision](../docs/decisions/2026-12-27-category-expansion-and-ticker-coverage.md).

C11 is complete: the 17-row tracker extension preserves
existing rows/styles/source links/dropdowns and recalculates the Summary;
README, manifest, and roadmap describe the implementation. Production
integration, deployment, asset checks, and live browser acceptance are verified
above. Large & Mid Cap is optional, not incomplete release work.

## Goal

Expand the screener from small-cap schemes to large-cap, mid-cap, and multi-cap
schemes using the raw AMC workbooks already downloaded under `downloads/`.
Where a combined AMC workbook already contains these scheme worksheets, no new
AMC download or scraping is required.

Deliver four category views in the existing website: Small Cap, Large Cap, Mid
Cap, and Multi Cap. Each category must offer the existing movement screener and
scheme holdings history, using only its own schemes. Keep Small Cap as the
default view and preserve its existing 13 supported schemes.

## First-release scope

| Category | New schemes | Available scheme-months | Expected supported schemes after release |
|---|---:|---:|---:|
| Small Cap | 0 | Existing coverage retained | 13 |
| Large Cap | 5 | 22 | 5 |
| Mid Cap | 6 | 28 | 6 |
| Multi Cap | 6 | 28 | 6 |
| **Total** | **17** | **78 new scheme-months** | **30** |

The inventory below is the candidate source map from the prior research. Task
C01a makes source resolution reproducible; each AMC task must verify its mapped
scheme-months against the original files before counting them as supported.
The 78 scheme-months should provide 61 adjacent-month scheme comparisons:
each scheme's first available month has holdings but no prior-month movement.

Large & Mid Cap is a distinct category. Its seven candidate schemes and 31
scheme-months are preserved below as an optional later extension, excluded from
the 17-scheme first release. Additional AMCs, history backfills, new AMC scraping,
Flexi Cap, index funds, and other categories are also outside this release.
EOD pricing for every holdings-history security, including securities absent
from all movement datasets, is a separate optional enhancement. The first
release retains the existing holdings quantities/ticker presentation.

## Already available in raw files

These schemes were found in combined AMC workbooks for June–November 2026.
All listed schemes have both October and November 2026 data available for the
current comparison window. Holdings extraction succeeded with the existing
row-parsing logic; the only known adjustment needed is DSP's August sheet/title
variation noted below.

### Large Cap (5 schemes, 22 scheme-months)

| AMC | Scheme | Raw sheet | Months available |
|---|---|---|---|
| Aditya Birla SL | Aditya Birla Sun Life Large Cap Fund | `BSLFEF` | Aug–Nov 2026 |
| Bank of India | Bank of India Large Cap Fund | `YB37` | Aug–Nov 2026 |
| DSP | DSP Large Cap Fund | `Large Cap` (Aug) / `LARGE` (Sep–Nov) | Aug–Nov 2026 |
| ITI | ITI Large Cap Fund | `ITILCF` | Jun–Nov 2026 |
| Mahindra Manulife | Mahindra Manulife Large Cap Fund | `MMF10` | Aug–Nov 2026 |

### Mid Cap (6 schemes, 28 scheme-months)

| AMC | Scheme | Raw sheet | Months available |
|---|---|---|---|
| Aditya Birla SL | Aditya Birla Sun Life Midcap Fund | `MIDCAP` | Aug–Nov 2026 |
| Bank of India | Bank of India Mid Cap Fund | `YB43` | Aug–Nov 2026 |
| DSP | DSP Mid Cap Fund | `MIDCAP` | Aug–Nov 2026 |
| ITI | ITI Mid Cap Fund | `ITIMID` | Jun–Nov 2026 |
| Mahindra Manulife | Mahindra Manulife Mid Cap Fund | `MMF07` | Aug–Nov 2026 |
| TRUSTMF | TRUSTMF Mid Cap Fund | `TMFMID` | Jun–Nov 2026 |

### Multi Cap (6 schemes, 28 scheme-months)

| AMC | Scheme | Raw sheet | Months available |
|---|---|---|---|
| Aditya Birla SL | Aditya Birla Sun Life Multi-Cap Fund | `ABSLMCF` | Aug–Nov 2026 |
| Bank of India | Bank of India Multi Cap Fund | `YB38` | Aug–Nov 2026 |
| DSP | DSP Multi Cap Fund | `Multicap Fund` (Aug) / `MULTICAP` (Sep–Nov) | Aug–Nov 2026 |
| ITI | ITI Multi Cap Fund | `ITIMCF` | Jun–Nov 2026 |
| Mahindra Manulife | Mahindra Manulife Multi Cap Fund | `MMF05` | Aug–Nov 2026 |
| TRUSTMF | TRUSTMF Multi Cap Fund | `TMFMCAP` | Jun–Nov 2026 |

### Bonus: Large & Mid Cap (7 schemes, 31 scheme-months)

This is a separate category from Large Cap and Mid Cap, also present in the
existing raw workbooks:

| AMC | Scheme | Raw sheet | Months available |
|---|---|---|---|
| Abakkus | Abakkus Large & Mid Cap Fund | `ABALM` | Aug–Nov 2026 |
| Aditya Birla SL | Aditya Birla Sun Life Large & Mid Cap Fund | `ADVG` | Aug–Nov 2026 |
| Bank of India | Bank of India Large & Mid Cap Fund | `YB04` | Aug–Nov 2026 |
| DSP | DSP Large & Mid Cap Fund | `Large & Mid Cap` (Aug) / `LARGE MIDCAP` (Sep–Nov) | Aug–Nov 2026 |
| ITI | ITI Large & Mid Cap Fund | `ITILMF` | Jun–Nov 2026 |
| Mahindra Manulife | Mahindra Manulife Large & Mid Cap Fund | `MMF14` | Aug–Nov 2026 |
| TRUSTMF | TRUSTMF Large & Mid Cap Fund | `TMFLRMCF` | Jul–Nov 2026 |

## Not available in current raw files

- Invesco, LIC, Union, PGIM, Helios, and Carnelian raw files contain only their
  small-cap scheme. Other categories would require new AMC downloads.
- Bandhan has no workbook available because its adapter is currently blocked.
- TRUSTMF and Abakkus have no pure Large Cap scheme in the raw workbooks.
- Abakkus has no pure Mid Cap or Multi Cap scheme; it has only Large & Mid Cap
  among these categories.
- ABSL, Bank of India, DSP, Mahindra Manulife, and Abakkus history in the raw
  files starts in August 2026. ITI and TRUSTMF go back to June 2026.

## Scope exclusions and quirks

- Bank of India `YB31` and `YB33` are closed-ended **Mid Cap Tax Fund** ELSS
  schemes; do not map them to the open-ended Mid Cap Fund category.
- Nifty Midcap 150 index products, Focused Funds, Flexi Cap Funds, Value Funds,
  and sectoral schemes are separate categories and are not included above.
- DSP August workbook uses different sheet names and labels its Multi Cap sheet
  `DSP Multi Cap Fund (Ex DSP Multi Cap Fund)`. Add a scheme-title alias when
  registering that scheme-month.
- Bank of India's existing parser reads the `Index` worksheet using the scheme
  display name, but currently enables this lookup only for key `boi`. Generalize
  the lookup before relying on it for the three new BOI scheme keys.

## Implementation constraints

- Resolve sources by the deterministic rule below, implemented in C01a before
  onboarding other AMCs. Record the selected path, original manifest entry,
  SHA-256, archive member, worksheet, and source row. Missing files or conflicting
  versions are visible blockers, not a reason to silently redownload or choose
  the first file in a folder.
- Separate scheme identity from download identity. Multiple schemes must reuse
  one verified AMC file and its existing manifest entry, even when that entry is
  named for the AMC's Small Cap scheme. Do not fabricate a separate successful
  download record for every worksheet or rewrite the original raw manifests.
- Give every new scheme a stable, unique key and explicit category, for example
  `iti_large_cap` / `large_cap`. Preserve current Small Cap keys and labels;
  AMC-only output names cannot identify several schemes from the same AMC.
  Generated lookup keys and optional Excel tab names must also be unique, with
  tab names respecting Excel's 31-character limit.
- Carry category metadata through normalized definitions, generated movement
  and holdings data, and the browser. Retain support for existing Small Cap
  normalized inputs and the established optional workbook input path. Do not
  introduce a database or a broad connector rewrite for this release.
- Validate scheme identity and reporting month for every new scheme. Match
  explicitly configured worksheet/title aliases, including DSP August, without
  relaxing wrong-scheme, ambiguous-workbook, or wrong-month rejection. BOI's
  current Index lookup is restricted to key `boi`; make it reusable by the new
  BOI schemes rather than assuming their new keys already activate it.
- Preserve coverage-start month separately from actual launch month. Do not
  infer a launch date from the first local file. Before coverage starts, values
  remain unavailable; within required coverage, missing or failed parsing blocks
  publication. A first holdings month must never become a synthetic new buy.
- Generate category-specific stock aggregates, movement statuses, trend bars,
  counts, scheme lists, and coverage messages. Filtering scheme chips after
  summing all categories would produce incorrect category totals and statuses.
- Reuse one website shell with selectable, directly linkable category views;
  separate duplicated HTML applications are unnecessary. A category switch must
  update both Movement and Holdings, reset invalid scheme/month selections,
  and retain supported search/filter behavior. The scheme category selector is
  independent of the stock market-cap filter already in the screener.
- Reuse the daily EOD process for the union of movement ISINs across all four
  categories and supported comparison months. Expanding category coverage is
  required; adding holdings-only securities to the pricing denominator is not
  required for this release. Preserve existing coverage and publication gates,
  including review of newly unmatched movement ISINs. Holdings tickers may use
  available metadata; retain the existing unavailable marker where absent.
  Do not add holdings price columns or require a ticker for every historical
  holding as part of this feature.
- Onboarding must work with network access disabled and must not write to
  canonical history or tracked website data. Official exchange-file acquisition
  for the separate EOD stage can use its existing process. New AMC acquisition
  and enabling new schedules are outside this plan.

### Deterministic raw-source resolution

1. Resolve the scheme's shared AMC source and reporting month against two
   configured roots, in order: `downloads/`, then
   `outputs/small-cap-expansion/downloads/`. Check the corresponding original
   manifest in each root before selecting the file.
2. Resolve file candidates within the configured roots using the source's
   month, AMC folder, and manifest filename. Old absolute manifest paths are
   provenance hints, not authority to read an unrelated checkout. Resolve
   symlinks and verify that the selected file remains inside a configured root.
   Do not rewrite original manifests to repair paths.
3. Verify each present candidate's SHA-256 against its own manifest and require
   a valid workbook/archive. A missing root or missing file permits fallback to
   a verified copy in the other root; record the fallback and missing location
   in the staging report. A present corrupt file, missing checksum, or checksum
   mismatch blocks that source and must not be silently bypassed.
4. If both roots contain verified copies with the same SHA-256, select the
   `downloads/` copy and record both as duplicates. If the verified copies have
   different hashes, stop for an explicit selection of the intended version;
   record the chosen hash, source manifest, and reason in the candidate report.
   Never choose a different version just because one folder has higher priority.
5. If neither root provides the required verified file, report the affected
   scheme-months as blocked. Implement these cases and an outside-root path
   fixture in C01a; repeated offline runs must select the same source bytes.

## Delivery and evidence

This document is the single requested planning file; the inventory and task
breakdown stay together. Record each
task's outcome and evidence here when its acceptance checks pass.

Use a dedicated staging directory such as `outputs/category-expansion/` for
candidate normalized holdings, the generated site, and a machine-readable
report. The report should identify selected source roots, schemes, coverage,
reconciliations, original-file hashes, and blocking errors. Preserve the current
13-scheme Small Cap baseline for comparison. Register any new important pipeline
files in `PROJECT_MANIFEST.yaml` when they are implemented, including executable
headers with purpose, inputs, outputs, and run commands.

Financial-data work follows the project's `$safe-change-loop`: prepare and
verify staged candidates first, then use the canonical-integration and production
release boundaries defined by that skill and the user's existing authorization.
Planning alone does not authorize canonical replacement or publication.
Ordinary code and documentation changes use the existing PR and required-CI
workflow. Do not enable new automations as part of this feature.

### Shared-code ownership and integration

- One integration owner controls edits to the shared scheme registry,
  `OUTPUT_SCHEME_NAMES`, source resolution, generators, shared tests, and the
  final combined candidate. The UI owner controls the website shell and browser
  behavior. Record the actual owners when implementation starts.
- C01a records an initial contract checkpoint with stable scheme/category IDs,
  category-scoped movement aggregates, holdings lookup structure, coverage and
  error behavior, and a representative generated fixture. C01b can start from
  this fixture before C01a's full ITI validation finishes. Later contract changes
  require coordinated consumer and fixture updates rather than independent edits.
- Combine ITI Large, Mid, and Multi Cap into one data task and one branch. The
  former C02 and C03 are absorbed into C01a; C04–C11 retain their original IDs.
- C04–C08 are independent in source data after C01a's reusable data path passes,
  but share implementation files. Integrate their mappings and focused checks
  one AMC at a time through the integration owner. Research or verification can
  overlap; do not assume unrestricted concurrent edits or conflict-free branches.
  A per-AMC configuration-file redesign is optional, not a prerequisite.
- AMC data acceptance does not wait for C01b. Verify generated outputs and
  source reconciliation independently, then run the combined browser acceptance
  in C11. C01b must pass before release.

### Controlled tracker update at closeout

The binary tracker has no existing generator in this repository. Assign its
update to the integration owner in C11; a controlled manual workbook edit or a
one-off script is sufficient. A permanent tracker generator is not required.
Preserve a backup, add or update exactly the 17 selected scheme rows without
duplicates, and verify unique IDs, category flags, source hyperlinks, coverage
dates, and status. Extend table/filter ranges and Summary formulas as needed;
recalculate and inspect Tracker, Summary, and Guide. Preserve all existing
scheme rows, formulas, formatting, and Bandhan's blocked status. Set each added
scheme to `Done` only after its data and staged UI acceptance pass, and retain
the verification evidence with the closeout.

## Task order

| ID | Usable result | Genuine prerequisite |
|---|---|---|
| C01a | ITI Large, Mid, and Multi Cap generate verified offline category datasets | None |
| C01b | Website categories display the staged data in both views | C01a contract checkpoint; complete ITI candidate for final acceptance |
| C04 | TRUSTMF Mid Cap and Multi Cap generate verified category data | C01a reusable data path |
| C05 | BOI Large Cap, Mid Cap, and Multi Cap generate verified category data | C01a reusable data path |
| C06 | ABSL Large Cap, Midcap, and Multi-Cap generate verified category data | C01a reusable data path |
| C07 | Mahindra Large Cap, Mid Cap, and Multi Cap generate verified category data | C01a reusable data path |
| C08 | DSP's three categories generate verified data across the August variation | C01a reusable data path |
| C09 | Movement securities in every category join an audited EOD snapshot | C01a; C04–C08 for final coverage |
| C10 | A monthly refresh preserves all four categories and their history | C01a; C04–C08 for final proof |
| C11 | The verified 30-scheme website is integrated, released, and closed out | C01b, C04–C10 |

There are ten active tasks. C01b can proceed from C01a's contract checkpoint;
C04–C08 need its verified reusable data path, not finished UI navigation. C09
and C10 can start against the ITI candidate and finish after all AMC data tasks.
Use the shared-code ownership rules above when integrating otherwise independent
AMC work. Each task must demonstrate its own verifiable result before release.

## Tasks

### C01a — Generate all three ITI categories from the existing raw files

- **Outcome:** One offline staging command reads ITI's six June–November
  workbooks and produces validated normalized history, movement data, and
  holdings data for ITI Large Cap (`ITILCF`), Mid Cap (`ITIMID`), and Multi Cap
  (`ITIMCF`), alongside the preserved Small Cap baseline. It also produces the
  reusable source-resolution audit and representative category payload fixture.
- **Why it matters:** Three schemes from one file prove that the downloaded
  data can serve every requested category without repeating acquisition work.
- **Feedback:** Tests shared source mapping, stable identities, category-scoped
  aggregates, generator compatibility, and deterministic source selection before
  extending the same path to other AMCs.
- **Verification:** Reconcile one ISIN/quantity per scheme per month and one
  latest movement per scheme. Run the source-root fallback, identical-copy,
  conflicting-version, outside-root, checksum, wrong-sheet, and wrong-month
  cases; repeat staging with network access disabled. Inspect generated values
  directly without waiting for website navigation.
- **Acceptance:** First record the contract checkpoint and fixture described
  above so C01b can begin. The completed ITI candidate has 18 valid scheme-months
  and 15 adjacent comparisons, distinct scheme/category identifiers in both
  datasets, no cross-category aggregation, and no first-month synthetic buys.
  All 13 Small Cap schemes retain their previous quantities and coverage;
  existing normalized/workbook input paths remain supported. Source selection
  follows the documented root/hash rules and preserves original manifests.
  Missing active data blocks the candidate; unavailable history stays blank.
  Offline reruns reproduce data apart from declared timestamps and modify no
  raw, canonical, or tracked generated files. Document source roots and explicit
  scheme selection; the old Small Cap staging command must not silently trigger
  downloads for this path. ITI's three schemes use one implementation branch.
- **Blocked by:** None.
- **Risk/gate:** Stage financial outputs only; use the shared delivery rules.

### C01b — Browse the staged categories through the existing website

- **Outcome:** The category shell consumes the agreed payload and lets users
  switch between Small Cap and the three ITI category examples in Movement and
  Holdings, with working category links and existing search/filter behavior.
- **Why it matters:** Users need a consistent way to reach each category's
  portfolios and understand which schemes are being compared.
- **Feedback:** Tests the consumer side of the contract, category selection,
  invalid scheme/month resets, and navigation without holding up AMC data work.
- **Verification:** Begin with C01a's generated fixture; verify the completed
  ITI candidate in a browser before acceptance. Exercise direct links, reload,
  back/forward, category/view changes, scheme/month controls, search, and a
  missing or malformed dataset on desktop and mobile layouts.
- **Acceptance:** Small Cap remains the default. All four category views show
  only their own schemes, totals, trends, and coverage; ITI's three new schemes
  work in both views. Invalid selections reset to valid category selections,
  empty and unavailable states remain visible, local-file fallback works, and
  errors do not silently show another category's data. Category navigation stays
  separate from the stock market-cap filter. Shared contract changes are
  coordinated with the integration owner.
- **Blocked by:** C01a contract checkpoint and fixture to begin; completed ITI
  candidate for final browser acceptance.

### C04 — Generate TRUSTMF Mid Cap and Multi Cap from the same raw files

- **Outcome:** TRUSTMF Mid Cap (`TMFMID`) and Multi Cap (`TMFMCAP`) are present
  in their category's staged movement and holdings datasets for June–November.
- **Why it matters:** A second AMC makes comparison across funds useful in both
  categories without another download source.
- **Feedback:** Tests the shared source mapping and cross-AMC aggregation rather
  than relying on the first AMC's layout.
- **Verification:** Reconcile one source ISIN/quantity per scheme per month;
  inspect each category's latest generated movement and holdings lookup. Browser
  verification follows in C11 after C01b is ready.
- **Acceptance:** Twelve valid scheme-months and ten adjacent comparisons;
  percent scaling matches the workbook; TRUSTMF Small Cap remains unchanged.
  The optional `TMFLRMCF` scheme is not accidentally registered or displayed.
- **Blocked by:** C01a reusable data path; shared registry edits integrate
  through the integration owner. C01b is not a data-acceptance prerequisite.
- **Risk/gate:** Stage financial outputs only; use the shared delivery rules.

### C05 — Add all three BOI categories with correct Index selection

- **Outcome:** BOI Large Cap (`YB37`), Mid Cap (`YB43`), and Multi Cap (`YB38`)
  generate category-specific movement and holdings data for August–November.
- **Why it matters:** Correct worksheet selection lets one combined BOI file
  expand three categories reliably.
- **Feedback:** Tests generalized BOI Index lookup and whether similarly named
  tax-saving schemes can be rejected rather than selected by accident.
- **Verification:** Reconcile one ISIN/quantity for every scheme-month, check
  scheme titles and statement dates, and try a fixture pointing to `YB31` or
  `YB33` instead of the open-ended Mid Cap Fund.
- **Acceptance:** Twelve valid scheme-months and nine adjacent comparisons;
  June/July remain unavailable and August produces no false first-month buy.
  Wrong or ambiguous Index entries and the closed-ended tax funds fail visibly;
  BOI Small Cap's existing source-name and corporate-action handling still works.
- **Blocked by:** C01a reusable data path; shared registry edits integrate
  through the integration owner. C01b is not a data-acceptance prerequisite.
- **Risk/gate:** Stage financial outputs only; use the shared delivery rules.

### C06 — Add all three ABSL categories from the existing archives

- **Outcome:** ABSL Large Cap (`BSLFEF`), Midcap (`MIDCAP`), and Multi-Cap
  (`ABSLMCF`) generate their own staged category datasets for August–November.
- **Why it matters:** Reusing ABSL's combined archives adds three portfolios
  without maintaining additional download logic.
- **Feedback:** Tests archive-member selection when several requested schemes
  share an archive and sheet names may resemble those in other workbooks.
- **Verification:** Reconcile one source ISIN/quantity per scheme-month,
  preserving the archive/member/sheet/row trail; inspect all three generated
  category datasets and reject an ambiguous or wrong-scheme archive fixture.
  Browser verification follows in C11 after C01b is ready.
- **Acceptance:** Twelve valid scheme-months and nine adjacent comparisons;
  identity and month checks select the intended workbook, original ZIP hashes
  remain unchanged, and ABSL Small Cap still reproduces its baseline.
- **Blocked by:** C01a reusable data path; shared registry edits integrate
  through the integration owner. C01b is not a data-acceptance prerequisite.
- **Risk/gate:** Stage financial outputs only; use the shared delivery rules.

### C07 — Add all three Mahindra categories from the existing workbooks

- **Outcome:** Mahindra Large Cap (`MMF10`), Mid Cap (`MMF07`), and Multi Cap
  (`MMF05`) generate their own staged category datasets for August–November.
- **Why it matters:** These holdings broaden each comparison using files already
  available locally.
- **Feedback:** Tests whether source identity, column detection, and percentage
  units remain correct across three worksheets in Mahindra's combined file.
- **Verification:** Reconcile one source ISIN/quantity per scheme-month and a
  percentage value for each scheme; inspect the latest generated movement and
  history. Browser verification follows in C11 after C01b is ready.
- **Acceptance:** Twelve valid scheme-months and nine adjacent comparisons;
  date/title mismatches and missing active sheets block staging. Small Cap
  remains unchanged, and the task requires no live AMC catalogue request.
- **Blocked by:** C01a reusable data path; shared registry edits integrate
  through the integration owner. C01b is not a data-acceptance prerequisite.
- **Risk/gate:** Stage financial outputs only; use the shared delivery rules.

### C08 — Add all three DSP categories across the August naming change

- **Outcome:** DSP Large Cap, Mid Cap, and Multi Cap generate movement and
  holdings data for August–November, including the documented August
  worksheet/title variations. Browser verification follows in C11 after C01b.
- **Why it matters:** Explicit aliases preserve usable history when an AMC
  changes worksheet labels between months.
- **Feedback:** Tests that aliases handle a documented variation without
  accepting a different scheme or an ambiguous archive member.
- **Verification:** Reconcile one ISIN/quantity per scheme-month. Specifically
  exercise August `Large Cap` and `Multicap Fund`, the recorded Multi Cap title,
  September–November mappings, and negative wrong-title/wrong-month fixtures.
- **Acceptance:** Twelve valid scheme-months and nine adjacent comparisons;
  aliases are explicit, scoped to their actual evidence, and applied to archive
  selection as well as worksheet/title validation. DSP Small Cap still matches
  its baseline, with no broad substring fallback accepting another product.
- **Blocked by:** C01a reusable data path; shared registry edits integrate
  through the integration owner. C01b is not a data-acceptance prerequisite.
- **Risk/gate:** Stage financial outputs only; use the shared delivery rules.

### C09 — Price movement securities across all four categories

- **Outcome:** One staged daily EOD payload covers the union of movement ISINs
  across all four categories and comparison months, with consistent prices and
  dates for the same ISIN wherever it appears.
- **Why it matters:** Newly added portfolios need the same price context as
  Small Cap to make the screener useful.
- **Feedback:** Measures the actual expanded ISIN universe and identifies
  legitimate unmatched securities before publication.
- **Verification:** Compare the EOD input universe with the union of every
  category's generated movement ISINs, including earlier supported comparisons.
  Rebuild from official exchange files through the existing process; inspect a
  shared ISIN across categories, a movement security without a quote, and a
  holdings-only security that is outside the required pricing universe.
- **Acceptance:** The final universe includes movements from the complete
  30-scheme configuration and deduplicates by ISIN. Quotes agree across
  categories and missing quotes remain null and visible. Retain both 99% price
  and market-cap minimums and the existing regression/exception policy; new
  unmatched movement ISINs block publication until resolved or reviewed under
  that policy, without lowering either minimum. The weekday EOD workflow reads
  the new contract and reproduces the union; same-date/no-change handling must
  not hide newly added movement ISINs. No holdings-only pricing requirement,
  holdings price columns, or new schedule is introduced. Missing holdings
  tickers retain the current unavailable marker.
- **Blocked by:** C01a to begin; C04–C08 for the final movement-universe check.
- **Risk/gate:** Stage market data and audit changes; use the financial-data
  integration boundary before replacing the current snapshot or exception list.

### C10 — Reproduce all categories through the normal monthly refresh

- **Outcome:** A non-publishing refresh of a known local month regenerates all
  four categories and preserves previous history, using the same combined files
  and cloud-safe mode as the established monthly pipeline.
- **Why it matters:** The extra categories must survive the next refresh without
  needing a separate manual rebuild.
- **Feedback:** Tests monthly history merging, completeness checks, and the
  assumption that one AMC acquisition can supply several registered schemes.
- **Verification:** Run the controller for November with existing downloads,
  `--skip-download`, `--skip-workbook`, and candidate normalized history. Compare
  category datasets with the independently staged result. Use a temporary
  fixture to remove one active category sheet and repeat the run.
- **Acceptance:** All 17 new schemes survive the month replacement without
  duplicates or loss of historical coverage; one missing active scheme-month
  blocks the whole candidate before publication. A repeat run reports semantic
  no-change. A temporary-root test using recorded adapter responses demonstrates
  one acquisition per existing AMC source and regeneration for every dependent
  scheme; it requires no live request or new adapter. The existing manual
  monthly workflow stages every required output under the chosen contract.
  The optional Excel review export has distinct valid sheet names and correct
  coverage blanks, without becoming necessary for the cloud data path.
- **Blocked by:** C01a to begin; C04–C08 for the complete refresh proof.
- **Risk/gate:** Use temporary outputs and candidate history; canonical history,
  raw manifests, live website datasets, and enabled schedules remain protected.

### C11 — Integrate and release the verified four-category website

- **Outcome:** Users can open Small Cap, Large Cap, Mid Cap, and Multi Cap on
  the production website and use both views with the validated scheme set.
- **Why it matters:** The feature delivers value only when users can inspect
  reliable category comparisons on the website they already use.
- **Feedback:** Confirms the combined data, UI, recurring refresh, and deployed
  static assets work together beyond the individual staged slices.
- **Verification:** Rebuild the combined candidate from original files; reconcile
  all extracted new ISIN/quantity rows to their source cells, confirm the
  13/5/6/6 scheme counts, 78 new scheme-months, and 61 adjacent comparisons,
  and run the relevant data, archive, category, refresh, and EOD tests plus the
  full suite. Review desktop/mobile category links, both views, first covered
  months, search/filter behavior, local-file fallback, and missing-data states.
  Verify the integrated build and the live category links after release.
- **Acceptance:** No unexplained Small Cap quantity/coverage changes, no
  cross-category aggregates, no incomplete active month, and no unexplained
  market-data coverage regression. Generated JSON and JS fallback agree; raw
  hashes are preserved. Perform the controlled tracker update described above:
  preserve a backup, verify exactly 17 distinct selected scheme rows and their
  IDs/category/coverage fields, recalculate Summary, and preserve existing rows
  and workbook behavior. A manual edit or one-off script is sufficient. Mark
  added rows `Done` only after source, normalization, validation, and staged UI
  acceptance. Update README, manifest,
  roadmap or the relevant board after explicit feature approval/completion;
  record only material decisions in `docs/decisions/`. Include the final source
  map, category/identity contract, run commands, and verification evidence.
  Keep Large & Mid Cap and Bandhan visibly outside supported first-release
  coverage. Preserve handoffs unless their owner authorizes a change.
- **Blocked by:** C01b and C04–C10.
- **Risk/gate:** Follow `$safe-change-loop` for canonical integration and
  production release. Prepare the reviewable candidate and rollback baseline
  before the applicable approval boundary; a push to `main` deploys production.

## Optional follow-up — Large & Mid Cap

If separately requested, add the seven schemes listed in the bonus inventory as
their own `large_mid_cap` category. Reuse the verified source/identity/category
contract, validate the 31 candidate scheme-months and DSP August aliases, expand
the market-data universe, and verify the category through the same staging and
release process. Do not count this follow-up as unfinished first-release work.
