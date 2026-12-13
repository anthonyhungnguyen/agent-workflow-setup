---
name: mr-create
description: >-
  Create a GitLab merge request (or GitHub pull request) the way this user wants
  it: run the reviewer gate (simplify, correctness, security) on every commit before push
  (including follow-up commits to an open MR), skipping changes already reviewed at a
  plan-step checkpoint, cut code comments down to the few truly needed, strip every AI
  attribution from commits and the description, check for secrets and tech debt, and write
  a short plain-language description. Use whenever the user asks to open, create, raise,
  prep, or push an MR or PR, "make an MR for this", "ship this as an MR", or after
  finishing a change that is going to be reviewed — even if they do not say "MR".
---

# Creating an MR

## 1. Agree on what goes in

If the user has not listed the changes, show a short numbered list of what the MR will contain and aim
for the fewest MRs that make sense.

## 2. Review every commit before it is pushed

Steps that passed the per-step gate and got a `wip:` commit are reviewed; review only what changed
since (routine tasks, inline edits, non-trivial fixes, CI fixes):

- Routine: `reviewer` (`Model: "pro"`, `depth: medium`) on the changed files.
- Risky: `reviewer` (`depth: high`) and `security-reviewer` in parallel.

If there were `wip:` checkpoints, also review `$BASE..HEAD` once as a whole. Fix real findings; give
false positives one line in "How it was checked". Then run the repo's own CI checks (test, lint,
build). Don't open the MR on a red build without saying so.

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
- No AI attribution (`Co-Authored-By`, "Generated with") in commits, the title or the description.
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
- **CI:** watch the pipeline in the background using `run_command` with `WaitMsBeforeAsync: 500`
  (e.g. `glab ci status --live --branch <b>`), never a foreground `sleep` loop. Report pass/fail with
  the failing job when it finishes.
