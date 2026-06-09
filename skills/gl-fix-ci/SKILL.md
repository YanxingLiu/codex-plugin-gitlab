---
name: gl-fix-ci
description: Debug and fix failing GitLab CI pipelines for a merge request or branch. Use glab for pipeline metadata and job traces before changing code.
---

# GitLab CI Fix

Use this skill when the task is specifically about failing GitLab CI pipelines or jobs.

## Prerequisites

- `glab --version`
- `glab auth status`
- A local GitLab checkout or an explicit project plus MR IID, branch, or pipeline ID

## Quick Start

Inspect the current branch MR pipeline:

```bash
python "<path-to-skill>/scripts/inspect_mr_pipelines.py" --repo "."
```

Inspect a specific MR or pipeline:

```bash
python "<path-to-skill>/scripts/inspect_mr_pipelines.py" --repo "." --mr "123"
python "<path-to-skill>/scripts/inspect_mr_pipelines.py" --repo "." --pipeline-id "456"
```

Add `--json` for machine-friendly output.

## Workflow

1. Verify GitLab CLI access.
   - Run `glab auth status`.
   - If unauthenticated, ask the user to authenticate with `glab auth login` for the correct host.
2. Resolve the pipeline.
   - Prefer an explicit pipeline ID when supplied.
   - Otherwise use the MR pipeline for the explicit MR or current branch MR.
   - If there is no MR, inspect the latest pipeline for the current branch.
3. Inspect failed jobs.
   - Preferred: run the bundled `scripts/inspect_mr_pipelines.py` helper.
   - Manual fallback:
     - `glab api projects/:fullpath/merge_requests/<iid>/pipelines --paginate`
     - `glab api projects/:fullpath/pipelines/<pipeline_id>/jobs --paginate`
     - `glab api projects/:fullpath/jobs/<job_id>/trace`
4. Summarize root cause.
   - Provide the failed job name, stage, job URL, and concise trace snippet.
   - Distinguish infrastructure, dependency, test, lint, and build failures.
   - Call out missing traces explicitly.
5. Fix the issue.
   - If the user asked to fix the failure, implement after identifying a plausible root cause.
   - Keep the code change tied directly to the observed failure.
   - If the failure is unrelated to local code, say so and avoid speculative edits.
6. Verify locally and report residual risk.
   - Run the most relevant local command available.
   - Suggest rerunning the GitLab pipeline or pushing the branch when local verification cannot fully reproduce CI.

## Guardrails

- Do not retry, cancel, or play GitLab jobs unless the user explicitly asks.
- Do not assume the latest branch pipeline is the MR pipeline when both exist; report which one was inspected.
- Do not over-claim if job traces are truncated, expired, or unavailable.
