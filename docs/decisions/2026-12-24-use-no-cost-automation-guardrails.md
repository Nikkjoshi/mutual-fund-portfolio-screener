# Use no-cost automation guardrails

**Status:** Superseded on 2026-12-24 by
[`2026-12-24-protect-public-main.md`](2026-12-24-protect-public-main.md)

## Context

The repository is private, and enforced branch protection is not available on
the current GitHub plan. Automation still needs a safe way to propose changes
without publishing unchecked work to the live website.

## Decision

- GitHub Actions may create review pull requests.
- Automated changes must pass the project tests.
- Agents use `$safe-change-loop` to verify substantive changes in a reversible
  environment before integration or release.
- Integration or release waits for explicit approval unless it was already
  authorized.
- Cloudflare continues to deploy only from `main`.
- Paid branch protection is deferred, not treated as available.

## Consequences

This closes D03 with a practical no-cost process, but it is not the same as a
platform-enforced lock. Reconsider paid branch protection if more collaborators
join, the repository becomes public, or the operating rules prove insufficient.
