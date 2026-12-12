---
name: mr-create
description: >-
  Prepare, open or update a GitLab MR or GitHub PR, including pre-push review and CI.
---

# Creating an MR

The safety-gate hook already refuses: pushing `wip:` commits or AI attribution, committing or pushing
high-confidence secrets, committing removed test assertions or new skip markers without confirmation,
and `glab mr create` / `gh pr create` without the assignee and squash/delete-branch flags. This skill
covers what it can't check.

## 1. Agree on what goes in

If the user has not listed the changes, show a short numbered list of what the MR will contain and aim
for the fewest MRs that make sense.

## 2. Review every commit before it is pushed

Steps that passed the per-step gate and got a `wip:` commit are reviewed; review only what changed
since (routine tasks, inline edits, non-trivial fixes, CI fixes):

- Routine: `reviewer` (`depth: medium`) on the changed files.
- Risky: `reviewer` (`depth: high`) and `security-reviewer` in parallel.

If there were `wip:` checkpoints, also review `$BASE..HEAD` once as a whole. Fix real findings; give
false positives one line in "How it was checked". Then run the repo's own CI checks (test, lint,
build). Don't open the MR on a red build without saying so.

Supply the actual diff to each read-only reviewer; they cannot run shell commands.

## 3. Clean the branch

```bash
BASE=$(git merge-base HEAD origin/<target-branch>)
git diff --stat $BASE..HEAD
git diff $BASE..HEAD -U0 | grep '^+' | grep -nE 'TODO|FIXME|HACK|XXX|noqa|eslint-disable|@ts-ignore|nolint|:latest' || echo clean
```

- Squash `wip:` checkpoints into clean logical commits; ask before force-pushing a branch others use.
- Drop what does not belong: scratch scripts, debug output, unrelated lockfile churn, local config.
- Cut added comments to the ones a reader would otherwise get wrong (a workaround, a non-obvious invariant).
- Fix each debt hit in this MR (also commented-out code, copy-pasted logic, hardcoded hosts/IDs, manual
  steps outside git the change depends on). What truly can't be fixed now goes under `Known gaps`.
- A real secret anywhere in branch history: remove it from history and tell the user to rotate it if it
  was ever pushed.

## 4. Open it

Write the description (`What`, `Why`, `How it was checked`, plus root-rule sections that apply). Check
for an existing MR first (`glab mr list --source-branch <b>` / `gh pr list --head <b>`) and update it
instead of opening a second. Then:

- GitLab: `glab mr create --source-branch <b> --target-branch <t> --title "…" --description "$(cat desc.md)" --assignee <your-username> --squash-before-merge --remove-source-branch --yes` (`--draft` if it must not merge yet).
- GitHub: `gh pr create --base <t> --head <b> --title "…" --body-file desc.md --assignee @me`.

Reply with the link and one line on anything to know (draft, failing check, something left out).

## 5. After it's open

- Every new commit goes through step 2 and step 3 before it is pushed.
- **CI:** use the shell tool with `background: true` to watch CI and report failures.
