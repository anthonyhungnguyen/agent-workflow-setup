---
name: tech-docs
description: >-
  Write, co-author, review, and restructure technical documentation including
  RFCs, design docs, technical specs, ADRs, READMEs, API references, CLI help,
  runbooks, developer guides, user guides, UI walkthroughs, annotated product
  screenshots, and Mermaid diagrams (architecture, sequence, flow, ERD, state)
  in English or Vietnamese. Do not use for marketing copy, editorial blog prose,
  or standalone creative rewriting.
license: MIT
---

# Technical Documentation Skill

Write documentation that is grounded in actual code and decisions, structured for the reader's job, and cheap to maintain.

## Mode Router

Load **only** the reference file(s) matching the task before drafting or editing:

| Document / Task Type | Load References |
| :--- | :--- |
| **Design Doc, RFC, Technical Spec, ADR, Proposal** (high-context engineering docs requiring alignment) | [references/coauthoring-rfc.md](references/coauthoring-rfc.md) + [references/style-guide.md](references/style-guide.md) |
| **README, API Reference, CLI Help, Runbook, `AGENTS.md` / `SKILL.md`** | [references/codebase-api-readme.md](references/codebase-api-readme.md) + [references/style-guide.md](references/style-guide.md) |
| **Review Existing Doc** (audit accuracy vs code, missing prereqs/edge cases/rollback, Diátaxis intent mix, clarity & Anti-AI-Slop; report prioritized findings before editing unless asked to rewrite) | [references/style-guide.md](references/style-guide.md) + [references/diataxis-architecture.md](references/diataxis-architecture.md) |
| **Audit, Split, or Restructure Existing Docs** (Diátaxis quadrant alignment) | [references/diataxis-architecture.md](references/diataxis-architecture.md) + [references/style-guide.md](references/style-guide.md) |
| **Diagrams in Docs** (architecture, request flows, sequence, ERD, state machines in Mermaid) | [references/diagrams-mermaid.md](references/diagrams-mermaid.md) |
| **Product Screenshots & UI Walkthroughs** (capture live web app UI, highlight elements, number steps, auto-blur PII/sensitive data, insert into docs) | [references/product-screenshots.md](references/product-screenshots.md) + [references/style-guide.md](references/style-guide.md) |

## Universal Core Principles

1. **Ground every claim in reality.** Inspect the actual codebase, schemas, CLI `--help`, config files, or user-provided specs first. Never invent defaults, flags, limits, or product behavior; mark missing facts as `[TBD]` or ask.
2. **Document the interface, not internal implementation.** Explain what the system/API/command does, expects, guarantees, and returns. Leave internal code mechanics to source comments unless writing an architecture/explanation doc.
3. **Every doc is a maintenance liability.** Prefer fewer, complete pages over sprawling docs. Link to authoritative contracts (schemas, OpenAPI specs, ADRs) instead of duplicating them.
4. **Show, don't just tell.** Back concepts, APIs, and configs with minimal, runnable examples, request/response pairs, and verification commands.
5. **Bilingual EN/VI rule.** Match the user's language (or the repo's doc language). When writing in Vietnamese, keep standard engineering terms in English (`endpoint`, `payload`, `idempotent`, `rollback`, `latency`, `rate limit`) and write direct, active Vietnamese instead of literal translations of English phrasing.

## Optional Final Pass

For high-visibility RFCs, READMEs, or developer guides, run the **Anti-AI-Slop Pass** in [references/style-guide.md](references/style-guide.md) on prose sections—keeping all code blocks, commands, file paths, tables, YAML frontmatter, and factual claims unchanged.

---
*Synthesized from `anthropics/skills` (`doc-coauthoring`), `magnus919/agent-skills` (`technical-documentation`), `Neeeophytee/agent-stylebooks` (`google-developer-docs`), Diátaxis (`github/awesome-copilot` `documentation-writer`), and `softaworks/agent-toolkit` (`mermaid-diagrams`).*
