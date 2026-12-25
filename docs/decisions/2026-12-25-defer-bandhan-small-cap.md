# Defer Bandhan Small Cap Fund onboarding

**Status:** Accepted on 2026-12-25

## Context

Bandhan's official monthly listing publishes dated Small Cap Fund disclosure
posts, but the posts expose no ordinary public workbook anchor. A fresh check on
2026-12-25 for 2026-08 through 2026-11 returned HTTP 200 with the expected dated
titles and no `.xls`/`.xlsx` links. The encrypted JavaScript attachment service
remained unresolved after two attempts. Existing local files are not sufficient
evidence of repeatable public acquisition.

## Decision

- Keep Bandhan Small Cap Fund out of required supported coverage, canonical
  generated datasets, and the website until a reliable public workbook path is
  available.
- Keep the tracker row `Blocked` with the current evidence.
- Do not weaken workbook validation, reconstruct encrypted attachments, or
  substitute another scheme's portfolio or unofficial files.
- Revisit only when a normal official public workbook URL with source-page
  provenance (or an authorized connected file-library source) can be acquired
  repeatably.

## Consequences

The seven other viable new schemes can be integrated and released without
being blocked by Bandhan. Bandhan remains visible as a known gap rather than a
silent omission.
