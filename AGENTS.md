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

