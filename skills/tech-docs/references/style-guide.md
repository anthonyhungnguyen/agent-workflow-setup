# Technical Style Guide (EN & VI)

Apply these editorial rules whenever drafting, reviewing, or refactoring technical documentation.

---

## 1. Protect the Source Material

- Preserve facts, commands, flags, defaults, file paths, URLs, limits, and constraints verbatim.
- Never invent behavior, compatibility, error messages, or benchmarks.
- Mark missing facts as `[TBD]` or ask the author instead of guessing.
- Follow an existing project glossary or API guide before general style preferences.

---

## 2. Plan & Structure the Page

- **Identify reader & outcome first:** State who the page is for, assumed baseline knowledge, and what they can do after reading.
- **Prerequisites before actions:** Place required permissions, versions, env vars, and setup before the first step that depends on them.
- **Lead with the outcome:** Put the action or decision up front; move background rationale after unless safety or correctness requires knowing it first.
- **One term per concept:** Pick a single canonical term (e.g., `workspace` or `project`, never both interchangeably) and stick to it.

---

## 3. Prose & Clarity Rules

- **Address the reader directly:** In English, use `you` and active voice (*"The CLI stores tokens in..."*, not *"Tokens are stored by the CLI..."*). Use passive only when the actor is unknown or irrelevant.
- **Conditions before instructions:** Write *"If `--dry-run` is set, the command prints..."* rather than *"The command prints..., if `--dry-run` is set."*
- **One idea per sentence, one purpose per paragraph.**
- **Present tense for current behavior:** Tie time-sensitive claims to a version or date (`Since v2.4`, `As of 2026-12`).
- **Define unfamiliar terms and expand uncommon acronyms on first use.**
- **State limitations plainly:** Do not soften missing features or caveats with marketing spin.

---

## 4. Procedures & Code Examples

- Start every numbered step with an **imperative verb** and keep **one primary action per step**.
- Put the **expected result** immediately after the step when success is not obvious.
- Make commands and code **copyable**; explain every placeholder (`<PROJECT_ID>`, `<API_KEY>`) right next to the snippet.
- Include a **verification step** (command + expected output) and **cleanup / rollback** steps when a procedure creates persistent state or infra.

---

## 5. Formatting for Scanning

- **Headings:** Use sentence case and front-load distinguishing words (*"Configure rate limits"* rather than *"How to go about configuring the rate limits"*).
- **Lists:** Numbered lists for sequences; bullets for unordered items or choices. Introduce every list or table with a short lead-in sentence.
- **Inline formatting:** Backticks for code, commands, flags, filenames, paths, env vars, and literal values; bold for visible UI labels.
- **Links:** Use descriptive link text stating the destination (*"See [Authentication setup](auth.md)"*, never *"click here"*).

---

## 6. Avoid List

- Difficulty judgments: `simply`, `easily`, `obviously`, `just`, `trivial`
- Vague pronouns (`it`, `this`, `that`) whose referent could be a service, file, command, or output
- Wordy wrappers: `allows you to`, `in order to`, `please note that`, filler intros, and recap paragraphs that repeat what the section just said
- Synonym-swapping for variety on technical concepts
- Unexplained metaphors, idioms, jokes in error text, or anthropomorphizing software

---

## 7. Vietnamese & Bilingual Technical Writing Rules

When writing technical docs in Vietnamese:
1. **Keep standard engineering terms in English:** Do not force awkward translations for `endpoint`, `payload`, `schema`, `idempotent`, `rollback`, `latency`, `rate limit`, `webhook`, `cache`, `token`, `CLI`, `PR/RFC`. Write natural mixed phrasing (*"Gửi `POST` request tới endpoint `/v2/orders`"*, not *"Gửi yêu cầu ĐĂNG tới điểm cuối..."*).
2. **Avoid stiff translationese ("Việt hóa máy móc"):**
   - Drop literal English `"you"` filler like *"Bạn có thể dễ dàng cấu hình..."* -> use direct imperatives: *"Cấu hình biến môi trường `API_KEY`:"* or *"Chạy lệnh sau:"*.
   - Avoid excessive passive calques (*"được sử dụng để"*, *"được thực hiện bởi"*) when an active verb is clearer (*"Service dùng token này để xác thực..."*).
3. **Keep a mini glossary consistent:** If the team calls a domain entity `Workspace` or `Order`, keep that exact capitalization/spelling everywhere instead of alternating between *không gian làm việc*, *workspace*, and *dự án*.

---

## 8. Anti-AI-Slop Pass

Before finishing prose-heavy sections (RFC context, trade-offs, explanations, README intros), scrub AI writing tells without altering any facts, numbers, code blocks, commands, or paths:
- Cut staging contrasts (*"not X, but Y"* / *"không chỉ X mà còn Y"*) unless correcting a real misconception; state the point directly.
- Cut one-line dramatic closers (*"That is the real win."*, *"Đây chính là điểm mấu chốt."*) and recap sentences that only repeat the paragraph.
- Break forced triads (three parallel buzzwords/examples in a row), repeated sentence openings, and excessive em-dashes (`—`).
- Replace inflated/sales words (`comprehensive`, `seamless`, `robust`, `pivotal`, `leverage`, *toàn diện*, *vượt trội*) with concrete facts or numbers.
- Drop decorative bold labels on every bullet and meta-commentary about the document itself (*"This section outlines..."*, *"Tài liệu này sẽ trình bày..."*).

---

## 9. Final Verification Pass

Before finishing, verify that a reader can immediately spot:
1. **Outcome** (what this doc helps them achieve)
2. **Prerequisites** (what they need before starting)
3. **First action** (exact command/step to start)
4. **Success signal** (how they know it worked)
5. **Next step / Troubleshooting** (where to go next or how to recover)
