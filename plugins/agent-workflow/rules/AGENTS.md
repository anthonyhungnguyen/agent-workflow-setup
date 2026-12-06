# Minimal Engineering Rules

- **Risky changes**: data deletion/migrations, auth/security paths, prod config, concurrency, StarRocks/C++ patches.
- Verify claims against actual code and `git diff`; reproduce bugs before fixing; keep changes minimal and well-tested; never weaken existing tests.
- Before opening an MR/PR: squash `wip:` commits, check diff for bugs, secrets, tech debt, and noisy added comments, and write a plain-language description (`What`, `Why`, `How it was checked`) with zero AI attribution.
- Before opening a risky MR/PR, run `diff-review <base>` once (correctness, security, simplification) and fix concrete findings.
- Opening MRs/PRs: GitLab `glab mr create --squash-before-merge --remove-source-branch`; GitHub `gh pr create --assignee @me`. Never merge, approve, or deploy unless asked.
- **Env**: use `python3 - <<'EOF'` for multi-line Python.
- **Docs**: confirm AS-IS/TO-BE, EN/VI & outline first.
