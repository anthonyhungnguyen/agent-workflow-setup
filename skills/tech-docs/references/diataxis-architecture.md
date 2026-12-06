# Diátaxis Information Architecture & Doc Restructuring

Use this guide when auditing messy documentation, splitting monolithic READMEs/wikis, or planning a multi-page documentation site using the **Diátaxis framework** (`https://diataxis.fr/`).

---

## 1. The Four Diátaxis Quadrants

Every documentation page must belong to **one** primary quadrant based on what the reader needs right now:

| Quadrant | Orientation | Reader's Need | Belongs Here | Does NOT Belong Here | Evidence the Page Works |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tutorial** | Learning-oriented *(a lesson)* | Build confidence by doing a safe, guided end-to-end exercise | Curated sample project, step-by-step path, visible checkpoints at each stage | Architecture deep dives, alternative edge-case branches, full flag tables | A newcomer finishes the worked path and recognizes each expected result |
| **How-to Guide** | Task-oriented *(a recipe)* | Solve a specific real-world problem they already understand | Prerequisites, decision branches, exact steps, verification, common failure recovery | Teaching foundational concepts from scratch or exhaustive parameter specs | A reader with prerequisites reaches the outcome and handles common failures |
| **Reference** | Information-oriented *(a dictionary)* | Look up exact technical contracts accurately | Names, types, defaults, limits, endpoints, flags, exit codes, error schemas | Step-by-step walkthroughs, opinions, lengthy rationale | Every name, default, input, output, and error matches authoritative code/tests |
| **Explanation** | Understanding-oriented *(a discussion)* | Understand *why* the system works this way, design trade-offs, and mental models | Architecture context, alternatives considered, constraints, trade-offs, links to ADRs | Step-by-step install commands or copy-paste API field tables | Reader can explain the mechanism and trade-offs; recorded rationale is separated from inference |

---

## 2. Example: Splitting One Feature Across All 4 Quadrants

Consider a **Scheduled Export** feature:
- **Tutorial:** Create one sample export in a sandbox and open the generated CSV to verify the format.
- **How-to Guide:** Resume a failed nightly export without creating duplicate rows (includes required permissions, pre-checks, and distinguishing resume vs. rerun).
- **Reference:** Exact spec of `export.retry` config keys, defaults, max limits, and error codes.
- **Explanation:** Why export execution and publishing run as two separate steps, and the consistency vs. latency trade-offs (citing the ADR).

---

## 3. Audit & Restructuring Workflow

Follow these steps when cleaning up existing documentation:

1. **Inventory & Classify:**
   - Read existing docs and inspect the codebase to verify what is still true vs. stale.
   - Tag each existing page or section with its actual Diátaxis quadrant(s). Flag **"mixed-intent"** pages (e.g., a README mixing architecture rationale, full API tables, and troubleshooting).

2. **Clarify Scope & Audience:**
   - Confirm with the user: primary audience, which pages are canonical, and what can be archived or deleted (*every doc is a maintenance liability*).

3. **Propose Target Structure Before Editing:**
   - Present a concise tree / outline showing:
     - New/kept files and their single Diátaxis quadrant
     - Content to extract, merge, link, or delete
   - Wait for user approval before moving or rewriting large doc sets.

4. **Split Without Duplicating:**
   - Only split a section when mixing intents interrupts the reader's current task or creates two places to maintain the same contract.
   - Use landing pages (`README.md`, `docs/index.md`) to orient and **route** readers via links—never copy reference tables across pages.
   - Link from How-to guides to the authoritative Reference page when a flag or schema first matters.

5. **Preserve Links & Ownership:**
   - Before renaming, moving, or retiring pages, check inbound references across the repo/wiki and update links or add redirects.
   - Tie each Reference/Guide to an authoritative source in the repo (schema, CLI help, tests) so future changes stay verifiable.
