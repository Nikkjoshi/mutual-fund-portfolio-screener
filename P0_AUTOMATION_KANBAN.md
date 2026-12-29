# Automation execution plan and status

This is the single operating board for shipped product coverage, daily market-
data automation, monthly portfolio refreshes, and later raw-file archival.
Read `PROJECT_MANIFEST.yaml`, then this board's snapshot and current-status
table. Open the detailed feature plans only when changing their components.
Update status and evidence here rather than reconstructing work from chat.

**Last updated:** 2026-12-29

**Overall status:** The four-category, 30-scheme website and ticker fixes are
shipped. D01-D05, D07, D08 and M02 are done. Daily EOD automation remains D06
`VERIFY` (two successful scheduled runs observed, not the required five).
The obsolete EOD PR #7 is closed without merging (D08 done). The first monthly
GitHub trial failed safely on required Invesco/Union acquisition (M01 blocked).
Supabase archival is not set up. Hosting/preview setup is complete. D09's
implementation is integrated through #15; integrated CI and Cloudflare production
build passed. The scoped credential and repository merge preflight passed in
manual run 52271545959; repository auto-merge is enabled. The actual snapshot
was a safe 2026-12-24 no-op. Unattended changed-snapshot publication remains
unproved.

Screener.in company links (U01/U02) shipped on 2026-12-29 through PR #19;
all eight live category/view checks and nine served asset hashes passed.

**Current priority:** D09 — verify the first genuine changed EOD snapshot
through protected automatic merge and Cloudflare. One-time credential/settings
preflight now passes; the manual cloud run correctly made no data changes.
Keep the configured 9:45 PM weekday and daily 7:30 AM catch-up schedules. M01's
source failures stay separate. D06's old two-of-five scheduled evidence does
not prove D09's new auto-merge path; the manual no-op adds no scheduled credit.

## Backend and automation snapshot

The backend is a **batch Python data pipeline**, not an always-running API or
database service. Cloudflare serves prebuilt files; the browser joins monthly
holdings/movements to the separate EOD snapshot by ISIN. Git versions the
normalized history and generated website datasets. A database is not needed
to serve the current 30-scheme product.

| Component | Implemented / trigger | Remaining boundary |
| --- | --- | --- |
| Monthly holdings pipeline | AMC acquisition → normalized JSON → movement and holdings outputs; completeness/history/hash gates and synthetic E2E tests implemented. | M01: reliable complete GitHub acquisition is blocked by Invesco/Union. |
| Daily prices | Official NSE/BSE EOD → ISIN joins → validated price/ticker snapshot. Integrated workflow: manual from main, weekdays 9:45 PM IST and daily 7:30 AM catch-up. | D09: setup/preflight verified; a fresh unattended changed-snapshot cycle remains. D06 historical schedule evidence remains 2/5. |
| Monthly cloud execution | `refresh_monthly_portfolios.yml`: manual dispatch with a selected month; retained audit artifact and review-PR path. | Not scheduled. M03 needs complete M01 proof, cadence/notification choice, previous-month targeting and one-open-monthly-PR protection. |
| Validation | `validate_project.yml`: every push and PR; 149 Python tests (seven optional original-file checks skip in CI), eight freshness JS tests, syntax and normalized-history checks. | Required `test` must pass before merge; live AMC availability is not proved by synthetic tests. |
| Publication | Protected PR merge → `main` → automatic Cloudflare production build. D09 EOD-only auto-merge implementation is integrated in #15. | Credential/merge preflight passes and repository auto-merge is on; actual automatic data merge/deployment remains unproved. Monthly/code review remains unchanged. |
| Raw-file storage | Immutable local AMC files and 30-day GitHub run artifacts; raw files are excluded from Git. | S01: durable Supabase archive and checksum recovery proof not implemented. |

All three workflows live under `.github/workflows/` and are active in
[GitHub Actions](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions).
"Active" does not mean scheduled: only the daily EOD workflow has a cron.

## Current baseline — do not redo

