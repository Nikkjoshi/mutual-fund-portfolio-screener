# Automation execution plan and status

This is the single operating board for daily market-data automation, monthly
portfolio refreshes, and later raw-file archival. Update task status and evidence
here as work moves from local implementation to GitHub and production.

**Last updated:** 2026-12-24

**Overall status:** D01-D05 are complete and D06 is in verification. The public
repository now enforces a pull request and the passing `test` check before
`main` changes. The weekday EOD workflow is scheduled; review the first five
scheduled runs before marking D06 done.

**Current priority:** Verify the weekday EOD schedule (D06) and prove the first monthly GitHub refresh (M01)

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
D03 Practical guardrails [DONE] ──┘                         └──────────── D07 Freshness warning

D01 ── M01 First monthly run ── M02 E2E fixtures ── M03 Monthly schedule

M01 + Supabase credentials ── S01 Raw-file archive
```

## Current status

| ID | Priority | Task | Status | Change stage | Blocked by | Current evidence / next action |
| --- | --- | --- | --- | --- | --- | --- |
| D01 | P0 | Publish the automation foundation | `DONE` | `RELEASED` | None | [PR #1](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/1) merged as `3141e250`; 42/42 combined local tests, the integrated GitHub `test` check, and the [Cloudflare production build](https://dash.cloudflare.com/f991edfa9240f6cc56e7ffb866123915/workers/services/view/mutual-fund-portfolio-screener/production/builds/8a70676d-7828-4680-91b7-e58fbc3d7483) passed. The monthly workflow is active on `main`. |
| D02 | P0 | Add EOD publication safety gates | `DONE` | `RELEASED` | None | [PR #2](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/2) merged as `5b80f3e7`; 15/15 focused tests, 42/42 combined local tests, the integrated GitHub `test` check, and the [Cloudflare production build](https://dash.cloudflare.com/f991edfa9240f6cc56e7ffb866123915/workers/services/view/mutual-fund-portfolio-screener/production/builds/2696e047-c29f-4eb4-8c92-62da219565c1) passed. |
| D03 | P0 | Adopt practical automation guardrails | `DONE` | `N/A` | None | Public `main` now requires a pull request, an up-to-date passing `test` check, and resolved conversations; force pushes and deletion are blocked, including for admins. |
| D04 | P0 | Deliver the manual EOD workflow | `DONE` | `RELEASED` | None | [PR #3](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/3) merged as `3ad95464`; local tests, GitHub validation, post-merge push validation, and workflow activation passed. |
| D05 | P0 | Prove one live EOD refresh | `DONE` | `RELEASED` | None | [Run 51561623711](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51561623711) validated official 2026-12-23 data; [PR #4](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/4) merged it, production deployment passed, and [run 51562517682](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51562517682) proved a duplicate is a clean no-op with no PR. |
| D06 | P0 | Enable the weekday EOD schedule | `VERIFY` | `RELEASED` | None | Weekday schedule at 9:45 PM IST (16:15 UTC), Monday-Friday, with manual dispatch retained, default scheduled lookback handling, and a guard that keeps at most one open `automation/eod-*` pull request. Review the first five scheduled runs, including a holiday or duplicate no-op, before marking done. |
| D07 | P1 | Show market-data freshness clearly | `BLOCKED` | `NOT STARTED` | D05 | Add a prominent EOD date and stale-data warning without representing missing prices as zero. |
| M01 | P1 | Prove the first monthly GitHub refresh | `READY` | `NOT STARTED` | None | Select a known published month and confirm a review PR or actionable audit failure after the P0 daily EOD path reaches its next safe pause. |
| M02 | P1 | Add representative monthly end-to-end fixtures | `BLOCKED` | `NOT STARTED` | M01 | Use findings from the first cloud run to cover the most important AMC formats and failure modes. |
| M03 | P1 | Enable monthly discovery checks | `BLOCKED` | `NOT STARTED` | M01, M02, schedule decision | Calculate the target month automatically and open at most one PR after completeness passes. |
| S01 | P2 | Archive original AMC files in Supabase | `BLOCKED` | `NOT STARTED` | M01, Supabase project and credentials | Upload and retrieve one complete month with matching SHA-256 hashes before expanding usage. |

## Integrated foundation

These capabilities are integrated into `main`. D04 will use them to prove the
manual EOD workflow feedback loop.

| Item | Status | Evidence |
| --- | --- | --- |
| Safe monthly controller | `DONE` | Stages outputs, validates the target month, runs tests, and writes `refresh_report.json`. |
| Monthly completeness gate | `DONE` | Missing supported scheme data fails before publication. |
| Normalized machine layer | `DONE` | JSON feeds both website generators and the optional Excel export. |
| Cloud-safe monthly mode | `DONE` | `--skip-workbook` removes the desktop Excel dependency. |
| Incremental holdings history | `DONE` | A new month can replace or extend versioned normalized history. |
| Manual monthly workflow | `DONE` | The active `Refresh monthly portfolios` workflow is available on GitHub `main`; its first live run remains M01. |
| Project test suite | `DONE` | The combined local D01+D02 tree passed all 42 declared tests in a dependency-complete temporary environment on 2026-12-24. |
| Live-source EOD probe | `DONE` | Isolated refresh selected 2026-12-22 and priced 288/289 securities without changing repository data. |
| Live EOD refresh proof | `DONE` | [Run 51561623711](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51561623711) validated official 2026-12-23 data; [PR #4](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/4) merged it, production deployment passed, and [run 51562517682](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/actions/runs/51562517682) proved a duplicate is a clean no-op with no PR. |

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
  - Treat an unchanged `asOf` date as `no_changes` without rewriting tracked files.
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
  - Open one PR only when a newer valid trading day exists.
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
- **Blocked by:** None; the weekday schedule is enabled on `main` at 9:45 PM
  IST (16:15 UTC). Review the first five scheduled runs before marking done.

### D07 — Show market-data freshness clearly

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
- **Blocked by:** D05.

### M01 — Prove the first monthly GitHub refresh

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
- **Blocked by:** D01.

### M02 — Add representative monthly end-to-end fixtures

- **Outcome:** Validation exercises representative AMC workbook structures through
  normalization and website-data generation.
- **Why it matters:** It catches changes in source files before they silently
  create wrong website data.
- **Feedback:** Detects source-format and parsing regressions before publication.
- **Acceptance:**
  - Test manifest, normalization, movement data, and scheme-history output.
  - Cover pre-launch blanks, missing months, zero holdings, and ISIN changes.
  - Run the fixtures in GitHub validation.
- **Blocked by:** M01.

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
- **Blocked by:** M01, M02, and the monthly schedule decision.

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

- Confirm the preferred daily run time; current recommendation is 9:30 PM IST.
- Choose the published month for the first monthly GitHub run.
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
