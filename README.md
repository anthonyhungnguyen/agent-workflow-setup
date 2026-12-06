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
- [`obra/superpowers`](https://github.com/obra/superpowers) (`systematic-debugging`, `verification-before-completion`) — Root-cause-first debugging and fresh-evidence verification gates.
- [`kepano/obsidian-skills`](https://github.com/kepano/obsidian-skills) (`obsidian-markdown`, `obsidian-bases`, `obsidian-cli`, `json-canvas`) — Obsidian Markdown syntax, Bases views, CLI operations, and JSON Canvas authoring.
- [`Agents365-ai/drawio-skill`](https://github.com/Agents365-ai/drawio-skill) (`drawio-skill`) — Editable `.drawio` architecture, UML/ERD, sequence, and network diagrams.

## Prerequisites

- `git`, `curl`, and `python3`
- Node.js 20+ (`npm` and `npx`) for `impeccable` and `@playwright/cli`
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

If you want Playwright headed browsers on a fresh machine, run:

```bash
playwright-cli install-browser
```

## Credits and Licenses

- Custom plugins and skills in this repository are original configurations.
- `impeccable` (`pbakaus/impeccable`), `humanizer` (`blader/humanizer`), `playwright-cli` (`microsoft/playwright-cli`), `superpowers` (`obra/superpowers`), `obsidian-skills` (`kepano/obsidian-skills`), and `drawio-skill` (`Agents365-ai/drawio-skill`) remain under their respective upstream licenses and are downloaded from their official repositories during install.
