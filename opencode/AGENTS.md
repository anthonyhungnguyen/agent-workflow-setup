# Minimal Engineering Rules

- **Risky changes**: data deletion/migrations, auth/security paths, prod config, concurrency, StarRocks/C++ patches.
- Verify claims against actual code and `git diff`; reproduce bugs before fixing; keep changes minimal and well-tested; never weaken existing tests.
- Before opening an MR/PR: squash `wip:` commits, check diff for bugs, secrets, tech debt, and noisy added comments, and write a plain-language description (`What`, `Why`, `How it was checked`) with zero AI attribution.
- Before opening a risky MR/PR, review the whole branch against its base and fix concrete findings.
- Opening MRs/PRs: GitLab `glab mr create --assignee <your-username> --squash-before-merge --remove-source-branch`; GitHub `gh pr create --assignee @me`. Never merge, approve, or deploy unless asked.
- **Docs**: confirm AS-IS/TO-BE, EN/VI & outline first.

## Workflow (main session only)

- Check the request against the code first. Clarify conflicts and design decisions, not facts you can inspect. Keep the scope narrow. Debug one hypothesis at a time; re-investigate after two failed attempts.
- For multi-step implementation, propose a plan in chat with owned paths and pass/fail checks. Include health signals and rollback for risky changes. Get approval once; pause again for plan changes or before pushing, deploying or publishing.
- Execute sequential, risky and retry steps yourself. Delegate independent routine steps with disjoint paths to `coder` in parallel. Use `explore` for broad searches.
- Give reviewers the actual diff, including new files, and acceptance criteria. For routine work run `reviewer` once at medium depth before finishing. For risky work run `reviewer` at high depth and `security-reviewer` in parallel after each step, then `breaker` against the acceptance criteria locally. Fix confirmed findings; re-plan after two failed review rounds.
- For risky or multi-session work checkpoint passing steps as `wip: <step>`. Use `mr-create` before pushing or opening an MR/PR and `mr-review` for incoming reviews.
