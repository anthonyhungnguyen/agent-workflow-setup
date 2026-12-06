---
name: verify-project
description: Verify changes in this repository against live runtime behavior using scoped feature workflows, health checks, and concrete pass/fail evidence.
---

# Project Verification Skill

## 1. Environment Check (`doctor`)
Verify dependencies and local state are clean before running checks:
```bash
# Replace with this repo's fast doctor/health command
<repo health / build / status check>
```

## 2. Scoped Feature Map
Only inspect and drive the rows affected by the current diff:

| Feature | Entry Point | How to Drive | What Usually Lies |
|---|---|---|---|
| `<feature-a>` | `<route / CLI / handler>` | `<command or browser flow>` | `<cached state / silent fallback / mock vs real>` |
| `<feature-b>` | `<route / CLI / handler>` | `<command or browser flow>` | `<async race / stale config / permission check>` |

## 3. Verification Steps
1. Run the targeted checks for every impacted feature row.
2. Exercise **success**, **cancel/empty**, **error**, and **persistence/reload** paths touched by the diff.
3. Capture concrete evidence (exit code, CLI output, API status, or screenshot/DOM state).

## 4. Cleanup
- Stop any temporary dev server, close temporary browser sessions (`playwright-cli close-all`), and remove scratch artifacts before finishing.