- **Released:** Small Cap 13, Large Cap 5, Mid Cap 6, Multi Cap 6. Both Movement
  and Holdings work in each category. The 17 added schemes reuse existing AMC
  files. Source reconciliation and release evidence are owned by the
  completed [category plan](plans/add_large_mid_multi_cap_schemes.md),
  [PR #10](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/10),
  and [closeout #11](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/11).
- **Market snapshot:** EOD 2026-12-24; 604/608 movement identities have prices
  and market caps (99.34%), and 701/701 holdings identities have ticker metadata.
  Four reviewed null-quote exceptions remain intentional. Keep rows and source
  quantities; show `—` for unavailable market fields. Do not invent quotes or
  treat historical ticker metadata as a current price.
- **Hosting:** GitHub PR/required-CI/main → Cloudflare production is working.
  The missing empty `previews` block was fixed in #10. Preview and production
  builds plus all eight live category/view checks passed; this is not pending
  product setup.
- **Company research links:** U01/U02 released through [PR #19](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/19).
  Movement and Holdings use the same verified-identity Screener.in links across
  all four categories. Native Command-click keeps Brave on the originating page;
  excluded identities stay plain text. Acceptance and release evidence are below.
- **Market-date UI and scheme requests:** User-approved [PR #21](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/21)
  released on 2026-12-29. The age widget and calendar-day warning are removed;
  the EOD date remains in the Price tooltip and Methodology. Scheme requests
  open prefilled Gmail compose in a new tab to `ailearnings610@gmail.com`.
  All 24 live responsive checks and nine served asset hashes passed. The earlier
  D07 prominent-panel presentation is historical; U03 records the replacement.
- **Validation:** 144 local tests passed with original AMC fixtures; CI runs
  the synthetic/contract suite but skips seven original-file tests when
  `AMC_VALIDATION_ROOT` is absent. Normal November remerge reports `no_changes`
  across all 30 schemes. This local proof does **not** complete M01's cloud run.
- **Scope:** Bandhan remains deliberately excluded; Large & Mid Cap is an
  optional later category, not unfinished work in the shipped release.

## Next-agent actions — remaining work only

1. **D09 (current priority):** [Manual run 52271545959](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52271545959)
   passed credential/merge preflight and 58 focused checks on current main.
   Actual EOD 2026-12-24 was `NO_CHANGES`; no PR/merge was expected. Auto-merge
   is enabled. When newer complete official files are available, verify the
   scheduled path through data PR, required CI, automatic merge, deployment and
   served date. Do not fabricate data to exercise the merge or count this manual
   no-op toward D06's scheduled-run total.
2. **M01:** Inspect [November cloud run 52143205494](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52143205494).
   Eleven required AMC downloads succeeded; Invesco returned HTTP 403 and Union
   refused its API connection. The completeness gate blocked normalization and
   all publication. Repair/confirm a supported public acquisition path, then
   rerun. Do not weaken coverage, substitute zero holdings, or redo D08.
3. **D06:** Review three more scheduled executions to reach the first five,
   including retained source audits, timing, safe no-ops, and a run using the
   expanded universe. Also verify that a fresh bot-created PR actually runs the
   required CI (including any workflow-approval step); #7 shows no `test` check.
   Two pre-expansion scheduled successes are recorded below.
4. **M03:** Enable monthly discovery only after cloud/source blockers are resolved
   and cadence/notification choices are agreed. Do not rebuild existing parser
   and category contract tests.
5. **S01 (P2):** Select/provision Supabase and secrets, then prove one month's
   raw-file upload/download checksum round-trip. This is durable archival,
   not required to keep the current static website working.

Execution is now authorized by the user's request to work through the board.
#7 was closed without merging and manual monthly/EOD verification was dispatched.
The user explicitly approved merging the remaining release on 2026-12-28.
#13 is merged and its production UI verified. No schedule, infrastructure or
canonical financial data was changed.

## Status legend

| Status | Meaning |
| --- | --- |
| `READY` | No unresolved blocking dependency; work can start. |
| `IN PROGRESS` | Implementation or verification is actively underway. |
| `BLOCKED` | A named prerequisite must finish first. |
| `VERIFY` | Implementation exists, but the required live feedback loop has not run. |
| `DONE` | Acceptance checks passed and evidence is recorded. |

## Change stage legend

Change stage is separate from task status. It shows where a proposed change sits
relative to the shared target and any later release boundary.

| Stage | Meaning |
| --- | --- |
| `NOT STARTED` | No implementation artifact exists yet. |
| `SAFE WORKSPACE` | Work exists only in a reversible or isolated environment. |
| `VERIFYING` | The change is being checked before integration. |
| `READY TO INTEGRATE` | Required evidence exists and the change awaits an integration decision. |
| `INTEGRATED CHECK` | The change entered the shared target and its combined behavior is being checked. |
| `READY TO RELEASE` | The integrated result passed its checks and awaits a release decision. |
| `RELEASED` | The intended users or systems receive the verified result. |
| `N/A` | The task has no meaningful integration or release boundary. |

## Delivery rules

- A failed or incomplete refresh must never change the public website.
- Missing fund data or market quotes must remain unavailable, never become zero.
- Daily market data and monthly holdings have independent release lifecycles.
- Verify changes in the safest reversible environment before crossing an
  integration or release boundary.
- Automation initially publishes through review pull requests, not direct writes
  to `main`.
- Cloudflare deploys only after reviewed changes reach GitHub `main`.
- Raw AMC downloads remain immutable and their checksums must be preserved.

## Dependency map

```text
D01 Publish foundation [DONE] ─┐
D02 EOD safety gates [DONE] ───┼── D04 Manual EOD workflow ── D05 Live proof [DONE] ── D06 Daily schedule [VERIFY]
D03 Practical guardrails [DONE] ──┘                         └──────────── D07 Freshness warning [DONE]

D08 Resolve obsolete PR #7 [DONE] ── EOD proposal queue cleared

D01 ── M01 First monthly run [source-blocked] ── M03 Monthly schedule
               └── findings ── M02 E2E fixtures [DONE] ──┘

M01 + Supabase credentials ── S01 Raw-file archive

U01 Movement company links [DONE] ── U02 Scheme Holdings company links [DONE]
```

## Current status

| ID | Priority | Task | Status | Change stage | Blocked by | Current evidence / next action |
| --- | --- | --- | --- | --- | --- | --- |
| D01 | P0 | Publish the automation foundation | `DONE` | `RELEASED` | None | [PR #1](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/1) merged as `3141e250`; 42/42 combined local tests, the integrated GitHub `test` check, and the [Cloudflare production build](https://dash.cloudflare.com/f991edfa9240f6cc56e7ffb866123915/workers/services/view/mutual-fund-portfolio-screener/production/builds/8a70676d-7828-4680-91b7-e58fbc3d7483) passed. The monthly workflow is active on `main`. |
| D02 | P0 | Add EOD publication safety gates | `DONE` | `RELEASED` | None | [PR #2](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/2) merged as `5b80f3e7`; 15/15 focused tests, 42/42 combined local tests, the integrated GitHub `test` check, and the [Cloudflare production build](https://dash.cloudflare.com/f991edfa9240f6cc56e7ffb866123915/workers/services/view/mutual-fund-portfolio-screener/production/builds/2696e047-c29f-4eb4-8c92-62da219565c1) passed. |
| D03 | P0 | Adopt practical automation guardrails | `DONE` | `N/A` | None | Public `main` now requires a pull request, an up-to-date passing `test` check, and resolved conversations; force pushes and deletion are blocked, including for admins. |
| D04 | P0 | Deliver the manual EOD workflow | `DONE` | `RELEASED` | None | [PR #3](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/3) merged as `3ad95464`; local tests, GitHub validation, post-merge push validation, and workflow activation passed. |
| D05 | P0 | Prove one live EOD refresh | `DONE` | `RELEASED` | None | [Run 51561623711](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51561623711) validated official 2026-12-23 data; [PR #4](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/4) merged it, production deployment passed, and [run 51562517682](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51562517682) proved a duplicate is a clean no-op with no PR. |
| D06 | P0 | Verify the enabled weekday EOD schedule | `VERIFY` | `RELEASED` | Three more scheduled executions and timing/CI review | Configured 9:45 PM IST, Monday-Friday. Two successful scheduled runs: [51668283390](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51668283390) produced #7; [51849312648](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51849312648) reported actual snapshot `NO_CHANGES`. D08 is cleared. Manual expanded-universe [52144470376](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52144470376) passed: actual 2026-12-24 snapshot `NO_CHANGES`, no PR. It does not count as a scheduled execution. |
| D07 | P1 | Complete prominent market freshness/stale warning | `DONE` | `RELEASED` | None | Historical #13 release verified on 2026-12-28. The prominent-panel choice was superseded by user-approved #21/U03 on 2026-12-29; the current UI retains the EOD date in the Price tooltip and Methodology. Original rationale/evidence remain below. |
| D08 | P0 | Resolve obsolete EOD PR #7 | `DONE` | `N/A` | None | [#7](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/7) closed as superseded on 2026-12-27; `mergedAt: null`, branch/history retained, open EOD queue empty. Future changed-candidate/required-CI proof stays under D06; do not fabricate a snapshot to test it. |
| D09 | P0 | Publish validated EOD prices without a daily manual merge | `VERIFY` | `INTEGRATED CHECK` | Genuine changed-snapshot automatic merge/deployment and served-date proof | [Run 52271545959](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52271545959) passed scoped credential/merge preflight and 58 focused tests. Repository auto-merge is on. Actual EOD 2026-12-24 NO_CHANGES; no PR, merge or data changes. Manual no-op does not prove write/merge/deployment or scheduled operation. |
| U01 | P1 | Open Screener.in research from portfolio movements | `DONE` | `RELEASED` | None | [PR #19](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/19) merged as `2de663a`; integrated CI and Cloudflare production build passed. All eight live category/view checks, Bajaj Auto popup/state, keyboard focus, 390px layout and nine asset hashes verified. Financial datasets unchanged; EOD 2026-12-28 retained. |
| U02 | P1 | Open Screener.in research from Scheme Holdings | `DONE` | `RELEASED` | None | Released with U01 through #19; shared resolver/rendering verified in all four live Holdings views. Excluded identities remain plain text; native background-opening behavior documented in README. |
| U03 | P1 | Simplify market-date display and open Gmail scheme requests | `DONE` | `RELEASED` | None | [#21](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/21) merged as `a84c705`; integrated CI and Cloudflare production passed. All 24 live responsive checks, Gmail new-tab handoff and nine asset hashes verified; user confirmed authenticated compose locally. Financial data unchanged. |
| M01 | P1 | Prove the first monthly GitHub refresh | `BLOCKED` | `VERIFYING` | Invesco HTTP 403; Union connection refused | [Run 52143205494](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52143205494), November 2026: 11 required AMC downloads, report/raw artifact retained, completeness gate rejected Invesco/Union missing sources; `outputs: []`, no PR or production change. Actionable failure feedback is obtained; complete 30-scheme cloud path is not yet proved. |
| M02 | P1 | Complete representative monthly end-to-end CI fixtures | `DONE` | `RELEASED` | None | [#12](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/12) merged as `9c3846c`; branch/PR CI and [integrated validation](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52144972004) passed. Five full-controller fixtures cover all 30 schemes, 13 shared sources, XLSX/ZIP/BOI Index, pre-launch/zero/ISIN history, incremental no-op and source/hash/month failures. 149 Python tests: OK, seven optional raw-file checks skipped. |
| M03 | P1 | Enable monthly discovery checks | `BLOCKED` | `NOT STARTED` | M01, required-source fixes, schedule decision; M02 done | No monthly cron exists. Add previous-month targeting and at-most-one monthly PR after complete 30-scheme validation. Incomplete attempts must preserve production and leave an actionable report. |
| S01 | P2 | Archive original AMC files in Supabase | `BLOCKED` | `NOT STARTED` | M01, Supabase project and credentials | Upload and retrieve one complete month with matching SHA-256 hashes before expanding usage. |

## Integrated foundation

These capabilities are integrated into `main`. The manual EOD feedback loop is
already proved; only D06's scheduled-operation acceptance remains open there.

| Item | Status | Evidence |
| --- | --- | --- |
| Safe monthly controller | `DONE` | Stages outputs, validates the target month, runs tests, and writes `refresh_report.json`. |
| Monthly completeness gate | `DONE` | Missing supported scheme data fails before publication. |
| Normalized machine layer | `DONE` | JSON feeds both website generators and the optional Excel export. |
| Cloud-safe monthly mode | `DONE` | `--skip-workbook` removes the desktop Excel dependency. |
| Incremental holdings history | `DONE` | A new month can replace or extend versioned normalized history. |
| Manual monthly workflow | `DONE` | Active on GitHub `main`; the first November cloud trial ran and failed safely on required-source access. M01 tracks complete-path proof, not missing workflow setup. |
| Project test suite | `DONE` | #12 added five real-controller CI fixtures; 149 Python tests discovered, OK with seven optional original-file checks skipped. Both PR and integrated GitHub validation passed. The prior #10/#11 release separately passed its original-file reconciliation checks. |
| Live-source EOD probe | `DONE` | Isolated refresh selected 2026-12-22 and priced 288/289 securities without changing repository data. |
| Live EOD refresh proof | `DONE` | [Run 51561623711](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51561623711) validated official 2026-12-23 data; [PR #4](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/4) merged it, production deployment passed, and [run 51562517682](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51562517682) proved a duplicate is a clean no-op with no PR. |
| Four-category product and holdings ticker coverage | `DONE` | #10/#11 released 30 schemes; 701 ticker identities; all eight production category/view combinations and seven live asset hashes verified. See the completed category plan for source reconciliation and accepted quote exceptions. |
| Cloudflare preview setup | `DONE` | Empty `previews` block added; actual connected preview and production builds passed. Do not reopen the old missing-block failure. |

## Task details and acceptance

### D01 — Publish the automation foundation

- **Outcome:** The local normalized-data pipeline, controller, documentation, and
  monthly workflow are reviewed and merged into GitHub `main`.
- **Why it matters:** It puts the basic data-building machinery in one shared
  place so later automation has something reliable to run.
- **Feedback:** Confirms that local automation integrates cleanly with the live
  production branch.
- **Acceptance:**
  - Base the work on the latest GitHub `main`.
  - Preserve the existing user-owned `AGENTS.md` change.
  - Exclude unrelated files from the pull request.
  - Pass all project tests and GitHub validation.
  - Confirm the monthly workflow appears in GitHub Actions after merge.
- **Blocked by:** None; completed through merged PR #1 and successful integrated
  GitHub and Cloudflare checks.

### D02 — Add EOD publication safety gates

- **Outcome:** The EOD path rejects duplicate, older, malformed, or materially
  incomplete snapshots without replacing the last good website data.
- **Why it matters:** It prevents bad or incomplete prices from replacing the
  last correct prices users can see.
- **Feedback:** Establishes whether the generator is safe for unattended use.
- **Acceptance:**
  - Treat the same `asOf` with unchanged movement/ticker identities and coverage
    as `no_changes` without rewriting tracked files. A same-date expanded
    universe must pass publication gates, not be skipped as a duplicate.
  - Reject older dates.
  - Require at least 99% price and market-cap coverage.
  - Reject unexpected coverage regression or growth in unmatched ISINs.
  - Record the known JB Chemicals mismatch explicitly.
  - Test duplicate dates, fallback dates, malformed schemas, coverage regression,
    and atomic failure.
- **Blocked by:** None; completed through merged PR #2 and successful integrated
  GitHub and Cloudflare checks.

### D03 — Enforce practical automation guardrails

- **Outcome:** Automated changes are proposed through pull requests, and GitHub
  prevents `main` from changing until the required test passes.
- **Why it matters:** It reduces the chance that an automated mistake reaches
  the live website without anyone checking it first.
- **Feedback:** Confirms the platform enforces the review path rather than
  relying on repeated task-level approval metadata.
- **Acceptance:**
  - Allow GitHub Actions to create pull requests.
  - Prove the `Validate project` check runs successfully.
  - Require a pull request and an up-to-date passing `test` check for `main`.
  - Block force pushes and branch deletion, including for administrators.
  - Reserve `$safe-change-loop` for high-risk production, financial-data,
    credential, destructive, and automation-enablement changes.
  - Confirm Cloudflare continues to deploy only from `main`.
- **Blocked by:** None.

### D04 — Deliver the manual EOD workflow

- **Outcome:** A manually triggered GitHub Action downloads official market files
  and proposes a reviewed data update.
- **Why it matters:** It lets us press one button and prove a daily price update
  works safely before trusting a schedule to run it.
- **Feedback:** Tests GitHub networking, exchange availability, permissions,
  artifacts, tests, and PR creation together.
- **Acceptance:**
  - Provide `workflow_dispatch`.
  - Build into a staging directory and run EOD tests and safety gates.
  - Update only `daily_eod_market_data.js` and `market-data/manifest.json`.
  - Upload raw exchange files and audit evidence as a 30-day artifact.
  - Open one PR when a newer valid trading day or a validated same-date
    universe expansion changes the accepted snapshot.
  - Exit cleanly for duplicates, holidays, and unchanged data.
  - Use concurrency protection to avoid overlapping refreshes.
- **Blocked by:** None; D01-D03 are complete.

### D05 — Prove one live EOD refresh

- **Outcome:** One trading-day update reaches the live website through Action,
  artifact, PR, review, merge, and Cloudflare deployment.
- **Why it matters:** It proves the whole journey works once before we trust it
  to run by itself.
- **Feedback:** Supplies the go/no-go signal for scheduling.
- **Acceptance:**
  - Complete the GitHub run against NSE and BSE.
  - Review source hashes, coverage, and unmatched ISINs in the artifact.
  - Merge a passing PR and confirm the new website EOD date.
  - Run the workflow again and confirm it creates no duplicate PR.
- **Blocked by:** None; completed through merged PR #4 and successful live
  production verification.

### D06 — Enable the weekday EOD schedule

- **Current state:** Enabled, verification incomplete. Only two successful
  scheduled runs are present as of this review. Both used the older scheme
  universe. Run 51668283390 proposed 2026-12-24 data (288/289 priced); run
  51849312648 was a no-change snapshot and skipped new proposals because #7
  was open. #7 is now closed without merging. A separate manual expanded-universe
  check does not count as a scheduled execution.
- **Expanded cloud no-op:** Manual [run 52144470376](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52144470376)
  on current `main` passed its 26 focused tests and actual 2026-12-24 snapshot
  build, reported `NO_CHANGES`, and created no PR after the queue was cleared.
  This exercises the current movement/holdings inputs and publication gates.
  The duplicate path returns before preserving new raw downloads: its small
  audit artifact contains the existing accepted manifest and run log, not new
  source files/hashes. Do not claim a fresh retained-source audit from this run.
- **Timing check:** The configured cron is `15 16 * * 1-5`, but these two run
  records are created around 21:15/21:17 UTC. Review why observed execution
  differs from the configured time before calling the schedule fully verified;
  do not silently alter the agreed cron or assume on-time execution from green
  results alone.
- **PR validation check:** #7 reports only a failed Cloudflare check, not the
  required GitHub `test` check. Both automation workflows create PRs using
  `GITHUB_TOKEN`. Current [GitHub trigger documentation](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow)
  says bot-created PR workflows can require a write-access user's approval.
  Inspect the next PR's workflow-approval state and prove required CI runs;
  do not weaken branch protection or assume a new token is needed without
  inspecting the actual state.

- **Outcome:** Market data refreshes automatically after completed trading days.
- **Why it matters:** It keeps prices current without someone having to remember
  the update every weekday.
- **Feedback:** Confirms scheduled execution handles trading days, holidays, and
  duplicate dates without manual cleanup.
- **Acceptance:**
  - Schedule Monday-Friday after official files are normally available.
  - Retain manual dispatch.
  - Preserve the last good snapshot on every failure.
  - Make holiday and duplicate-date runs successful no-ops.
  - Review the first five scheduled runs before marking the task done.
  - Confirm the next genuinely changed expanded-universe candidate can open one
    passing proposal, including any required workflow approval; no-ops create none.
- **Blocked by:** No queue/execution dependency after D08. Review the first five
  scheduled runs, source audits, timing, and the expanded universe before done.

### D07 — Show market-data freshness clearly

- **Original presentation: Superseded.** On 2026-12-29 the user approved U03/#21
  to remove the age widget and calendar-day warning because they disrupted the
  page flow. The exact EOD date remains in the Price tooltip and Methodology.
  The original D07 policy, rationale and release evidence below are historical.
- **Agreed policy:** Warn only when the EOD date is **more than three calendar
  days old**, measured using the current date in `Asia/Kolkata`. Weekends and
  market holidays count. Three days is not stale; four days is. Do not infer
  exchange-session freshness or call these live quotes.
- **Implementation/evidence:** `evaluate_market_freshness.js` validates ISO dates
  and calculates the age; the prominent panel sits above both views. The date
  remains visible, including a flagged future date; missing/invalid dates warn
  without crashing the tables. A one-minute/visibility recheck handles midnight.
  Eight deterministic Node tests pass. Local browser checks passed all eight
  category/view combinations, 390/320 px widths, an already-open midnight change,
  three invalid/future metadata cases and retained null-quote rows; no JS errors.
  Canonical holdings and EOD datasets were not edited.
- **Release evidence:** User explicitly approved merging on 2026-12-28.
  [#13](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/13) merged
  as `6ac058a165201dadb89cf1e89aea22f921df513b`. Integrated
  [validation](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52224603461)
  and Cloudflare production build `0063c3fe-c20a-40d6-ae01-78a718e8eb8e` passed.
  The production browser checks passed all eight category/view combinations,
  390/320 px layouts, an open-tab India-midnight transition, three invalid/future
  date cases and retained null-quote rows, with no browser errors. All eight
  served asset hashes matched the approved release. Actual live EOD remains
  2026-12-24 and correctly warns at four days old on 2026-12-28; this UI release
  did not update prices or holdings.

- **Outcome:** Website users can immediately tell whether market prices are current
  or stale.
- **Why it matters:** It tells users whether the prices are current enough to
  trust before they make a decision.
- **Feedback:** Tests whether users understand the different daily-market and
  monthly-holdings dates.
- **Acceptance:**
  - Show the EOD date prominently.
  - Display a stale-data warning after an agreed age.
  - Keep missing quotes unavailable rather than zero.
  - Verify desktop and mobile presentation.
- **Blocked by:** None; done and verified live.

### D08 — Resolve the obsolete EOD review proposal

- **Outcome:** The EOD queue no longer contains a superseded snapshot that can
  replace expanded coverage or prevent fresh proposals.
- **Evidence:** Closed PR #7 was based on the pre-expansion branch, had EOD
  2026-12-24, requests 289 identities, prices 288, and contains no `symbols`
  map. The same-date released snapshot requests 608, prices 604, and maps
  701 ticker identities. The workflow skips PR creation while any EOD PR is open.
- **Acceptance / completed:** User authorized board execution; #7 was closed as
  superseded at 2026-12-27T17:12:49Z, without merging or deleting its branch.
  Its audit/history remains available and the open EOD queue is empty. The
  next changed-candidate/required-CI acceptance belongs to D06's ongoing live
  operation, not an artificial data change to finish cleanup. No gates relaxed.
- **Blocked by:** None; done.

### D09 — Publish validated EOD prices automatically

- **Outcome:** A visitor opening the site in the morning sees the latest
  available complete EOD snapshot, without a daily human merge or local computer.
- **Scope:** Reuse the official NSE/BSE generator and Cloudflare deployment.
  Keep 9:45 PM IST Monday-Friday; add a 7:30 AM IST catch-up every day, including
  Saturday for late Friday files. Investigate observed schedule timing without
  treating a delayed run as a new agreed cron.
- **Acceptance:**
  - Preserve date, ISIN, >=99% price/market-cap coverage and regression gates;
    unavailable quotes stay null, and failures preserve the last good snapshot.
  - Restrict unattended merges to the two generated EOD files from the trusted
    refresh path. Required `test` must run and pass on the current proposal.
    Code and monthly holdings changes retain their normal review path.
  - Use a fine-grained repository-scoped credential for push/PR/auto-merge;
    fail clearly when missing or expired, with no approval-dependent fallback.
  - Keep at most one active EOD proposal; a failed/old proposal cannot silently
    suppress newer candidates. Rebuild against current `main` before retrying.
  - Holiday/duplicate runs leave tracked data unchanged. Retain source/audit
    artifacts and expose actionable failures through GitHub run results.
  - Prove a real newer snapshot through PR, required CI, automatic merge,
    Cloudflare deployment and served EOD date before calling it operational.
    D06 observations remain separate from proof of this new path.
- **Integration:** User approved integration on 2026-12-28. [PR #15](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/15)
  merged as `b5d7afd897f55569f5b092548e3d5f237fca7d1b`; the new schedules and
  preflight are on `main`. Subsequent manual run 52271545959 passed scoped
  credential and merge preflight; GitHub confirms repository auto-merge enabled.
  Never paste credentials into chat or repository files. Actual unattended
  changed-snapshot publication remains open.
- **Implementation:** `publish_eod_pull_request.py` reuses generator gates,
  validates exact EOD-only files, manifest/quote dates and current identity
  hashes, and pins auto-merge to the verified PR head. It closes only managed
  same-owner EOD proposals before replacing them, retaining branches/audits;
  unexpected proposals and main advances fail visibly. Missing credentials or
  repository merge/test prerequisites stop before publication.
- **Verification:** 58 focused checks pass, including real temporary Git pushes
  and simulated GitHub failure/race paths. Full suite: 175 Python tests OK,
  seven optional original-file checks skipped; eight JS freshness tests pass.
  These checks used synthetic data; no production prices or monthly holdings
  changed. [Implementation push CI](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52230578448)
  and [PR CI](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52230640818)
  passed for `31f94b2`; Cloudflare preview build
  `c530fa79-446a-4eb0-9cc1-968ebddcddba` passed. [PR #15](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/15)
  was subsequently merged after approval. [Integrated validation](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52231322037)
  and Cloudflare production build `dbe18471-5941-4b3b-84db-dddd48123791`
  passed. Public URL checks from this environment returned HTTP 403, so served
  asset/date verification is not claimed. No financial datasets changed. Actual changed-snapshot cloud proof remains;
  this is not an operational closeout.

- **First configured cloud run:** [52271545959](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52271545959)
  was manually started at 3:31 PM IST on 2026-12-28, from main `66c3756`.
  Credential checkout/authentication, protected-main merge prerequisites and all
  58 focused tests passed. The actual generator selected EOD 2026-12-24 and
  reported `NO_CHANGES`; the publisher confirmed no PR or merge requested.
  The 2026-12-08 no-op in the test log is a synthetic fixture, not live data.
  Artifact `daily-eod-refresh-52271545959` is retained for 30 days; the duplicate
  path returns before preserving fresh raw files, so it is not a new raw-source
  audit. This verifies setup/read/no-op behavior, not token write scope,
  automatic merging, a new deployment or any scheduled-run acceptance.

### U01 — Open Screener.in research from portfolio movements

- **Outcome:** Clicking an eligible company name opens its Screener.in company
  page in a new tab across every category and movement filter, including
  increases, reductions, new entries and exits.
- **Why it matters:** Users can investigate a company's fund activity directly
  from the results they are reviewing instead of searching for it manually.
- **Feedback:** Check whether existing ISIN-based metadata distinguishes current
  NSE ordinary equities from unsupported or historical instruments. If identity
  is uncertain, keep the name plain text rather than guessing a destination.
- **Implementation starting points:** `stocks-to-read-ui/portfolio_movement_screener.js`
  (`makeRow`, `tickerFor`, `tickerDescription`) and
  `stocks-to-read-ui/portfolio_movement_screener.css`; `index.html` only if needed
  for the existing asset-loading convention. Reuse one eligibility/link helper
  for both views. Read `PROJECT_MANIFEST.yaml` first. Inspect source/exchange,
  instrument and historical metadata; a nonempty ticker alone is insufficient.
- **Verification:** Focused link-resolution checks for Bajaj Auto, symbols with
  punctuation/URL-significant characters, BSE-only, missing metadata,
  historical-only and special-instrument cases. In a browser, click one real
  link, activate it with the keyboard and check touch-sized layout and focus.
- **Acceptance:**
  - Bajaj Auto opens `https://www.screener.in/company/BAJAJ-AUTO/` exactly;
    use `https://www.screener.in/company/<encoded-NSE-symbol>/` for other eligible
    companies, without adding `/consolidated/`.
  - Resolve identities through existing ISIN-based verified ticker metadata;
    never guess from company names or map a special instrument to ordinary equity.
  - BSE-only companies, absent/unverified or historical-only tickers, rights,
    preference shares and other special instruments remain visible as plain text.
  - Links use the approved small external-link arrow, visible keyboard focus and a tooltip stating
    that Screener.in opens in a new tab. Use `target="_blank"` with
    `rel="noopener noreferrer"` and escape names/attributes appropriately.
  - Opening a link preserves the original selected category, month, filters,
    search, result order and scroll position. Mouse, keyboard and touch work.
  - Financial datasets, quantities, quotes, unavailable-value displays and
    existing table interactions remain unchanged. Do not regenerate data merely
    to add navigation; browser rendering must not depend on third-party page checks.
- **Blocked by:** None; released on 2026-12-29.
- **Implementation/evidence (2026-12-29):** Added
  `stocks-to-read-ui/evaluate_research_link.js`; it links only current
  `NSE bhavcopy` identities (`historical === false`) and excludes BSE-only,
  missing, security-master/rights, preference and historical identities.
  `makeRow` renders eligible names through the shared helper with
  `target="_blank"` and `rel="noopener noreferrer"`; styles add the approved small arrow,
  focus-visible outline and a 26px touch target at 390px. `node --test
  tests/test_research_links.cjs` passed 5 checks covering Bajaj Auto, `M&M`
  encoding, non-EQ NSE series, excluded identities and malformed metadata.
  All 175 Python tests passed (7 optional original-file skips). Browser check:
  all four categories and both views rendered only valid links (269/272,
  55/56, 112/112, 152/152 movement; 81/82, 59/61, 113/114, 92/94 holdings);
  excluded names stayed plain text; real mouse click and keyboard Enter kept
  URL, month, search, order and scroll position intact; links use native
  `target="_blank"` with `rel="noopener noreferrer"`. Browser checks in
  Chromium confirmed plain clicks open a foreground tab; Chromium blocks web
  content from forcing a background tab, so background opening requires the
  browser's native modifier/context-menu action (Cmd/Ctrl-click, middle-click
  or Open link in new tab). No JavaScript errors.

- **Release evidence (2026-12-29):** User authorized production publication.
  [PR #19](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/19)
  merged as `2de663a6de60b700a53ca7fef821a36393fba23b` after push/PR CI and
  Cloudflare preview success. [Integrated CI](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52445079468)
  and Cloudflare production build `ecee72c8-e428-4ded-83ef-d42f6113904a` passed.
  Fresh headless Brave checks passed all eight live views, the exact Bajaj Auto
  popup URL with original page state preserved, 3px focus and 390px layout;
  no page errors. All nine served asset SHA-256 hashes match the release.
  Financial dataset diff against pre-release main is empty; EOD 2026-12-28 is
  retained. README documents native Command-click background opening. Manifest
  registers the helper/tests. No material architecture decision or handoff change.

### U02 — Open Screener.in research from Scheme Holdings

- **Outcome:** Eligible company names in Scheme Holdings open the same Screener.in
  destinations with the same presentation and fallback rules as Movement.
- **Why it matters:** Users can research a company consistently wherever its
  holdings appear, including stocks absent from the current movement results.
- **Feedback:** Confirm that holdings-only metadata supports the same safe identity
  checks; unsupported holdings must remain readable without a misleading link.
- **Implementation starting point:** Reuse U01's helper in `renderHoldings` inside
  `stocks-to-read-ui/portfolio_movement_screener.js` and its shared link styles.
- **Verification:** Exercise an eligible holding, a holdings-only identity and an
  excluded holding; check category, scheme, month and search controls in both
  views on desktop and a narrow touch viewport. Run the relevant existing checks
  and project-required validation; record concrete evidence in this board.
- **Acceptance:**
  - The same eligible ISIN produces the same destination in both views across
    all four categories; every U01 eligibility and accessibility rule also applies.
  - BSE-only, missing, historical-only and special-instrument holdings stay plain
    text, with reported names, quantities and missing-data behavior preserved.
  - A real click opens a new tab and leaves the originating view, selected
    category/scheme/month, search, sorting and scroll position intact.
  - Existing table controls and both views continue to work with mouse, keyboard
    and touch; no new browser errors appear.
  - Record implementation/verification status accurately. Run feature closeout
    only after the user explicitly marks the feature completed, approved or shipped.
- **Blocked by:** None; U01 helper is released and shared by both views.
- **Implementation/evidence (2026-12-29):** Reused the same helper in
  `renderHoldings`; browser checks covered all four categories, scheme/month
  selection, search, excluded holdings and narrow 390px/320px layouts with no
  page overflow. A real click on Bajaj Auto in Mahindra Manulife holdings
  preserved category, scheme, October month, search, view and scroll; keyboard
  focus showed the 3px focus outline on the shared `.company-link` style; the whole name plus small arrow is the click target.
  Staged-site copy lists and CI syntax/test steps include the new helper.

- **Release evidence (2026-12-29):** Shipped with U01 in #19; shared release
  and live verification evidence are recorded under U01 above.

### U03 — Simplify market-date display and open Gmail scheme requests

- **Outcome:** The factsheet heading flows directly into the view tabs, and
  Request another scheme opens Gmail compose in a new tab with recipient
  `ailearnings610@gmail.com`, category subject and scheme/AMC/reason template.
- **User approval:** Local UI and authenticated Gmail compose confirmed working;
  production publication explicitly authorized on 2026-12-29.
- **Verification:** [PR #21](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/21)
  merged as `a84c705a3ece80a83da65c7256394455292aeabf`. Required branch/PR checks
  and preview passed. [Integrated CI](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52449789123)
  and Cloudflare production build `4ade1103-7888-4096-b6b7-e78c73a72a10` passed.
  Live Brave checks passed all four categories and both views at 1440/390/320px,
  retained date notes/company links, no page overflow/errors, and the Gmail
  HTTPS request parameters/new-tab handoff with original page state preserved.
  The isolated browser reaches Google sign-in; authenticated compose was verified
  by the user locally. All nine served asset hashes match the release. Financial
  data is unchanged from pre-release main, retaining EOD 2026-12-28.
- **Documentation:** README documents Gmail and date placement; the manifest
  records the date-presentation rule. No new pipeline file or architecture decision.
- **Blocked by:** None; released. D07's original prominent-panel choice is superseded.

### M01 — Prove the first monthly GitHub refresh

- **Cloud evidence:** [Run 52143205494](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52143205494)
  manually targeted November 2026. Eleven required AMC downloads succeeded.
  Invesco's `CompleteMonthlyHoldings` API returned HTTP 403; Union's documents
  API refused the connection. Normalization rejected both missing required
  sources, report status `failed`, `outputs: []`; no data PR or publication.
  The `monthly-refresh-2026-11-52143205494` artifact contains the report, manifest
  and successful original downloads (30-day retention). Bandhan's expected
  public-link failure remains excluded, not a new supported-source blocker.
- **Follow-up:** Both official public pages also rejected a normal browser
  request during diagnosis. Confirm the supported public discovery/download
  path or coordinate source access, then rerun in GitHub. Do not bypass site
  protections or treat a local cached file as proof of reliable cloud access.
  The existing local 30-scheme no-op remains a comparison baseline only.

- **Outcome:** A complete published portfolio month is processed on GitHub and
  proposed through a review PR.
- **Why it matters:** It proves monthly fund data can be collected and checked
  outside one person's computer.
- **Feedback:** Reveals which AMC adapters work reliably in a cloud runner.
- **Acceptance:**
  - Run a manually selected, known published month.
  - Stop publication when any required scheme is incomplete.
  - Upload the refresh report and original downloads as audit evidence.
  - Produce either a correct PR or a specific actionable adapter failure.
  - Never convert missing fund data into a zero holding.
  - Validate the current 30-scheme / four-category base, not the old six- or
    thirteen-scheme set. Acquisition remains one shared AMC file per month.
  - If a bot-created PR is produced, confirm any required workflow approval
    and passing `test` check; creation alone is not proof of merge readiness.
- **Blocked by:** Required Invesco/Union acquisition. The actionable-failure
  feedback criterion is satisfied, but complete-path cloud proof remains open.

### M02 — Add representative monthly end-to-end fixtures

- **Existing baseline:** Reuse the shipped parser/archive tests, synthetic
  ITI offline category slice, category contracts, generator tests, and merge
  tests. Seven original-AMC-file tests pass locally but skip on CI unless the
  fixture root is supplied. The remaining task is not an absence of all tests.

- **Outcome:** Validation exercises representative AMC workbook structures through
  normalization and website-data generation.
- **Why it matters:** It catches changes in source files before they silently
  create wrong website data.
- **Feedback:** Detects source-format and parsing regressions before publication.
- **Acceptance:**
  - Test manifest, normalization, movement data, and scheme-history output.
  - Cover pre-launch blanks, missing months, zero holdings, and ISIN changes.
  - Run the fixtures in GitHub validation.
  - Cover the whole monthly controller with representative multi-AMC formats
    and all category contracts; do not call local untracked-file checks CI
    coverage. Preserve raw-download exclusion from Git.
- **Implementation:** `tests/test_monthly_refresh_end_to_end.py` generates all
  fixtures temporarily and runs the real normalizer/generators as subprocesses.
  Only acquisition, optional desktop Excel export, and recursive suite execution
  are skipped. The controller's staged validation and isolated `--publish` path
  both run; actual website files and raw-input hashes are checked unchanged.
- **Completed:** [#12](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/12)
  merged as `9c3846ca22162c18f6f34a91b6b06b35a85aeeb6`. Both PR checks and
  [post-merge validation](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/52144972004)
  passed, including all five fixtures. The full Python suite reports 149 tests,
  OK with seven optional original-file checks skipped. No raw AMC files added to
  Git and no network dependency added to CI. Live AMC access remains M01, not M02.
- **Blocked by:** None; done.

### M03 — Enable monthly discovery checks

- **Outcome:** GitHub periodically checks whether the previous month is complete
  and opens one review PR after all gates pass.
- **Why it matters:** It looks for new monthly fund data automatically and only
  proposes an update when everything is complete.
- **Feedback:** Confirms repeated incomplete checks remain harmless and a complete
  month creates exactly one proposal.
- **Acceptance:**
  - Calculate the target month automatically.
  - Leave production unchanged for incomplete or failed checks.
  - Open at most one PR for a completed month.
  - Identify the affected scheme and evidence on failure.
- **Blocked by:** M01, unresolved required-source findings from M01, and
  the monthly schedule decision. A useful failure report from M01 alone does
  not establish the complete-path proof needed to enable recurring checks.
  M02 is complete and no longer an outstanding dependency.

### S01 — Archive original AMC files in Supabase

- **Outcome:** Original monthly downloads can be recovered after temporary GitHub
  artifacts expire.
- **Why it matters:** It keeps the original evidence safe so we can recover or
  audit the data later.
- **Feedback:** Verifies durable storage and checksum integrity before expansion.
- **Acceptance:**
  - Upload and retrieve one complete month.
  - Match every retrieved file to its recorded SHA-256 hash.
  - Store credentials only in GitHub secrets.
  - Never expose service credentials in website files.
- **Blocked by:** M01 and creation or selection of a Supabase project and service
  credential.

## Human decisions

- Daily time is already configured: 9:45 PM IST, Monday-Friday. Do not ask for
  this choice again unless a change is requested; verify observed timing in D06.
- D08 closure and November M01 trial are complete actions under the user's
  board-execution authorization; do not ask for or repeat them.
- U03 supersedes D07's prominent age widget: keep the EOD date in the Price
  tooltip and Methodology without a calendar-day warning. Scheme requests use
  Gmail compose with the approved recipient; local behavior and release approved.
- Choose the later monthly check time and notification preference.
- Review and merge generated pull requests until the automation is trusted.
- Create or select a Supabase project only after M01 succeeds.

## Progress log

Add one concise line when a task changes status. Link the PR, workflow run, audit
artifact, or production verification that supports the change.

| Date | Task | From | To | Evidence / note |
| --- | --- | --- | --- | --- |
| 2026-12-24 | Plan | — | Recorded | Dependency-ordered automation execution plan created. |
| 2026-12-24 | D01 | `READY` | `VERIFY` | PR #1 opened; GitHub tests pass, Cloudflare build failed and needs dashboard-log review. |
| 2026-12-24 | D02 | `READY` | `VERIFY` | PR #2 opened with two files; local and GitHub tests pass, Cloudflare build failed. |
| 2026-12-24 | D03 | `READY` | `BLOCKED` | Private-repository branch protection requires GitHub Pro/public visibility; owner must also enable Action-created PRs. |
| 2026-12-24 | D03 | `BLOCKED` | `BLOCKED` | Owner confirmed Action-created PR permission; only private-repository branch protection remains blocked by the GitHub plan. |
| 2026-12-24 | D03 | `BLOCKED` | `DONE` | Owner accepted the no-cost mitigation: Action-created PRs, proven `test` checks, and the new safe-change approval workflow; paid branch protection is deferred. |
| 2026-12-24 | D01 | `VERIFY` | `DONE` | PR #1 merged; integrated GitHub validation and Cloudflare production deployment passed, and the monthly workflow is active on `main`. |
| 2026-12-24 | D02 | `VERIFY` | `DONE` | PR #2 merged; combined local tests, integrated GitHub validation, and Cloudflare production deployment passed. |
| 2026-12-24 | D04 | `BLOCKED` | `READY` | D01-D03 are complete and the shared GitHub/Cloudflare feedback loop is proven. |
| 2026-12-24 | M01 | `BLOCKED` | `READY` | D01 is complete; the first monthly GitHub refresh can run when selected for execution. |
| 2026-12-24 | D03 | `DONE` | `DONE` | Repository became public; GitHub protection now requires a PR and passing `test` check on `main`, so the temporary process-only workaround was retired. |
| 2026-12-24 | D04 | `READY` | `DONE` | PR #3 merged as `3ad95464`; validation and post-merge workflow activation passed. |
| 2026-12-24 | D05 | `BLOCKED` | `READY` | D04 is shipped; the first live EOD refresh is the next feedback loop. |
| 2026-12-24 | D05 | `READY` | `DONE` | PR #4 merged after run 51561623711 validated official 2026-12-23 data; production deployment passed and run 51562517682 confirmed a duplicate no-op. |
| 2026-12-24 | D06 | `BLOCKED` | `VERIFY` | Weekday schedule at 9:45 PM IST (16:15 UTC) enabled through PR #6; review the first five scheduled runs. |
| 2026-12-27 | Product baseline | — | `DONE` | Small Cap expansion #8/#9 and four-category/ticker release #10/#11 are shipped; 30 schemes, 701 ticker identities, 144 local tests, production/live checks passed. |
| 2026-12-27 | D06 | `VERIFY` | `VERIFY` | Two scheduled successes observed; three more runs, source audits, timing discrepancy review, and expanded-universe execution proof remain. |
| 2026-12-27 | D07 | `BLOCKED` | `READY` | D05 is done. Existing EOD date is under Methodology; prominent freshness/stale UI remains. |
| 2026-12-27 | D08 | — | `BLOCKED` | #7 remains open with legacy 289-identity same-date data vs current 608; new EOD proposals are suppressed. Closure requires authorization; do not merge. |
| 2026-12-27 | M01-M03 / S01 | — | Reviewed | Zero monthly cloud runs; monthly scheduling and durable Supabase archival are not implemented. Existing fixture tests are acknowledged; remaining CI E2E work is scoped under M02. No automation or infrastructure changed. |
| 2026-12-27 | D08 | `BLOCKED` | `DONE` | User authorized execution; #7 closed without merging at 17:12:49Z; branch/history retained and queue empty. |
| 2026-12-27 | M01 | `READY` | `BLOCKED` | Run 52143205494 obtained actionable Invesco/Union acquisition failures; 11 required AMCs downloaded, artifacts retained, completeness gate blocked publication. |
| 2026-12-27 | M02 | `BLOCKED` | `IN PROGRESS` | Five synthetic 30-scheme full-controller tests pass locally; required GitHub validation remains. No financial data or production asset edits. |
| 2026-12-27 | D06 | `VERIFY` | `VERIFY` | Manual run 52144470376 passed on the expanded inputs, actual snapshot `NO_CHANGES`, no PR; scheduled count remains 2/5. Duplicate path does not retain new raw files. |
| 2026-12-27 | M02 | `IN PROGRESS` | `DONE` | #12 merged as 9c3846c; PR checks and integrated run 52144972004 passed, all five new controller fixtures ran in CI. |
| 2026-12-27 | D07 | `READY` | `VERIFY` | User selected >3 India-calendar days. UI/helper implemented; eight JS tests plus desktop/mobile/date-boundary browser checks pass locally. CI/preview and production release decision remain. |
| 2026-12-27 | D07 | `VERIFY` | `VERIFY` | #13 is ready to integrate: required push/PR tests and Cloudflare preview build passed. Safe-change-loop pauses before production pending explicit approval; no financial datasets or schedules changed. |
| 2026-12-28 | D07 | `VERIFY` | `DONE` | User approved merge; #13 merged as 6ac058a. Integrated CI and production deployment passed; live browser checks and eight asset hashes verified. No financial dataset/schedule changes. |
| 2026-12-28 | D09 | — | `IN PROGRESS` | User requested the Kanban task and implementation. EOD auto-merge/morning catch-up scoped on the current branch; activation and live proof remain explicit boundaries. |
| 2026-12-28 | D09 | `IN PROGRESS` | `IN PROGRESS` | Local implementation verified: 58 focused checks, 175 Python tests OK (7 optional skips), 8 JS tests. Review-branch CI and credential/settings/production activation remain. |
| 2026-12-28 | D09 | `IN PROGRESS` | `VERIFY` | #15 implementation commit 31f94b2 passed push/PR GitHub validation and Cloudflare preview; ready for credential/settings and integration decision. No production activation or data changes. |
| 2026-12-28 | D09 | `VERIFY` | `VERIFY` | User approved integration; #15 merged as b5d7afd. Integrated CI and Cloudflare production build passed. Token not yet saved (user confirmed), auto-merge off; live-site checks returned HTTP 403 from this environment. Unattended publication remains unproved. |
| 2026-12-28 | D09 | `VERIFY` | `VERIFY` | Manual run 52271545959 passed credential/merge preflight and 58 tests; auto-merge enabled. Actual 2026-12-24 NO_CHANGES, no PR/merge. Setup verified; first genuine automatic data publication and scheduled evidence remain. |
| 2026-12-29 | U01 | — | `READY` | User confirmed Screener.in link scope and requested actionable Kanban tasks; Movement task recorded, implementation not started. |
| 2026-12-29 | U02 | — | `BLOCKED` | Scheme Holdings task recorded; depends only on U01 shared link behavior. |
| 2026-12-29 | U01 | `READY` | `IN PROGRESS` | Shared resolver, link rendering, underline/focus/touch styles and focused checks implemented on local branch `codex/screener-company-links`. |
| 2026-12-29 | U02 | `BLOCKED` | `IN PROGRESS` | Scheme Holdings reuses U01 helper; four-category/two-view browser checks pass. Both tasks ready to integrate pending decision. |
| 2026-12-29 | U01 / U02 | `IN PROGRESS` | `VERIFY` | User approved production release; merged current main into the release branch to retain EOD 2026-12-28. 175 Python tests OK (7 optional skips) and 13 JS checks pass. CI/deployment proof pending. |
| 2026-12-29 | U01 / U02 | `VERIFY` | `VERIFY` | Fresh headless Brave check passed all eight local category/view combinations; Bajaj Auto popup URL and original state preserved, 3px keyboard focus and 390px layout verified, no page errors. Required CI and production verification remain. |
| 2026-12-29 | U01 / U02 | `VERIFY` | `DONE` | User-approved #19 merged as 2de663a; integrated CI, Cloudflare production build, all eight live Brave views and nine asset hashes passed. Financial datasets unchanged; EOD 2026-12-28 retained. |
| 2026-12-29 | U03 | — | `DONE` | User-approved #21 merged as a84c705; integrated CI, Cloudflare production, 24 live responsive checks, Gmail handoff and nine asset hashes passed. D07 prominent-panel choice superseded; financial data unchanged. |
