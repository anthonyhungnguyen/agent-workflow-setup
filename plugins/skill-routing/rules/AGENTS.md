# Skill Auto-Routing

Automatically load the matching installed skill only when a task falls in its scope; skip all rules below when outside scope.

## 1. User-Facing UI Edits → `impeccable`
Applies **only** when creating or modifying user-facing UI (HTML, CSS/SCSS/Tailwind, JSX/TSX, Vue, Svelte, SwiftUI, Compose, Flutter). Skip for backend, CLI, infra, test-only, or pure copy/docs edits.
- **Before UI edits**: Read and follow `~/.gemini/config/skills/impeccable/SKILL.md` (including its setup context check and `reference/craft-floor.md`).
- **Before finishing UI edits**: Run `~/.gemini/config/skills/impeccable/scripts/impeccable detect --changed` (or target modified files/dev URL outside git) and resolve primary findings without unjustified rule suppression.
- **Substantial UI changes** (new pages, layouts, components, redesigns): Run a `polish` pass before wrapping up; reserve full `critique`/`audit` for explicit requests or major surfaces.

## 2. Outward-Facing Prose → `humanizer`
Applies **only** when drafting, editing, or finalizing outward-facing prose: PR/MR descriptions, release notes, READMEs, RFCs/design docs, Confluence/Google Docs, emails, or Slack/team updates. Skip for normal chat replies, code changes, diffs, short commit messages, and quick Q&A.
- Before finalizing, read and apply `~/.agents/skills/humanizer/SKILL.md` to strip AI writing tells (not-X-but-Y contrasts, staged openers, one-line closers, forced triads, inflated claims, stock AI words, dash overuse, filler).
- Keep every technical fact, number, identifier, link, and code block intact; match direct engineering prose (or the user's sample voice).

## 3. Automated Web QA & Playwright Tests → `playwright-cli`
Applies when running headless/scripted E2E or QA checks on web apps/local dev servers, verifying flows/DOM/console/network after UI edits, taking automated verification screenshots, or writing/debugging Playwright tests.
- Read and follow `~/.agents/skills/playwright-cli/SKILL.md` and drive pages via `playwright-cli`; close temporary sessions (`playwright-cli close` / `close-all`) when finished.
- **Do not** use `playwright-cli` in place of Antigravity's built-in `browser` subagent for visual interactive browsing, authenticated personal web apps, or when the user asks to open/preview a page in the browser UI.

## 4. Bugs, Test Failures & Unexpected Behavior → `systematic-debugging`
Applies when diagnosing any bug, failing test, build error, performance regression, or unexpected runtime behavior. Skip for straightforward new feature work or pure docs/questions.
- Read and follow `~/.agents/skills/systematic-debugging/SKILL.md`: reproduce and prove root cause **before** editing code; if 3 fix attempts fail, stop and question the assumption/architecture instead of guessing again.

## 5. Before Claiming Done / Passing → `verification-before-completion`
Applies right before claiming any fix, refactor, test suite, build, or PR is complete or passing. Skip for pure Q&A or read-only explanations.
- Read and follow `~/.agents/skills/verification-before-completion/SKILL.md`: run the exact verification command fresh after the final edit, inspect full output and exit code, and base claims strictly on observed evidence.

## 6. Post-Implementation Code Simplification → `diff-review` / Simplify Pass
Applies after substantial code changes (new features, refactors, or multi-file diffs) before opening a PR/MR or wrapping up, and whenever asked to simplify/clean up code. Skip for tiny one-line edits, pure docs, or trivial config changes.
- Run `diff-review <base>` (fresh read-only pass covering Correctness, Security, and Simplify) on substantial/multi-file diffs or risky changes, and fix concrete findings; on smaller non-trivial diffs, do a brief self-simplify pass directly over `git diff`.
- Focus strictly on removing dead code, reusing existing helpers instead of duplicating logic, flattening unnecessary abstractions or over-defensive boilerplate, and dropping comments that restate code—without changing behavior or weakening tests.
- Re-run verification (`verification-before-completion`) after applying simplification edits.
