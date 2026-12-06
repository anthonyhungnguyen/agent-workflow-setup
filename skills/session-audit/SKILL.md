---
name: session-audit
description: >-
  Audit past Antigravity conversation transcripts over a time window to diagnose
  friction, errors, retry loops, correction patterns, and skill/tool usage, prune
  stale rules/skills, promote recurring prose corrections into deterministic checks,
  and propose optimal workflows. Use when the user asks to audit sessions, review
  past chats, prune rules, or optimize their AI workflow. Do not use for debugging
  a single active code issue.
license: MIT
---

# Session Audit & Workflow Optimizer

Analyze past Antigravity sessions systematically using deterministic signal extraction first, then synthesize concrete, evidence-backed workflow improvements.

## Workflow

1. **Extract deterministic signals first (never load raw `transcript.jsonl` files wholesale):**
   Run the extractor script for the requested window (default 14 days), excluding the current audit session:
   ```bash
   python3 ~/.agents/skills/session-audit/scripts/extract_sessions.py \
     --days 14 \
     --exclude "${ANTIGRAVITY_CONVERSATION_ID:-}"
   ```
   Use `--format json` when programmatic aggregation is needed.

2. **Targeted deep-dive (optional, max 2-3 sessions):**
   Only read specific snippets of the top 2-3 highest-friction `transcript.jsonl` files when an error or correction snippet in the digest is ambiguous. Never dump entire transcripts into context.

3. **Synthesize with strict evidence rules:**
   - **Cite evidence:** Every friction point or recommendation must link to real session IDs (`conversation://<conversation-id>`).
   - **Recurrence threshold:** Only propose permanent `AGENTS.md` rules or new skills for patterns observed across **>= 2 sessions** (or high-cost repeated loops). Place single-session findings under *Early Signals / Observations* rather than permanent rule changes.
   - **Actionability:** Propose exact, copy-ready rule lines, skill edits, or routing heuristics (e.g., when to start with `/grill-me`, `/plan`, `tech-docs`, or direct execution) rather than generic advice.

4. **Prune & Reconcile Pass (`meditate`):**
   Inspect active global/repo rules (`agent-workflow`, `skill-routing`, project `AGENTS.md`) and installed skills against the extracted session evidence to surface:
   - **Prune candidates:** unused skills, routing triggers that never fired or added unnecessary turns, rules that modern models already follow natively, and prose rules duplicating mechanical hooks (`hooks.json`).
   - **Contradictions:** conflicting instructions across rules, skills, and hooks.
   - **Promote prose → code:** recurring corrections currently written in markdown that should instead become a repo test, linter rule, CI check, or verification script.

5. **Output format:**
   Write a clean Markdown report (as an artifact or target note) with these sections:
   - **Executive Metrics:** Session count, turns, token & cache efficiency, top tools/models.
   - **Top Friction Points:** Ranked bottlenecks with `conversation://<id>` citations and root causes.
   - **Proposed Rule Patches (`AGENTS.md`):** Concrete rule additions/edits backed by recurring corrections.
   - **Prune & Promote Candidates:** Rules/skills to delete or simplify, contradictions to resolve, and prose guardrails to convert into deterministic checks.
   - **Skill & Tooling Hygiene:** Loaded vs. unused custom skills, missing triggers, redundant plugins.
   - **Optimal Workflow Blueprint:** Tailored routing guide mapping the user's actual task types to the fastest reliable Antigravity workflow.

6. **Safety Guardrail:**
   Audit runs—especially scheduled automations—must **ONLY** produce the report and proposed patches/diffs. **Never** modify `AGENTS.md`, `SKILL.md`, or plugin configs automatically without explicit user approval.
