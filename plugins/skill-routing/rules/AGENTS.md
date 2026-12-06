# Skill Auto-Routing

Load the matching skill only when a task falls in its scope; skip all rules below otherwise.

## 1. User-Facing UI Edits → `impeccable`
Applies **only** to user-facing UI (HTML, CSS/SCSS/Tailwind, JSX/TSX, Vue, Svelte, SwiftUI, Compose, Flutter). Skip for backend, CLI, infra, test-only, or pure copy/docs edits.
- **Before UI edits**: Read `~/.gemini/config/skills/impeccable/SKILL.md` (setup context + `reference/craft-floor.md`).
- **Verification**: File edits are already checked automatically by `~/.gemini/config/hooks.json`; run `~/.gemini/config/skills/impeccable/scripts/impeccable detect <url>` when verifying a live dev server.
- **Substantial UI changes** (new pages, layouts, components, redesigns): Run a `polish` pass before finishing (`critique`/`audit` on explicit request or major surfaces).

## 2. Outward-Facing Prose → `humanizer`
Applies **only** when drafting or finalizing outward-facing prose (PR/MR descriptions, release notes, READMEs, RFCs/docs, Confluence/Google Docs, emails, team updates). Skip for chat replies, code diffs, short commit messages, and quick Q&A.
- Apply `~/.agents/skills/humanizer/SKILL.md` to strip AI tells while keeping every technical fact, number, identifier, link, and code block intact.

## 3. Automated Web QA & Playwright Tests → `playwright-cli`
Applies to headless/scripted E2E checks, DOM/console/network verification after UI edits, automated screenshots, and Playwright test authoring/debugging.
- Follow `~/.agents/skills/playwright-cli/SKILL.md` (pass `--browser=chromium` if system Chrome is unavailable) and close temporary sessions (`playwright-cli close` / `close-all`) when done.
- Keep visual interactive browsing, authenticated personal apps, and explicit browser previews on Antigravity's built-in `browser` subagent.

## 4. Bugs & Test Failures → `systematic-debugging`
Applies when diagnosing bugs, failing tests, build errors, performance regressions, or unexpected runtime behavior. Skip for straightforward new features or pure Q&A.
- Follow `~/.agents/skills/systematic-debugging/SKILL.md`: reproduce and prove root cause before editing; if 3 fix attempts fail, stop and question the assumption/architecture.

## 5. Before Claiming Done / Passing → `verification-before-completion`
Applies right before claiming any fix, refactor, test suite, build, or PR passes or is complete. Skip for read-only Q&A.
- Follow `~/.agents/skills/verification-before-completion/SKILL.md`: run the verification command fresh after the final edit and inspect full output and exit code.

## 6. Post-Implementation Code Simplification → `diff-review` / Simplify Pass
Applies after substantial code changes (features, refactors, multi-file diffs) before opening a PR/MR or wrapping up, and when asked to simplify code. Skip for tiny one-line edits or pure docs.
- Run `diff-review <base>` on substantial/multi-file or risky diffs and fix concrete findings; on smaller non-trivial diffs, do a brief self-simplify pass over `git diff` (remove dead code, reuse helpers, flatten unnecessary abstractions/boilerplate, drop restating comments) without changing behavior or weakening tests.
- Re-run verification (`verification-before-completion`) after simplification edits.
