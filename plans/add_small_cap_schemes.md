# Add small-cap schemes to the website

Status: Integrated on `feat/add-small-cap-schemes`; production release awaiting explicit approval
Last updated: 2026-12-25
Target validation window: 2026-08 through 2026-11

## Goal

Expand the website beyond its six currently generated schemes by adding as many
of the requested small-cap schemes as can be sourced and validated reliably.
Preserve official AMC files, keep unavailable history distinct from zero
holdings, and record AMC-level disclosure locations so they can be reused for
large-cap, mid-cap, multi-cap, and other schemes later.

## Scope

Requested schemes:

1. Invesco India Smallcap Fund — already supported; no implementation task.
2. ITI Small Cap Fund — already supported; no implementation task.
3. Bandhan Small Cap Fund — existing adapter is blocked by its encrypted
   attachment service; handle through a separate feasibility task.
4. Bank of India Small Cap Fund.
5. Union Small Cap Fund.
6. Mahindra Manulife Small Cap Fund.
7. LIC MF Small Cap Fund.
8. PGIM India Small Cap Fund.
9. DSP Small Cap Fund.
10. Aditya Birla Sun Life Small Cap Fund.

## Non-negotiable behavior

- Preserve original AMC downloads under `downloads/` without modifying them.
- Use only official AMC disclosures and record their provenance.
- Never convert a missing or unavailable scheme-month into a zero holding.
- Do not mark a tracker row `Done` until download, normalization, validation,
  and staged website generation all pass.
- Do not hand-edit generated website datasets.
- Do not publish an incomplete supported month.
- Keep `launch_month` for actual scheme launches. Use a separate coverage-start
  concept when an older scheme is intentionally onboarded with partial history.

## Parallel-work coordination

Use a separate branch or worktree for each implementation task. Agents may run
the source-research tasks in parallel immediately. After Task T02 lands, Tasks
T03 through T08 may run in parallel.

To reduce conflicts and protect shared data:

- Only the integration owner edits `tracking/monthly_disclosure_tracker.xlsx`.
  Research agents return exact URLs and evidence to the integration owner.
- Scheme branches may add connector, parser, and focused test changes, but must
  not overwrite `data/normalized_holdings.json` or publish website data.
- Scheme branches may download official files for verification, but the final
  canonical regeneration happens only in Task T10.
- Every agent must inspect the current versions of shared registry files before
  editing them and must preserve unrelated changes.
- If a source cannot be automated reliably, keep the failure visible and return
  evidence. Do not substitute a manual or unofficial file silently.

## Dependency frontier

```text
T01 source map ──> T02 first vertical slice / coverage start
                         ├──> T03 Aditya Birla
                         ├──> T04 Bank of India
                         ├──> T05 Union
                         ├──> T06 Mahindra Manulife
                         ├──> T07 PGIM India
                         └──> T08 DSP

T01 ──> T09 Bandhan feasibility

T02-T08 + T09 decision ──> T10 integration and release
```

## Tasks

### T01 — Establish reusable disclosure sources

- **Outcome:** Record the official AMC landing page, direct disclosure source,
  exact scheme name, discovery method, workbook format, relevant sheet, launch
  month, and availability for 2026-08 through 2026-11 for all eight remaining
  AMCs.
- **Why it matters:** Reliable source knowledge prevents connectors from being
  built against temporary, incorrect, or non-scheme-specific links.
- **Feedback:** Identifies straightforward sources, API/browser-dependent
  sources, and sources that cannot yet be automated.
- **Verification:** Resolve all four month labels or URLs and inspect at least
  one downloaded workbook from each AMC for scheme and column structure.
- **Acceptance:** The integration owner has exact URLs and evidence for every
  AMC; each scheme has a recommended connector approach and a documented
  blocker when applicable; no scheme is marked `Done`.
- **Blocked by:** None.
- **Parallel note:** Research can be divided into four read-only packets:
  Aditya Birla + DSP, Bank of India + LIC, Union + Mahindra Manulife, and PGIM +
  Bandhan.

### T02 — Display the first new scheme with partial-history safety

- **Outcome:** Use LIC MF Small Cap Fund as the provisional tracer scheme, or
  substitute the lowest-friction source identified by T01. Download four
  months, normalize them, generate both website datasets, and display the
  scheme on a staged website.
- **Why it matters:** One complete path tests the onboarding design before it is
  repeated across multiple AMCs.
