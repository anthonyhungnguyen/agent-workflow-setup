# Repository Agent Guide

Keep this file short, concrete, and strictly scoped to this repository.

## Architecture & Map
- `src/` — core application/service code (`<entry-point>` is the main entrypoint)
- `tests/` — unit and integration tests
- `docs/solutions/` — concise root-cause notes for non-obvious fixed bugs

## Fast Verification Commands
- **Quick check (after edits):** `<single fast lint + unit test command>`
- **Full suite (before PR):** `<full test/build command>`
- **Typecheck / static check:** `<typecheck/compile command>`

## Repo-Specific Footguns & Banned Patterns
- Never `<banned pattern 1, e.g., call X directly from Y; use helper Z>`.
- Always `<invariant 1, e.g., run migration dry-run before editing schema>`.

## Corrections as Code
- When fixing a repeat bug or agent mistake, add a regression test, lint/CI check, or type constraint—not just a prose note.
- Record non-obvious subsystem gotchas in `docs/solutions/<slug>.md` (symptom, root cause, invariant) rather than bloating this file.
