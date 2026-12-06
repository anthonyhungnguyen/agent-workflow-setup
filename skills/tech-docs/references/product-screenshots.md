# Product Screenshots & UI Walkthrough Guide

Capture live Web app screenshots, mask PII/secrets, draw highlight boxes with numbered step badges, and embed verified images into technical docs.

---

## 1. When to Capture (and When Not To)

Every screenshot is a maintenance liability (Core Principle #3). Capture UI screenshots only when layout or spatial orientation cannot be conveyed cleanly in text:
- **Capture:** Multi-step onboarding/setup flows, permission matrices, non-obvious form layouts, dashboard panels, or visual release notes.
- **Skip:** CLI commands/output (use copyable code blocks), API payloads, or simple single-button confirmations where bold UI labels (`**Save**`) suffice.

---

## 2. Capture Engines (Web App)

| Engine | Best For | Key Notes |
| :--- | :--- | :--- |
| **Antigravity `browser` subagent** | Default for live staging, prod, or `localhost` web apps | Navigates flows and pauses cleanly if manual SSO/2FA login is required. Copy captured PNGs from the sandbox to your doc assets folder before linking. |
| **Chrome DevTools MCP** (`chrome-devtools-mcp`) | Precision DOM masking, element-level framing, exact viewports | Use `evaluate_script` to inject `scripts/dom_annotate.js`, then call `take_screenshot(filePath=...)` directly to your doc assets path. |
| **Playwright script** | Docs requiring batch re-capture on UI changes | Store a repeatable capture script (e.g., `docs/scripts/capture.mjs`) in the repo using the same `scripts/dom_annotate.js` helper. |

---

## 3. End-to-End Capture & Annotation Workflow

### Step 1: Plan the Shot List
Keep guides focused (**<= 5–6 screenshots per page**). Before opening the browser, write down each shot's target filename, route/URL, highlight selectors (`1`, `2`, `3`), and sensitive fields to mask.

### Step 2: Normalize the Viewport & UI State
- Set a consistent viewport: **`1440x900`** (desktop layouts) or **`1280x800`** (compact docs), at `100%` zoom.
- Dismiss cookie banners, announcement bars, and transient toasts; wait for skeletons/spinners to finish.
- Prefer component-focused crops over giant full-screen captures with empty whitespace.

### Step 3: Auto-Blur PII & Annotate in DOM (`scripts/dom_annotate.js`)
Inject [scripts/dom_annotate.js](../scripts/dom_annotate.js) via `evaluate_script` (or Playwright `page.addScriptTag`) to attach `window.__techDocs`:

```js
// 1. Auto-blur emails, phones, cards, JWTs, API keys (sk-/ghp-/AIza/Bearer),
//    plus password/email/tel inputs and any custom CSS selectors:
window.__techDocs.maskPII({
  selectors: ['[data-testid="billing-address"]', '.org-secret-value'],
  autoDetect: true,
  blurPx: 6,
});

// 2. Draw rounded highlight boxes + numbered step badges (default #E11D48):
window.__techDocs.annotate([
  { selector: '[data-testid="new-token-btn"]', step: 1 },
  { selector: 'select[name="expiry"]', step: 2 },
  // Explicit viewport rect also supported: { rect: { x: 40, y: 120, w: 200, h: 40 }, step: 3 }
]);
```

Take the screenshot, then restore the live DOM cleanly if continuing the session:

```js
window.__techDocs.clear();
```

### Step 4: Post-Capture Fallback & Framing (`scripts/annotate_screenshot.py`)
Use [scripts/annotate_screenshot.py](../scripts/annotate_screenshot.py) (ImageMagick 7) when elements live inside `<canvas>`/`<iframe>`, when `browser` subagent captured a raw PNG without DOM injection, or when adding a border/crop.

Pipeline order (all coordinates refer to `--in`): `--blur` / `--redact` → `--box` → `--crop` → `--frame`.

```bash
python3 ~/.agents/skills/tech-docs/scripts/annotate_screenshot.py \
  --in raw/01-api-keys.png \
  --out docs/assets/api-keys/01-create-token.png \
  --blur 110,210,240,28 \
  --redact 110,255,320,28 \
  --box 820,140,150,40:1 \
  --box 540,380,260,42:2 \
  --frame
```

- `--blur X,Y,W,H`: Gaussian blur (`0x10`) for PII (emails, names, IDs).
- `--redact X,Y,W,H`: Solid `#1F2937` block for non-recoverable secrets (API keys, passwords, tokens).
- `--box X,Y,W,H[:LABEL]`: Rounded highlight box with optional numbered circle badge (`:1`, `:2`).
- `--crop X,Y,W,H`: Crop to the relevant region after annotating.
- `--frame`: Add a `1px` `#D1D5DB` border and `12px` `#F9FAFB` padding so white UIs separate cleanly from white doc backgrounds.

### Step 5: Mandatory Visual QA
Inspect **every** final PNG with `read_file` before referencing it in a doc:
1. Confirm **zero unmasked PII** (emails, tokens, customer names, internal URLs/IDs).
2. Confirm highlight boxes align accurately with UI controls and numbered badges are unclipped and legible.
3. Confirm UI text inside the screenshot remains crisp enough to read without zooming.

---

## 4. Naming, Storage & Platform Embedding

- **File naming:** `<nn>-<action-slug>.png` (e.g., `01-open-settings.png`, `02-generate-token.png`). Never leave random timestamp/UUID names.
- **Default location:** `docs/assets/<doc-slug>/` (relative to the doc's repo).

| Target Platform | How to Embed & Alt Text Rule |
| :--- | :--- |
| **Markdown** (GitHub/GitLab, Docusaurus, VitePress) | Relative path: `![API Keys page showing step 1 New Token button and step 2 Expiry dropdown](./assets/api-keys/01-create-token.png)` |
| **Obsidian** | Standard Markdown relative link or `![[01-create-token.png]]` matching vault attachment config |
| **Confluence** (`twg-confluence`) | Upload PNG as page attachment first, then reference attachment macro / image in page body |
| **Google Docs** (`gdocs`) | Insert uploaded/hosted image via `gdocs` skill after local Visual QA passes |
| **Antigravity Artifacts** | Copy final PNGs into `<Artifact Directory Path>/` before embedding with `![caption](/abs/path/to/artifact.png)` |

---

## 5. Pre-Output Check

Before finalizing any doc with screenshots, verify:
- Every screenshot has descriptive `alt` text explaining the shown UI state and numbered callouts.
- Numbered step badges (`1`, `2`, `3`) match the exact numbered steps in the surrounding prose.
- All PII, real user emails, tokens, and customer data are blurred or solidly redacted (verified via `read_file`).
- All image links resolve to clean `<nn>-<action-slug>.png` files with no temporary/raw files left behind.
- No redundant screenshots were added for steps already obvious from text or code blocks.
