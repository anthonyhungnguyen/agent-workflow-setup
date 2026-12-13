# agent-workflow-setup

Portable configuration for Antigravity, Claude Code, and Codex CLI: two Antigravity rule plugins, two custom skills, and an installer that pulls the companion upstream skills.

## Workflow

```mermaid
flowchart TD
    req["Incoming Task"] --> base["Always-On Baseline: agent-workflow + skill-routing"]

    subgraph route["Task-Scoped Auto-Routing"]
        ui["UI / Frontend Edit"] --> imp["impeccable + craft-floor + hooks.json + polish"]
        qa["Web QA / E2E"] --> pw["playwright-cli (ARIA snapshots)"]
        bug["Bug / Test Failure"] --> dbg["systematic-debugging (root cause first, 3-fail halt)"]
        feat["Feature / Refactor"] --> dev["Implement (Context7, how, TDD, Trail of Bits)"]
        doc["Outward Prose (PR, RFC, README)"] --> hum["humanizer + tech-docs"]
    end

    base --> ui
    base --> qa
    base --> bug
    base --> feat
    base --> doc

    subgraph gate["Pre-Completion Quality Gate"]
        simp["Code Simplify (reviewer subagent / self-simplify)"] --> ver["verification-before-completion (fresh command + exit code)"]
    end

    imp --> simp
    pw --> simp
    dbg --> simp
    dev --> simp

    ver --> ship["Ready to Ship"]
    hum --> ship

    subgraph feedback["Feedback & Drift Loop"]
        audit["session-audit (meditate prune) + /learn"] --> sync["sync.sh -> GitHub + CI"]
    end

    ship -.-> audit
    sync -.-> base
```

## Contents

### Plugins (`plugins/`)
- **`skill-routing`**: Auto-triggers the right skill by task scope (`impeccable` for UI edits, `humanizer` for outward-facing prose, `playwright-cli` for automated E2E/QA checks, `systematic-debugging` for bugs/test failures, `verification-before-completion` before claiming work passes, and a `reviewer` subagent / self-simplify pass after substantial code edits).
- **`agent-workflow`**: The root engineering rules (`rules/AGENTS.md`, also installed as `~/.claude/CLAUDE.md`), an Antigravity-only workflow section (`rules/orchestration.md`: plan once, review gate, break-it pass), the `coder` / `reviewer` / `security-reviewer` / `breaker` subagents, and the `mr-create` / `mr-review` skills. There is no safety hook; the harness's own permission prompts are the guard.

### Custom Skills (`skills/`)
- **`tech-docs`**: Co-authoring and reviewing RFCs, technical specs, READMEs, Mermaid diagrams, and annotated product screenshots.
- **`session-audit`**: Extracts metrics and friction signals from local Antigravity `transcript.jsonl` logs to diagnose retry loops, prune stale rules/skills, promote recurring prose fixes to mechanical checks, and suggest rule improvements.

