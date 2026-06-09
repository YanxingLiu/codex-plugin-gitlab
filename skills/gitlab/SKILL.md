---
name: gitlab
description: Triage and orient GitLab repository, merge request, issue, and pipeline work through local git plus an authenticated glab CLI. Use when the user asks for general GitLab help, wants MR or issue summaries, or needs repository context before choosing a more specific GitLab workflow.
---

# GitLab

## Overview

Use this skill as the umbrella entrypoint for GitLab work. It should resolve the repository, merge request, issue, or local branch context, then route to a narrower workflow when the request becomes comment handling, CI debugging, or publishing local changes.

This plugin is intentionally CLI-first:

- Use local `git` for checkout, branch, diff, staging, commit, and push state.
- Use authenticated `glab` for GitLab repository, issue, merge request, discussion, and pipeline API access.
- Use `glab api` for structured REST reads when `glab mr` or `glab ci` commands do not expose enough detail.
- Do not assume a Codex GitLab connector is available in the session.

## Prerequisites

- Require GitLab CLI `glab`. Check with `glab --version`.
- Require an authenticated session. Check with `glab auth status`.
- For self-hosted GitLab, prefer the host inferred from the local git remote. `glab api` does this automatically inside a GitLab checkout.

If `glab` is missing or unauthenticated, stop and tell the user the exact missing prerequisite. Do not fall back to unauthenticated scraping.

## Responsibilities

Handle these directly when the task does not need a specialist workflow:

- repository orientation from the current checkout or a GitLab URL
- recent issue or merge request triage
- merge request metadata summaries
- changed file and patch inspection
- issue lookup and summarization
- lightweight pipeline status summaries

## Routing Rules

1. Resolve operating context first:
   - If the user provides a GitLab URL, project path, MR IID, issue IID, or pipeline ID, use it.
   - If the request is about this branch or the current MR, resolve the local git root, branch, and remote before acting.
   - If the project remains ambiguous after local inspection, ask for the project path or URL.
2. Classify the request before taking action:
   - `repo or MR triage`: summarize repositories, MRs, issues, diffs, labels, reviewers, or pipeline status
   - `review follow-up`: unresolved MR discussions, requested changes, inline comments, or reviewer feedback
   - `CI debugging`: failed GitLab pipelines, failed jobs, job traces, or pipeline root-cause analysis
   - `publish changes`: create or switch branches, stage changes, commit, push, and open a draft merge request
3. Route to the specialist skill as soon as the category is clear:
   - MR discussions and requested changes: `../gl-address-comments/SKILL.md`
   - Failing GitLab CI pipelines: `../gl-fix-ci/SKILL.md`
   - Commit, push, and open MR: `../gl-publish/SKILL.md`

## Useful Commands

- Current project: `glab api projects/:fullpath`
- Current branch MR: `glab mr list --source-branch "$(git branch --show-current)" --output json`
- MR details: `glab mr view <iid> --output json`
- Issues: `glab issue list --output json`
- Pipeline data: `glab api projects/:fullpath/pipelines --paginate`

## Output Expectations

- For triage requests, return a concise summary of the project, MR, issue, or pipeline state and the next likely action.
- For mixed requests, say which specialist path you are taking and why.
- For write actions, restate the exact project, MR, issue, branch, or pipeline target before applying the change.
- Never imply that CI traces or MR discussions were inspected unless `glab` or `glab api` returned that data.

## Safety

- Do not push, create merge requests, comment, resolve discussions, approve, merge, retry jobs, cancel jobs, or alter labels unless the user explicitly asked for that write action.
- If the local worktree contains unrelated changes, preserve them and stage only the intended paths.
- If `glab` reports multiple config files, mention it only when it affects authentication or host selection.
