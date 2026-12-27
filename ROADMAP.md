# Product roadmap

## P0 — Publish and use the POC

- Keep source history in GitHub.
- Host `stocks-to-read-ui/` as a public static website.
- Use `main` as the production branch; review changes on branches first.
- Keep raw AMC downloads, generated workbooks, and raw exchange files out of Git.

## P1 — Improve reliability

- [x] Add a safe non-publishing monthly controller with a machine-readable report.
- [x] Separate normalized holdings from the optional Excel review artifact.
- [x] Add a coded completeness gate so an incomplete month cannot be published.
- Record inconsistencies as GitHub Issues with the affected scheme, month, expected result, and evidence.
- Add end-to-end tests using representative source workbooks.
- Publish methodology, coverage, and data freshness clearly in the website.

## P2 — Automate and scale

- [x] Reuse existing AMC files for four category views and 30 supported schemes, with offline source reconciliation and category-preserving refreshes. Released on 2026-12-27 through [PR #10](https://github.com/Nikkjoshi/mutual-fund-portfolio-screener/pull/10); production and all eight live category/view checks passed.
- [x] Separate holdings ticker metadata from price coverage; retain unavailable quotes without hiding financial holdings.
- [ ] Consider Large & Mid Cap as a separately approved extension; it is not part of the four-category release.

- Schedule daily EOD market-data refreshes.
- Schedule monthly portfolio discovery and publication checks.
- Split AMC connectors, scheme configuration, normalized holdings, and presentation outputs.
- Move the canonical holdings layer to a versioned dataset or database before covering many categories.