### Upstream Skills Installed by `install.sh`
- [`pbakaus/impeccable`](https://github.com/pbakaus/impeccable) — UI design commands, craft floor, deterministic slop detector (`detect`), and edit/stop hooks (`install.sh` runs `npx -y impeccable telemetry off` by default).
- [`blader/humanizer`](https://github.com/blader/humanizer) — Strips AI writing patterns from prose while keeping facts intact.
- [`microsoft/playwright-cli`](https://github.com/microsoft/playwright-cli) — Token-efficient browser automation and E2E testing over ARIA snapshots.
- [`obra/superpowers`](https://github.com/obra/superpowers) (`systematic-debugging`, `verification-before-completion`, `test-driven-development`) — Root-cause-first debugging, fresh-evidence verification gates, and strict Red/Green TDD.
- [`kepano/obsidian-skills`](https://github.com/kepano/obsidian-skills) (`obsidian-markdown`, `obsidian-bases`, `obsidian-cli`, `json-canvas`, `defuddle`) — Obsidian Markdown syntax, Bases views, CLI operations, JSON Canvas authoring, and clean web-to-Markdown extraction (`install.sh` also installs `npm install -g defuddle`).
- [`Agents365-ai/drawio-skill`](https://github.com/Agents365-ai/drawio-skill) (`drawio-skill`) — Editable `.drawio` architecture, UML/ERD, sequence, and network diagrams.
- [`trailofbits/skills`](https://github.com/trailofbits/skills) (`differential-review`, `sharp-edges`, `modern-cpp`, `property-based-testing`) — Security-focused differential PR review, footgun/insecure-API analysis, modern C++20/23/26 idioms, and property-based testing.
- [`poteto/how`](https://github.com/poteto/how) (`how`) — Parallel codebase exploration, senior-onboarding architecture explanations, and optional multi-angle critique.
- [`ibelick/skills`](https://github.com/ibelick/skills) (`extract-taste`) — Extracts palette, typography, type scale, components, and motion from any visual reference into an editable HTML/CSS canvas (`taste/`).
- [`emilkowalski/skills`](https://github.com/emilkowalski/skills) (`emil-design-eng`) — Tactile UI micro-interaction craft (press/hover states, popover origin, tooltip timing, motion feel).
- [`juliusbrussee/caveman`](https://github.com/juliusbrussee/caveman) (`caveman`) — Opt-in terse output mode (`/caveman`) that strips conversational filler while preserving code and technical facts.

### Repo-Level Templates (`templates/`)
- [`templates/repo-AGENTS.md`](templates/repo-AGENTS.md) — Starter project `AGENTS.md` (architecture map, fast verification commands, repo-specific footguns, and "corrections as code" notes).
- [`templates/repo-verify-skill/SKILL.md`](templates/repo-verify-skill/SKILL.md) — Starter project-local verification skill (`verify-project`) with `doctor` health check and a scoped feature verification table.

Copy either template into a repository's root (`AGENTS.md`) or `.agents/skills/verify-project/` when hardening a specific project.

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
./install.sh --no-claude-rules  # Leave ~/.claude/CLAUDE.md alone
```

`install.sh` copies `plugins/agent-workflow/rules/AGENTS.md` to `~/.claude/CLAUDE.md`, saving any different
previous copy next to your home folder first.

### Personal rules

Keep rules that only apply to you or your company out of this repo, so a reinstall never drops them and they are
never published:

- Claude Code: any `~/.claude/rules/*.md` file loads in every project alongside `~/.claude/CLAUDE.md`.
- Antigravity: a private plugin, e.g. `~/.gemini/config/plugins/agent-workflow-private/` with a `plugin.json`
  and `rules/AGENTS.md`. `install.sh` never touches it.

### OpenCode v2

Run `./opencode/install.sh` separately with Python 3 available. It backs up your OpenCode config,
prints the backup path, then replaces `AGENTS.md` and installs four agents and the `mr-create` and
`mr-review` skills. It leaves `opencode.json` intact. The root rules at the top of `opencode/AGENTS.md`
must match `plugins/agent-workflow/rules/AGENTS.md`; CI checks this. Earlier versions installed a shell
safety plugin; remove `~/.config/opencode/plugins/agent-workflow/` by hand if you have it.

The coder uses `openai/gpt-6-luna`. The two read-only reviewers and the breaker use
`openai/gpt-6.3-astra`. If your provider uses different model IDs, edit the `model` fields
in `opencode/agents/` before installing.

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

When you edit `skill-routing`, `agent-workflow`, `tech-docs`, or `session-audit` on your machine, pull them back into this repository without overwriting local-only rules:

```bash
./sync.sh
```

`sync.sh` copies the live directories into `plugins/` and `skills/`, replaces `$HOME` with `~`, applies any machine-local sanitization rules from `~/.config/agent-workflow-setup/sanitize.json` (kept outside the repo), checks shell syntax and plugins, and prints `git status` / `git diff --stat` for review.

## Credits and Licenses

- Custom plugins and skills in this repository are original configurations.
- `impeccable` (`pbakaus/impeccable`), `humanizer` (`blader/humanizer`), `playwright-cli` (`microsoft/playwright-cli`), `superpowers` (`obra/superpowers`), `obsidian-skills` (`kepano/obsidian-skills`), `drawio-skill` (`Agents365-ai/drawio-skill`), `trailofbits/skills`, `poteto/how`, `ibelick/skills`, `emilkowalski/skills`, and `juliusbrussee/caveman` remain under their respective upstream licenses and are downloaded from their official repositories during install.
