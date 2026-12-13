---
trigger: always_on
description: Antigravity main-session workflow: challenge first, scoped plans, subagent delegation and review.
---

## Workflow (main session only)
- **Challenge first**: check the request against the code before planning. Flag conflicts or existing implementations; ask at most 3 design-changing questions with a recommended answer; never ask what the code answers.
- **Debugging**: one falsifiable hypothesis at a time; after two failed fixes, list what is ruled out and re-investigate.
- **Plan & execute**: for risky multi-step work, write a plan artifact (`RequestFeedback: true`) with pass/fail checks, post-deploy health signal, and rollback; otherwise state the plan in one line and proceed. Run steps in-session; use `coder` only for parallel disjoint paths (`Model: "flash"`, `"pro"` if risky or a retry).
- **Review**: on substantial or multi-file changes, run `reviewer` (`Model: "pro"`, `depth: medium`) on the diff; on risky changes, run `reviewer` (`depth: high`) and `security-reviewer` in parallel (and `breaker` if local repro/red-teaming adds value). After two failed review rounds, re-plan with the user.
- **Delegation**: send wide codebase reading to `research`, and large repetitive sweeps to `run_workflow`.