- **Feedback:** Tests whether an established scheme can begin tracked coverage
  in 2026-08 without misrepresenting earlier website months as zero or claiming
  the scheme launched in 2026-08.
- **Verification:** Reconcile one ISIN and reported quantity per month against
  the original AMC workbooks; run focused tests; exercise the staged scheme
  selector, coverage table, holdings history, and movement view.
- **Acceptance:** Four original files and audit records exist; all four months
  parse successfully; earlier months are unavailable rather than zero; source
  errors and not-published states remain distinct; staged website checks pass.
- **Blocked by:** T01.
- **Risk/gate:** Financial and canonical data. Work with staged outputs first.
  Require an explicit integration decision before updating canonical history;
  do not publish from this task.

### T03 — Add Aditya Birla Sun Life Small Cap Fund end to end

- **Outcome:** The scheme works from official disclosure discovery through
  staged website display for four consecutive months.
- **Why it matters:** It adds another established portfolio to the comparison
  set.
- **Feedback:** Tests the Aditya Birla disclosure catalogue and scheme-selection
  logic across months.
- **Verification:** Resolve and parse four disclosures, reconcile a sample ISIN,
  and verify both staged website views.
- **Acceptance:** Raw files and provenance are preserved; all four scheme-months
  parse; missing data stays unavailable; connector and parser failure tests pass.
- **Blocked by:** T01 and T02.
- **Risk/gate:** Stage outputs only; T10 owns canonical integration and release.

### T04 — Add Bank of India Small Cap Fund end to end

- **Outcome:** Bank of India holdings and movements appear for the validated
  months in the staged website.
- **Why it matters:** It adds another independent portfolio to stock-level
  consensus signals.
- **Feedback:** Tests whether the investor-corner source exposes stable monthly
  files and a consistently identifiable small-cap sheet.
- **Verification:** Four-month download and parse, one source reconciliation,
  focused tests, and staged UI smoke checks.
- **Acceptance:** Provenance, coverage, generated output, and visible failure
  behavior all pass without treating unavailable data as zero.
- **Blocked by:** T01 and T02.
- **Risk/gate:** Stage outputs only; T10 owns canonical integration and release.

### T05 — Add Union Small Cap Fund end to end

- **Outcome:** Union becomes selectable in holdings and eligible month-on-month
  comparisons for its validated coverage window.
- **Why it matters:** A wider scheme set makes repeated additions and reductions
  more informative.
- **Feedback:** Tests Union's monthly archive, file naming, and workbook layout
  across adjacent months.
- **Verification:** Resolve and parse four files, reconcile a sample holding,
  run focused tests, and verify staged website coverage.
- **Acceptance:** All required scheme-months parse; unavailable months remain
  blank/excluded; source changes produce a visible failure.
- **Blocked by:** T01 and T02.
- **Risk/gate:** Stage outputs only; T10 owns canonical integration and release.

### T06 — Add Mahindra Manulife Small Cap Fund end to end

- **Outcome:** Mahindra Manulife is included throughout the staged download,
  normalization, generation, and website path.
- **Why it matters:** It expands coverage without requiring manual website data
  editing.
- **Feedback:** Tests discovery within the AMC's combined mandatory-disclosures
  page and whether links remain stable across months.
- **Verification:** Four months resolve and parse; one ISIN is reconciled; the
  staged UI and failure paths are exercised.
- **Acceptance:** The connector distinguishes not-published data from source
  failure and the website reports correct month availability.
- **Blocked by:** T01 and T02.
- **Risk/gate:** Stage outputs only; T10 owns canonical integration and release.

### T07 — Add PGIM India Small Cap Fund end to end

- **Outcome:** PGIM holdings and month-on-month movements appear on the staged
  website.
- **Why it matters:** It broadens the scheme universe used for stock-level
  signals.
- **Feedback:** Tests whether PGIM's dedicated portfolio archive provides stable
  historical links and consistent workbook structure.
- **Verification:** Four downloads, parser checks, one source reconciliation,
  focused tests, and staged browser verification.
- **Acceptance:** All expected scheme-months parse and missing or changed source
  structures fail visibly.
- **Blocked by:** T01 and T02.
- **Risk/gate:** Stage outputs only; T10 owns canonical integration and release.

### T08 — Add DSP Small Cap Fund end to end

