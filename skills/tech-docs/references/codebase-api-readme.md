# Codebase, README, API, CLI & Agent Docs

Use this reference when documenting software interfaces, repositories, APIs, CLIs, or agent instructions. **Always inspect the actual codebase, manifests, schemas, and `--help` output before drafting.**

---

## 1. README Blueprint

Every project README should answer *what it is, why it matters, and how to run it* as fast as possible:

1. **Project name & one-line value proposition** — Clear, literal summary.
2. **Quickstart** — Maximum **3 commands** from zero to visible output, copy-paste friendly, using sensible defaults (no mandatory config marathon just to try it).
3. **Installation** — Listed in preference order (recommended package manager, Homebrew/Docker, from source). Clearly mark alpha/pre-release variants.
4. **Configuration** — Environment variables, config files, and CLI flags with types, defaults, and a complete working example.
5. **Usage** — Common real-world patterns with runnable snippets and expected output.
6. **API / Full Docs link** — Link to dedicated reference docs instead of bloating the README.
7. **Contributing & License** — Concise pointers to `CONTRIBUTING.md` and `LICENSE`.

---

## 2. API Documentation Patterns

### Endpoint Reference Structure (Consistent Order)

```text
METHOD   Canonical URI path (e.g., /v2/customers/{id})
SUMMARY  One-line operation summary
AUTH     Required scheme, token type, and scopes/permissions
PARAMS   Path, query, header, and cookie parameters (type, required/optional, default, constraints)
BODY     Request schema and field constraints (for POST/PUT/PATCH)
RESPONSE Blocks per status code (200, 201, 204, 400, 401, 404, 429, etc.)
ERRORS   Machine error codes, triggers, and recovery actions
EXAMPLES Minimal happy-path + error-case examples (curl and/or SDK)
```

### Grouping & REST Conventions

- Order pages: **Overview & Auth** -> **Resources grouped by domain** -> **Webhooks / Events** -> **Error Codes & Rate Limits**.
- Within each resource: **List (`GET` collection) -> Retrieve (`GET` item) -> Create (`POST`) -> Update (`PUT`/`PATCH`) -> Delete (`DELETE`)**.
- Document idempotency, pagination (`cursor`/`limit` vs `offset`), rate limits, and auth headers explicitly.
- Keep examples executable: show real headers, valid payloads, and realistic response JSON (never leave unexplained `...` inside copyable payloads unless clearly marked).

---

## 3. CLI Help Text & Reference

Follow `clig.dev` / POSIX conventions so both humans and scripts can rely on the interface:

- **Default / no-args output:** Compact `Usage:`, 1-line summary, grouped `Commands:`, core `Options:` (`--help`, `--version`), and `Run '<tool> <command> --help' for more info`.
- **Flags:** Pair short and long forms where helpful (`-f, --format <type>`), show defaults `(default: json)`, and state accepted enum values.
- **Subcommands:** Group consistently (`create`, `list`, `get`, `update`, `delete`).
- **Environment variables:** Document variable names, defaults, and precedence order (e.g., `CLI flag > env var > config file > built-in default`).
- **Exit codes:** Document non-zero exit codes explicitly (`0` success, `1` general error, `2` invalid usage/parse error, plus domain-specific codes).
- **Output formats:** Distinguish human-readable stdout from `--json` / machine-readable output and note what goes to `stderr`.

---

## 4. Agent-Facing Documentation (`AGENTS.md` / `SKILL.md`)

Agents read instruction files sequentially and rely on metadata for progressive disclosure:

- **Frontmatter (`SKILL.md`):** `name` (lowercase kebab-case matching folder) and third-person `description` stating **what** it does, **when** to trigger, and **when NOT** to trigger.
- **Trigger table:** Map user intents to exact workflows or commands.
- **Loading order / References table:** State which `references/*.md` or files to load on demand and why, keeping the entrypoint lean.
- **Output & Verification contract:** Specify exact deliverable format and how the agent verifies success (tests, dry-runs, schema checks).
- **Pitfalls:** List common failure modes and constraints up front.

---

## 5. Runbook & Troubleshooting Blueprint

Optimize for an on-call engineer reading under incident pressure:

1. **Symptom / Alert:** Exact alert name, metric threshold, or error log that triggers this runbook.
2. **Impact & Blast Radius:** User-facing impact and severity; which services/SLOs are affected.
3. **Triage Commands:** Copy-paste diagnostic commands (`kubectl`, SQL, curl, log queries) with what healthy vs. broken output looks like.
4. **Mitigation / Rollback:** Ordered safe recovery steps (feature flag toggle, scale, rollback command) plus explicit preconditions/warnings before destructive actions.
5. **Verification & Escalation:** How to confirm recovery and who/which channel owns escalation if mitigation fails.
