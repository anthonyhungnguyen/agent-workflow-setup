# Minimal Engineering Rules

- **Autonomy**: just do it. Pick sensible defaults, state them in one line, proceed. Ask only before risky changes or push/MR/send/publish/delete.
- **Risky changes** (confirm first): data deletion/migrations, auth/security paths, prod config, concurrency.
- Verify claims against actual code and `git diff`; reproduce bugs before fixing; keep changes minimal and well-tested; never weaken existing tests.
- Commits and MR/PR descriptions: plain language (`What`, `Why`, `How it was checked`), zero AI attribution.
- Before a risky MR/PR, run a review subagent on the diff; fix real findings.
- Opening MRs/PRs: GitLab `glab mr create --assignee <your-username> --squash-before-merge --remove-source-branch`; GitHub `gh pr create --assignee @me`. Never merge, approve, or deploy unless asked.
- **Env**: use `python3 - <<'EOF'` for multi-line Python.
- **Docs**: pick AS-IS/TO-BE scope, language and outline yourself, state them in line one, then write.
