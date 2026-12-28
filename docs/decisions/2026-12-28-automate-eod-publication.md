# Automatically publish validated daily EOD snapshots

**Status:** Accepted on 2026-12-28. The user approved integration and PR #15
merged as `b5d7afd897f55569f5b092548e3d5f237fca7d1b`. The operating board's
D09 owns configuration and live-run evidence; integration or a successful
no-op alone does not establish unattended changed-snapshot publication.

## Context

Official NSE/BSE acquisition, snapshot validation, required PR tests and
Cloudflare deployment already exist. The daily human merge prevents unattended
morning prices. Monthly AMC acquisition has independent blockers and lifecycle.

## Decision

- Keep protected-main PR delivery from
  [Protect public main](2026-12-24-protect-public-main.md). Permit the trusted
  EOD workflow to request squash auto-merge for exactly the generated price
  dataset and market-data audit manifest, pinned to its validated PR head.
  Code and monthly data changes retain normal review.
- Use a fine-grained, single-repository credential for checkout/push and PR/
  merge operations. Keep only Contents and Pull requests read/write, no token
  fallback, and fail on missing credentials or merge prerequisites.
- Preserve date, identity, >=99% price/market-cap coverage and regression gates.
  Reject mixed quote dates, manifest disagreement and stale input identities.
  Missing quotes remain null; a rejected candidate does not replace main data.
- Keep the weekday 9:45 PM IST run and add a daily 7:30 AM IST catch-up.
  Schedules are best effort; observed delays do not establish a different cron.
- Rebuild each candidate from current main. Replace only earlier managed,
  same-owner, EOD-only proposals; retain closed PRs, branches and audits. Stop
  visibly on unknown proposals or concurrent main changes. Do not force-push
  branches, bypass required checks or write directly to main.

## Consequences

Routine valid daily prices can publish without a person or running laptop.
The credential needs renewal, GitHub timing and exchange availability remain
external dependencies, and Cloudflare must finish deployment before visitors
receive a new snapshot. Existing freshness UI and failed-run evidence remain
necessary. D06's historical schedule observations are not proof of D09's
new auto-merge path. D09 requires one genuine changed-snapshot cloud cycle and
continued scheduled-operation evidence before being marked complete.
