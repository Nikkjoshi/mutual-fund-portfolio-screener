# Product roadmap

## P0 — Publish and use the POC

- Keep source history in GitHub.
- Host `stocks-to-read-ui/` as a public static website.
- Use `main` as the production branch; review changes on branches first.
- Keep raw AMC downloads, generated workbooks, and raw exchange files out of Git.

## P1 — Improve reliability

- [x] Sort Portfolio Changes by market cap in either direction within category and filter selections, with unavailable values last and a mobile control (2027-01-01).

- [x] Add a safe non-publishing monthly controller with a machine-readable report.
- [x] Separate normalized holdings from the optional Excel review artifact.
- [x] Add a coded completeness gate so an incomplete month cannot be published.
- [x] Close superseded EOD PR #7 without merging (D08); history preserved, proposal queue cleared on 2026-12-27.
- [ ] Verify the first five scheduled EOD runs (D06); two scheduled runs observed, plus a passing expanded-input manual no-op.
- [x] Keep the EOD date in the Price tooltip and Methodology without a market-age widget (U03/#21, 2026-12-29). User-approved presentation supersedes D07/#13; production CI/build, 24 live responsive checks and nine asset hashes passed.
- [ ] Complete the 30-scheme monthly cloud proof (M01). First November trial stopped safely on Invesco HTTP 403 and Union connection refusal; audit artifacts retained, production unchanged.
- [x] Integrate five representative full-controller CI fixtures (M02). #12 merged; 149 Python tests OK with seven optional original-file checks skipped, PR and post-merge GitHub validation passed.
- Record inconsistencies as GitHub Issues with the affected scheme, month, expected result, and evidence.
- [x] Open Screener.in research from company names in Movement and Holdings (U01/U02). Released through [PR #19](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/19) on 2026-12-29; integrated CI, production build, all eight live views and nine served asset hashes passed. Native Command-click keeps Brave on the current page.
- [x] Open Request another scheme in prefilled Gmail compose to `ailearnings610@gmail.com`, with category subject and message template (U03/#21). User verified authenticated compose locally; production new-tab handoff verified.
- Publish methodology, coverage, and data freshness clearly in the website.

## P2 — Automate and scale

- [x] Reuse existing AMC files for four category views and 30 supported schemes, with offline source reconciliation and category-preserving refreshes. Released on 2026-12-27 through [PR #10](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/10); production and all eight live category/view checks passed.
- [x] Separate holdings ticker metadata from price coverage; retain unavailable quotes without hiding financial holdings.
- [ ] Consider Large & Mid Cap as a separately approved extension; it is not part of the four-category release.

- [x] Enable weekday EOD refreshes at 9:45 PM IST; operational verification remains D06, not a second implementation task.
- [ ] Remove the daily human EOD merge (D09): validated EOD-only auto-merge, daily 7:30 AM IST catch-up, scoped credential and live cloud publication proof. Implementation integrated through #15; configured manual run 52271545959 passed authentication/merge preflight and safely returned NO_CHANGES. Genuine automatic data publication and scheduled proof remain.
- [ ] Schedule monthly portfolio discovery and publication checks after M01/M02 and cadence/notification decisions (M03).
- [ ] Set up durable raw-file archival in Supabase after the monthly cloud proof and project/credential choice (S01).
- Split AMC connectors, scheme configuration, normalized holdings, and presentation outputs.
- Move the canonical holdings layer to a versioned dataset or database before covering many categories.

For current task states, evidence and the exact next-agent queue, use
[P0_AUTOMATION_KANBAN.md](P0_AUTOMATION_KANBAN.md). The canonical normalized
history is already versioned in Git; a database migration is a future scaling
choice, not unfinished setup for the released 30-scheme static website.

