---
name: gl-address-comments
description: Address actionable GitLab merge request discussion feedback. Use when the user wants to inspect unresolved MR discussions, requested changes, or inline comments on a GitLab merge request, then implement selected fixes.
---

# GitLab MR Discussion Handler

Use this skill when the user wants to work through requested changes on a GitLab merge request. GitLab stores MR feedback as discussions and notes, so use structured `glab api` reads instead of relying only on flat terminal output.

## Prerequisites

- `glab --version`
- `glab auth status`
- A local GitLab checkout or an explicit project and MR URL/IID

## Quick Start

From a local checkout:

```bash
python "<path-to-skill>/scripts/fetch_mr_discussions.py" --repo "." --json
```

With an explicit MR:

```bash
python "<path-to-skill>/scripts/fetch_mr_discussions.py" --repo "." --mr "123" --json
```

The script returns project metadata, MR metadata, and all discussions, including note authors, bodies, resolvable state, resolved state, and position anchors when GitLab provides them.

## Workflow

1. Resolve the MR.
   - If the user provides a GitLab MR URL or IID, use that.
   - Otherwise resolve the current branch MR with `glab mr list --source-branch "$(git branch --show-current)" --output json`.
2. Fetch thread-aware discussion context.
   - Prefer the bundled `scripts/fetch_mr_discussions.py` helper.
   - Use `glab api projects/:fullpath/merge_requests/<iid>/discussions --paginate` as the manual fallback.
3. Cluster actionable discussions.
   - Group notes by file, behavior area, or reviewer concern.
   - Separate unresolved actionable requests from resolved discussions, system notes, approvals, duplicate notes, and informational comments.
4. Confirm or infer scope.
   - If the user asks to fix everything, treat that as all unresolved actionable discussions and call out ambiguous items.
   - If the user only asks for a summary, do not edit files.
5. Implement selected fixes locally.
   - Keep each code change traceable to a discussion or feedback cluster.
   - If feedback asks for explanation rather than code, draft the response instead of forcing a code change.
6. Verify and summarize.
   - Run the relevant local checks.
   - Report which discussions were addressed, which remain open, and what verification supports the change.

## Write Safety

- Do not reply on GitLab, resolve discussions, approve, merge, or change labels unless the user explicitly asks for that write action.
- If discussion comments conflict with each other or would cause a behavioral regression, surface the tradeoff before making changes.
- If a discussion is ambiguous, ask for clarification or draft a proposed response.
- Do not treat `glab mr view --comments` as complete thread state; use the API helper when resolution state matters.

## Fallback

If `glab` cannot resolve the MR, say whether the blocker is missing project scope, missing MR context, or CLI authentication. Ask for the missing project/MR identifier or a refreshed `glab auth login`.
