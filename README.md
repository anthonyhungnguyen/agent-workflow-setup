# agent-workflow-setup

Portable configuration for Antigravity, Claude Code, and Codex CLI: two Antigravity rule plugins, two custom skills, and an installer that pulls the companion upstream skills.

## Contents

### Plugins (`plugins/`)
- **`skill-routing`**: Auto-triggers the right skill by task scope (`impeccable` for UI edits, `humanizer` for outward-facing prose, `playwright-cli` for automated E2E/QA checks, `systematic-debugging` for bugs/test failures, `verification-before-completion` before claiming work passes, and `diff-review` / self-simplify passes after substantial code edits).
- **`agent-workflow`**: Engineering guardrails covering risky-change awareness, verification against actual diffs, PR/MR hygiene, and plugin/global hygiene tests.

### Custom Skills (`skills/`)
- **`tech-docs`**: Co-authoring and reviewing RFCs, technical specs, READMEs, Mermaid diagrams, and annotated product screenshots.
- **`session-audit`**: Extracts metrics and friction signals from local Antigravity `transcript.jsonl` logs to diagnose retry loops and suggest rule improvements.

### CLI Helpers (`bin/`)
- **`diff-review`**: Installed to `~/.local/bin/diff-review`. Runs a fresh, read-only `agy` pass over `<merge-base>..working-tree` checking correctness, security, and code simplification.

### Upstream Skills Installed by `install.sh`
- [`pbakaus/impeccable`](https://github.com/pbakaus/impeccable) — UI design commands, craft floor, deterministic slop detector (`detect`), and edit/stop hooks (`install.sh` runs `npx -y impeccable telemetry off` by default).
- [`blader/humanizer`](https://github.com/blader/humanizer) — Strips AI writing patterns from prose while keeping facts intact.
- [`microsoft/playwright-cli`](https://github.com/microsoft/playwright-cli) — Token-efficient browser automation and E2E testing over ARIA snapshots.
- [`obra/superpowers`](https://github.com/obra/superpowers) (`systematic-debugging`, `verification-before-completion`, `test-driven-development`) — Root-cause-first debugging, fresh-evidence verification gates, and strict Red/Green TDD.
- [`kepano/obsidian-skills`](https://github.com/kepano/obsidian-skills) (`obsidian-markdown`, `obsidian-bases`, `obsidian-cli`, `json-canvas`, `defuddle`) — Obsidian Markdown syntax, Bases views, CLI operations, JSON Canvas authoring, and clean web-to-Markdown extraction (`install.sh` also installs `npm install -g defuddle`).
- [`Agents365-ai/drawio-skill`](https://github.com/Agents365-ai/drawio-skill) (`drawio-skill`) — Editable `.drawio` architecture, UML/ERD, sequence, and network diagrams.
- [`trailofbits/skills`](https://github.com/trailofbits/skills) (`differential-review`, `sharp-edges`, `modern-cpp`, `property-based-testing`) — Security-focused differential PR review, footgun/insecure-API analysis, modern C++20/23/26 idioms, and property-based testing.

## Prerequisites

- `git`, `curl`, and `python3`
- Node.js 20+ (`npm` and `npx`) for `impeccable`, `@playwright/cli`, and `defuddle`
- `agy` CLI (optional; used at the end of `install.sh` to validate installed plugins)

## Install

```bash
git clone https://github.com/anthonyhungnguyen/agent-workflow-setup.git
cd agent-workflow-setup
./install.sh
```

Start a new session or reload Antigravity after running `./install.sh`.

### Options

```bash
./install.sh --skip-external    # Install only plugins/ and skills/ from this repo
./install.sh --no-claude-links  # Skip creating symlinks under ~/.claude/skills/
```

## Managing Plugins

Toggle automatic skill routing on or off in Antigravity without removing the skills:

```bash
agy plugin disable skill-routing
agy plugin enable skill-routing
```

`install.sh` installs Chromium (`chrome-for-testing`) for `playwright-cli` automatically. If you need Firefox or WebKit engines, run:

```bash
playwright-cli install-browser firefox
playwright-cli install-browser webkit
```

## Syncing Local Changes Back

When you edit `skill-routing`, `agent-workflow`, `tech-docs`, `session-audit`, or `diff-review` on your machine, pull them back into this repository without overwriting local-only rules:

```bash
./sync.sh
```

`sync.sh` copies the live directories into `plugins/`, `skills/`, and `bin/`, replaces `$HOME` with `~`, applies any machine-local sanitization rules from `~/.config/agent-workflow-setup/sanitize.json` (kept outside the repo), checks shell syntax and plugins, and prints `git status` / `git diff --stat` for review.

## Credits and Licenses

- Custom plugins and skills in this repository are original configurations.
- `impeccable` (`pbakaus/impeccable`), `humanizer` (`blader/humanizer`), `playwright-cli` (`microsoft/playwright-cli`), `superpowers` (`obra/superpowers`), `obsidian-skills` (`kepano/obsidian-skills`), `drawio-skill` (`Agents365-ai/drawio-skill`), and `trailofbits/skills` remain under their respective upstream licenses and are downloaded from their official repositories during install.
