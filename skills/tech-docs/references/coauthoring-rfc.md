# Co-Authoring RFCs, Design Docs, Technical Specs & ADRs

Use this workflow for high-context engineering documents where decisions, trade-offs, and hidden assumptions live in the author's head or scattered across repos and docs.

## Workflow Selection

Pick the lightest workflow that fits the doc's ambiguity:
1. **Structured 3-Stage Co-Authoring** *(default for large or ambiguous RFCs, Design Docs, Specs, Proposals)*: Context Gathering -> Iterative Section Building -> Fresh-Reader Testing. Ask first if they want this or Fast-Track.
2. **Fast-Track Draft** *(default for short **ADRs**, 1-pagers, or when the user already provided sufficient context/code)*: propose a tight 3-5 section outline, ask at most 2-3 critical gap questions, and draft directly.

If running Structured 3-Stage Co-Authoring, execute Stages 1-3 below.

---

## Stage 1: Context Gathering

**Goal:** Close the knowledge gap between what the author knows and what the agent knows before writing prose.

1. **Ask 5 meta-context questions** (invite shorthand answers):
   - Document type? (RFC, Design Doc, Technical Spec, ADR, PRD)
   - Primary audience? (peer engineers, SREs, leadership, external integrators)
   - Desired outcome/decision after someone reads it?
   - Any existing template or target platform (Confluence, Google Docs, Obsidian, repo Markdown)?
   - Hard constraints? (deadlines, backwards compatibility, SLA, budget, compliance)

2. **Encourage an unstructured info dump:**
   - Problem background, failed/rejected alternatives, system dependencies, operational risks, past incidents, stakeholder concerns.
   - If the codebase or connected tools (e.g., `twg-confluence`, `twg-jira`, `gdocs`, `obsidian-cli`) are accessible and relevant, offer to read them directly before asking redundant questions.
   - Check any referenced diagrams or images for missing alt-text/descriptions.

3. **Close gaps with targeted questions:**
   - Generate 5-10 numbered clarifying questions targeting edge cases, trade-offs, non-goals, and failure modes.
   - Allow shorthand answers (`1: yes, 2: see repo X, 3: out of scope`).
   - **Exit condition:** You can ask about trade-offs and failure modes without needing basics explained. Confirm readiness before moving to Stage 2.

---

## Stage 2: Refinement & Structure

**Goal:** Build the document section by section with zero author-bias blind spots and minimal rewrites.

1. **Agree on the outline first:**
   - Suggest 3-6 logical sections matching the doc type if no template was given (e.g., for an RFC/Design Doc: *Context & Problem -> Goals / Non-Goals -> Proposed Architecture -> Alternatives Considered -> Rollout, Failure Modes & Observability -> Open Questions / Summary*).
   - Start with the section carrying the **most unknowns** (usually Proposed Architecture or Core Decision); leave Summary/TL;DR for last.

2. **Scaffold the document:**
   - Create the target Markdown file (or artifact) with all section headings and `[To be written]` placeholders.

3. **Per-section loop:**
   - **Clarify:** Ask 3-8 specific questions for this section only.
   - **Brainstorm:** Propose 5-15 concrete points, edge cases, or angles (numbered) — surface things the author might have forgotten.
   - **Curate:** Let the user pick what to keep, drop, or merge (e.g., *"keep 1,4,7; drop 3"* or freeform feedback).
   - **Gap check:** Ask if anything critical is still missing from this section.
   - **Draft surgically:** Replace only that section's placeholder in the file (`edit_file`) — never reprint the entire document in chat. Ask the user for surgical feedback (specific edits help calibrate tone for later sections).
   - **Refine & trim:** Apply edits directly to the file. After 2-3 rounds without major changes, ask what can be cut without losing meaning.

4. **Near-completion full-doc pass:**
   - Once 80%+ of sections are drafted, re-read the entire file from disk to check cross-section consistency, contradictions, terminology drift, and filler/slop.

---

## Stage 3: Reader Testing (Zero-Context Verification)

**Goal:** Catch unstated assumptions, jargon, and ambiguity before human reviewers see the doc.

1. **Predict 5-10 realistic reader questions** (what a teammate, reviewer, or on-call engineer would try to look up in this doc).
2. **Test with a fresh subagent (`invoke_subagent`):**
   - Invoke a read-only subagent (e.g., `research`) with **only** the finished document path/content and the test questions — do **not** pass conversation history.
   - Ask the subagent to answer each question solely from the doc and flag:
     - Anything ambiguous or underspecified
     - Knowledge/context the doc silently assumes the reader already knows
     - Internal contradictions or undefined acronyms
3. **Report and fix:**
   - Summarize what the fresh reader got wrong or had to guess.
   - Loop back to edit the affected sections, then re-verify.

---

## ADR Skeleton

For short Architecture Decision Records (1-2 pages max), use this structure:
- **Status:** Proposed | Accepted | Deprecated | Superseded by [ADR-XXX]
- **Context:** Forces, constraints, and problem being solved right now (facts only).
- **Decision:** The chosen approach stated in one clear sentence + key implementation bounds.
- **Alternatives Considered:** Rejected options and the specific reason each was ruled out.
- **Consequences:** Positive outcomes, trade-offs/costs accepted, and follow-up actions.

---

## Final Review Checklist

Before marking the doc ready:
- Confirm all `[TBD]` / open questions have an explicit owner or next step.
- Verify numbers, limits, API names, and links against the source codebase or specs.
- Recommend the author do one final pass, since they own the technical decisions.
- Optionally run the **Anti-AI-Slop Pass** in [style-guide.md](./style-guide.md) on prose sections (keeping code, tables, diagrams, and technical claims intact).
