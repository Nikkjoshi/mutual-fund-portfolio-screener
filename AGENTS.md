# Agent quick start

Read `PROJECT_MANIFEST.yaml` before opening source files. It is the concise map of each pipeline component, its input, and its output.

When creating or renaming files:

- Use descriptive `verb_object_optional-scope` names for executable code.
- Name generated data by what it contains.
- Add a short purpose, input, output, and run-command header to new executables.
- Register every important pipeline file in `PROJECT_MANIFEST.yaml` in the same change.
- Keep conventional entry-point names such as `README.md`, `AGENTS.md`, and `index.html` when tools depend on them.

The processing order is:

`AMC files → consolidated holdings workbook → portfolio movement data → website`

Daily EOD market data is a separate branch joined to portfolio movements by ISIN. The current website loads both generated datasets.

Do not treat missing fund data as a zero holding or publish an incomplete month. Preserve original AMC downloads, and update `PROJECT_MANIFEST.yaml` when changing the project structure.

## Safe change delivery

Use `$safe-change-loop` for high-risk changes: production publication,
canonical or financial data, credentials, destructive operations, or enabling
automation. Ordinary branch-based code, tests, and documentation use the normal
pull-request and required-CI flow without an extra approval pause.

## Feature closeout

Run this closeout only when the user explicitly marks a feature as completed,
approved, or shipped. Do not treat an implementation attempt by itself as
confirmation that the feature is complete.

After verifying the completed feature:

- Update `PROJECT_MANIFEST.yaml` when components, inputs, outputs, ownership, or
  the processing flow changed.
- Update `README.md` when user-visible capabilities, setup, operating steps, or
  run commands changed.
- Update `ROADMAP.md` or the active project board when planned work was completed
  or the next priority changed.
- Record a concise decision under `docs/decisions/` only for a material choice
  that future work must preserve, such as architecture, canonical data source,
  interface contract, deployment, security, or publishing rules. Do not create
  decision records for routine implementation details.
- When a material decision replaces an earlier recorded decision, mark the old
  record `Superseded` and link it to the replacement. Preserve the original
  rationale instead of silently rewriting history.
- Keep permanent documentation concise and current. Do not copy chat transcripts,
  routine command output, temporary dead ends, or facts already owned by another
  canonical file.
- Report which permanent files were updated and what verification supports the
  closeout.

Do not automatically delete, archive, or rewrite handoff files during closeout.
Identify any handoff that appears resolved and ask the user whether to keep,
archive, or remove it.