- **Outcome:** DSP becomes available in scheme holdings and eligible monthly
  comparisons.
- **Why it matters:** It adds a major established scheme to the comparison set.
- **Feedback:** Tests DSP's disclosure catalogue or API and its historical-file
  behavior.
- **Verification:** Four-month source resolution, parsing, one source
  reconciliation, focused tests, and staged UI verification.
- **Acceptance:** Historical files are handled consistently and source changes
  produce a specific, visible error rather than incomplete data.
- **Blocked by:** T01 and T02.
- **Risk/gate:** Stage outputs only; T10 owns canonical integration and release.

### T09 — Resolve or formally defer Bandhan

- **Outcome:** Either obtain and parse four official Bandhan workbooks or retain
  a precise blocked status with reproducible evidence and a next experiment.
- **Why it matters:** Work on Bandhan should stop unless its encrypted attachment
  service can be resolved reliably and repeatably.
- **Feedback:** Determines whether Bandhan can join the automated pipeline
  without manual downloads or unofficial substitutes.
- **Verification:** Exercise the official scheme posts and encrypted attachment
  service for 2026-08 through 2026-11.
- **Acceptance:** A working staged scheme passes the ordinary source, parser, and
  website checks, or the exact blocker is documented and other tasks remain
  unblocked.
- **Blocked by:** T01.
- **Risk/gate:** Do not weaken workbook validation or use a different scheme's
  generic portfolio as a substitute.

### T10 — Integrate, review, and release the viable schemes

- **Outcome:** Every viable new scheme is incorporated into canonical generated
  data and, after separate release approval, the production website.
- **Why it matters:** Connectors create user value only after the added funds can
  be compared reliably on the website.
- **Feedback:** Tests cross-scheme completeness, data volume, UI usability,
  recurring refresh behavior, and integration conflicts from parallel work.
- **Verification:** Merge scheme changes in a controlled order; run the complete
  test suite and a staged refresh; inspect scheme counts, coverage messages,
  filters, holdings tables, and representative source reconciliations.
- **Acceptance:** At least five new schemes appear; all supported scheme-months
  pass; unavailable history is never zero; tracker rows become `Done` only after
  validation; required documentation is updated after the feature is approved
  or shipped.
- **Blocked by:** T02 through T08 and a recorded success/defer decision from T09.
- **Risk/gate:** Use the safe-change loop. Stop after staged verification for an
  explicit canonical-integration decision. Treat production publication as a
  separate approval boundary and verify the live result after release.

## Shared verification checklist

Each implementation task must demonstrate:

- The requested month resolves to the correct scheme-specific disclosure.
- The saved file is an actual Excel workbook, not HTML, PDF, or an error page.
- The parser identifies the correct equity section and required columns.
- At least one ISIN, security name, and quantity match the source workbook.
- Missing source data remains unavailable and does not become zero.
- `not_published` and `source_error` remain distinguishable.
- Generated movement and holdings datasets include the scheme dynamically.
- Focused tests pass before the full suite is run.

## Implementation snapshot (2026-12-25)

- T01 source map: consolidated in `plans/t01_disclosure_source_map.md`, with
  detailed notes in `plans/t01_*.md` and reusable sources in
  `data/amc_disclosure_sources.json`.
- T02–T08: LIC, Bank of India, Union, Aditya Birla Sun Life, DSP, PGIM, and
  Mahindra Manulife are implemented, validated for 2026-08 through 2026-11, and
  integrated into canonical holdings and website datasets on the feature
  branch. Each scheme keeps `launch_month` separate from its 2026-08
  coverage start.
- T09: Bandhan remains blocked and is formally deferred; see
  `docs/decisions/2026-12-25-defer-bandhan-small-cap.md`.
- T10: canonical data, generated website datasets, expanded-universe EOD market
  data, reconciliation checks, full tests, and browser smoke checks are
  complete on the feature branch. Tracker rows for the seven validated schemes
  are `Done`; Bandhan remains `Blocked`. No merge, push, or production
  publication has occurred; those await explicit approval.

## Closeout

Run project feature closeout only after the user explicitly marks the feature
completed, approved, or shipped. At that point, update `PROJECT_MANIFEST.yaml`
for any structural changes, update `README.md` for supported schemes or operating
steps, update the roadmap or active board, and record only material decisions
that future work must preserve. Do not remove or archive handoff files without
asking the user.
