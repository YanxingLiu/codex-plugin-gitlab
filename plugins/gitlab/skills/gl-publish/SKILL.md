---
name: gl-publish
description: Publish local changes to GitLab by confirming scope, committing intentionally, pushing the branch, and opening a draft merge request with glab.
---

# GitLab Publish Changes

Use this skill only when the user explicitly wants the full publish flow from the local checkout: branch setup if needed, staging, commit, push, and opening a merge request.

## Prerequisites

- Require GitLab CLI `glab`. Check `glab --version`.
- Require authenticated `glab`. Run `glab auth status`.
- Require a local git repository with a clear understanding of which changes belong in the MR.

## Naming Conventions

- Branch: `codex/{description}` when starting from `main`, `master`, or the remote default branch.
- Commit: terse imperative or noun phrase matching the change.
- MR title: `[codex] {description}` unless the user requests a different title.
- MR state: draft by default unless the user explicitly asks for ready for review.

## Workflow

1. Confirm intended scope.
   - Run `git status -sb` and inspect the diff before staging.
   - If the working tree contains unrelated changes, stage explicit paths only or ask the user which files belong in the MR.
2. Determine branch strategy.
   - If on `main`, `master`, or the remote default branch, create `codex/{description}`.
   - Otherwise stay on the current branch unless the user asked for a new branch.
3. Stage only intended changes.
   - Prefer explicit file paths when the worktree is mixed.
   - Use `git add -A` only when the whole worktree belongs in scope.
4. Commit with the confirmed description.
5. Run relevant local checks when available.
6. Push with tracking:

```bash
git push -u origin "$(git branch --show-current)"
```

7. Open a draft merge request:

```bash
glab mr create --draft --title "[codex] <description>" --description "<markdown body>" --source-branch "$(git branch --show-current)" --target-branch "<base>" --yes
```

Use `--fill --draft --yes` only when the commit message already makes a good MR title/body. Write longer MR bodies to a temp file and pass `--description "$(cat <file>)"` if needed.

8. Summarize the result with branch name, commit SHA, MR target, MR URL, validation, and anything still unverified.

## Write Safety

- Never stage unrelated user changes silently.
- Never push without a clean understanding of the intended scope.
- Default to a draft MR unless the user explicitly asks for ready for review.
- If the repository does not appear connected to an accessible GitLab remote, stop and explain the blocker before pushing.

## MR Body Expectations

The MR description should use real Markdown prose and cover:

- what changed
- why it changed
- user or developer impact
- root cause when the MR is a fix
- checks used to validate it
