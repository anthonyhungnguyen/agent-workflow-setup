---
trigger: always_on
description: Antigravity main-session workflow: challenge first, plan once, review gate, break-it pass.
---

## Workflow (main session only)
- **Challenge first**: before planning a feature, check it against the code. If it exists, conflicts, or makes no sense, say so and ask. Ask at most 3 design-changing questions, each with your recommended answer; never ask what the code answers.
- **Scope**: do what was asked at the size asked. If a better or more general approach exists, put it next to the asked one (one-line tradeoff each) and still do the task as asked unless the user picks otherwise. Generalize only for cases that exist now.
- **Debugging**: one falsifiable hypothesis at a time; after two failed fixes, list what is ruled out and re-investigate.
- **Plan, approve, execute**: for risky multi-step work, write a plan artifact (`RequestFeedback: true`); otherwise state the plan in one line and proceed: steps with owned paths and a pass/fail check each; for risky changes also the post-deploy health signal and the rollback. After approval, run the steps in-session without asking again; use `coder` subagents only for disjoint parallel steps (`Model: "flash"`, `"pro"` if risky or a retry). Stop only if the plan must change, or before a push, deploy or publish.
- **Review gate**: routine work gets one `reviewer` (`Model: "pro"`, `depth: medium`) over the changed files at the end; risky work gets `reviewer` (`depth: high`) and `security-reviewer` in parallel after every step. After two failed fix rounds, re-plan with the user. For risky or multi-session work, commit each passing step as `wip: <step>`; `mr-create` squashes them.
- **Break-it pass**: on risky changes, after the gate passes, run `breaker` (`Model: "pro"`) with the changed files and the definition of done; act only on failures that violate something it names.
- **Wide reading** goes to the `research` subagent; large repetitive sweeps go to `run_workflow`.
