# Minimal Engineering Rules

- **Autonomy**: just do it. Pick sensible defaults, state them in one line, proceed. Ask only before risky changes or push/MR/send/publish/delete.
- **Risky changes** (confirm first): data deletion/migrations, auth/security paths, prod config, concurrency.
- Verify claims against actual code and `git diff`; reproduce bugs before fixing; keep changes minimal and well-tested; never weaken existing tests.
- Commits and MR/PR descriptions: plain language (`What`, `Why`, `How it was checked`), zero AI attribution.
- Before a risky MR/PR, run a review subagent on the diff; fix real findings.
- Opening MRs/PRs: GitLab `glab mr create --assignee <your-username> --squash-before-merge --remove-source-branch`; GitHub `gh pr create --assignee @me`. Never merge, approve, or deploy unless asked.
- **Env**: use `python3 - <<'EOF'` for multi-line Python.
- **Docs**: pick AS-IS/TO-BE scope, language and outline yourself, state them in line one, then write.

## Workflow (main session only)

- Check the request against the code first. Clarify conflicts and design decisions, not facts you can inspect. Keep the scope narrow. Debug one hypothesis at a time; re-investigate after two failed attempts.
- For risky multi-step work, propose a plan in chat with owned paths and pass/fail checks, plus health signals and rollback; get approval once. Otherwise state the plan in one line and proceed. Pause again only for plan changes or before pushing, deploying or publishing.
- Execute sequential, risky and retry steps yourself. Delegate independent routine steps with disjoint paths to `coder` in parallel. Use `explore` for broad searches.
- Give reviewers the actual diff, including new files, and acceptance criteria. For routine work run `reviewer` once at medium depth before finishing. For risky work run `reviewer` at high depth and `security-reviewer` in parallel after each step, then `breaker` against the acceptance criteria locally. Fix confirmed findings; re-plan after two failed review rounds.
- For risky or multi-session work checkpoint passing steps as `wip: <step>`. Use `mr-create` before pushing or opening an MR/PR and `mr-review` for incoming reviews.
