# Protect public main

**Status:** Accepted on 2026-12-24

## Context

The repository is now public, so GitHub can enforce the review path that was
previously represented only by operating rules.

## Decision

- Changes to `main` require a pull request.
- The branch must be current and the GitHub Actions `test` check must pass.
- Review conversations must be resolved.
- Force pushes and branch deletion are blocked, including for administrators.
- No approving review is required because this is currently a solo side project;
  Codex still reviews and merges by the agreed operating flow.
- `$safe-change-loop` is reserved for high-risk production, canonical or
  financial-data, credential, destructive, and automation-enablement changes.

## Consequences

Routine implementation can move faster through a normal branch and CI without
repeating approval-boundary metadata on every task. Production and data-safety
gates remain explicit where their impact warrants them.
