#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from shutil import which
from typing import Any, Sequence
from urllib.parse import quote

FAILED_STATUSES = {"failed", "canceled", "cancelled"}
TRACE_MARKERS = (
    "error",
    "fail",
    "failed",
    "traceback",
    "exception",
    "assert",
    "panic",
    "fatal",
    "timeout",
    "segmentation fault",
)


class CommandResult:
    def __init__(self, returncode: int, stdout: str, stderr: str):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inspect failing GitLab MR or branch pipelines and extract job trace snippets.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--repo", default=".", help="Path inside the target Git repository.")
    parser.add_argument("--mr", default=None, help="Merge request IID or URL. Defaults to current branch MR.")
    parser.add_argument("--pipeline-id", default=None, help="Inspect a specific pipeline ID.")
    parser.add_argument("--max-lines", type=int, default=160)
    parser.add_argument("--context", type=int, default=30)
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text output.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = find_git_root(Path(args.repo))
    if repo_root is None:
        print("Error: not inside a Git repository.", file=sys.stderr)
        return 1
    if not ensure_glab(repo_root):
        return 1

    project = glab_api_json(["projects/:fullpath"], repo_root)
    pipeline_source = "explicit"
    mr_iid: str | None = None
    if args.pipeline_id:
        pipeline = glab_api_json([f"projects/:fullpath/pipelines/{args.pipeline_id}"], repo_root)
    else:
        mr_iid = resolve_mr_iid(args.mr, repo_root, quiet=True)
        if mr_iid:
            pipeline_source = "merge_request"
            pipeline = latest_mr_pipeline(mr_iid, repo_root)
        else:
            pipeline_source = "branch"
            pipeline = latest_branch_pipeline(repo_root)
    if not pipeline:
        print("Error: no pipeline found.", file=sys.stderr)
        return 1

    pipeline_id = str(pipeline.get("id") or args.pipeline_id)
    jobs = glab_api_json([f"projects/:fullpath/pipelines/{pipeline_id}/jobs", "--paginate"], repo_root)
    if not isinstance(jobs, list):
        print("Error: unexpected jobs JSON shape.", file=sys.stderr)
        return 1

    failed_jobs = [job for job in jobs if normalize(job.get("status")) in FAILED_STATUSES]
    analyzed = [
        analyze_job(
            job,
            repo_root=repo_root,
            max_lines=max(1, args.max_lines),
            context=max(1, args.context),
        )
        for job in failed_jobs
    ]
    payload = {
        "project": pick(project, ["id", "path_with_namespace", "web_url", "default_branch"]),
        "source": pipeline_source,
        "merge_request_iid": mr_iid,
        "pipeline": pick(
            pipeline,
            ["id", "iid", "status", "ref", "sha", "web_url", "created_at", "updated_at"],
        ),
        "failed_job_count": len(failed_jobs),
        "failed_jobs": analyzed,
    }

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        render_text(payload)

    return 1 if failed_jobs else 0


def find_git_root(start: Path) -> Path | None:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=start,
        text=True,
        capture_output=True,
    )
    if result.returncode != 0:
        return None
    return Path(result.stdout.strip())


def run_glab(args: Sequence[str], cwd: Path) -> CommandResult:
    process = subprocess.run(
        ["glab", *args],
        cwd=cwd,
        text=True,
        capture_output=True,
    )
    return CommandResult(process.returncode, process.stdout, process.stderr)


def ensure_glab(repo_root: Path) -> bool:
    if which("glab") is None:
        print("Error: glab is not installed or not on PATH.", file=sys.stderr)
        return False
    result = run_glab(["auth", "status"], repo_root)
    if result.returncode == 0:
        return True
    message = (result.stderr or result.stdout or "").strip()
    print(message or "Error: glab is not authenticated.", file=sys.stderr)
    return False


def resolve_mr_iid(value: str | None, repo_root: Path, quiet: bool = False) -> str | None:
    if value:
        parsed = parse_mr_iid(value)
        if parsed:
            return parsed
        if not quiet:
            print(f"Error: unable to parse MR IID from {value!r}.", file=sys.stderr)
        return None
    branch = git_current_branch(repo_root)
    if not branch:
        return None
    result = run_glab(
        ["mr", "list", "--source-branch", branch, "--output", "json", "--per-page", "20"],
        repo_root,
    )
    if result.returncode != 0:
        if not quiet:
            message = (result.stderr or result.stdout or "").strip()
            print(message or "Error: unable to list merge requests.", file=sys.stderr)
        return None
    try:
        matches = json.loads(result.stdout or "[]")
    except json.JSONDecodeError:
        return None
    if not isinstance(matches, list) or not matches:
        return None
    open_matches = [mr for mr in matches if str(mr.get("state", "")).lower() == "opened"]
    selected = open_matches[0] if open_matches else matches[0]
    iid = selected.get("iid") or selected.get("number") or selected.get("id")
    return str(iid) if iid is not None else None


def parse_mr_iid(value: str) -> str | None:
    stripped = value.strip()
    if stripped.isdigit():
        return stripped
    match = re.search(r"/-/merge_requests/(\d+)", stripped)
    if match:
        return match.group(1)
    return None


def latest_mr_pipeline(mr_iid: str, repo_root: Path) -> dict[str, Any] | None:
    pipelines = glab_api_json(
        [f"projects/:fullpath/merge_requests/{mr_iid}/pipelines", "--paginate"],
        repo_root,
    )
    if not isinstance(pipelines, list) or not pipelines:
        return None
    failing = [p for p in pipelines if normalize(p.get("status")) in FAILED_STATUSES]
    selected = failing[0] if failing else pipelines[0]
    return glab_api_json([f"projects/:fullpath/pipelines/{selected['id']}"], repo_root)


def latest_branch_pipeline(repo_root: Path) -> dict[str, Any] | None:
    branch = git_current_branch(repo_root)
    if not branch:
        return None
    endpoint = f"projects/:fullpath/pipelines?ref={quote(branch, safe='')}"
    pipelines = glab_api_json([endpoint, "--paginate"], repo_root)
    if not isinstance(pipelines, list) or not pipelines:
        return None
    failing = [p for p in pipelines if normalize(p.get("status")) in FAILED_STATUSES]
    selected = failing[0] if failing else pipelines[0]
    return glab_api_json([f"projects/:fullpath/pipelines/{selected['id']}"], repo_root)


def git_current_branch(repo_root: Path) -> str | None:
    result = subprocess.run(
        ["git", "branch", "--show-current"],
        cwd=repo_root,
        text=True,
        capture_output=True,
    )
    branch = result.stdout.strip()
    return branch or None


def glab_api_json(args: Sequence[str], repo_root: Path) -> Any:
    result = run_glab(["api", *args, "--output", "json"], repo_root)
    if result.returncode != 0:
        message = "\n".join(filter(None, [result.stderr, result.stdout])).strip()
        raise SystemExit(message or f"Error: glab api {' '.join(args)} failed.")
    try:
        return json.loads(result.stdout or "null")
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Error: unable to parse glab api JSON: {exc}.") from exc


def glab_api_text(args: Sequence[str], repo_root: Path) -> tuple[str, str | None]:
    result = run_glab(["api", *args], repo_root)
    if result.returncode != 0:
        message = "\n".join(filter(None, [result.stderr, result.stdout])).strip()
        return "", message or f"glab api {' '.join(args)} failed."
    return result.stdout, None


def analyze_job(job: dict[str, Any], repo_root: Path, max_lines: int, context: int) -> dict[str, Any]:
    job_id = str(job.get("id"))
    trace, error = glab_api_text([f"projects/:fullpath/jobs/{job_id}/trace"], repo_root)
    snippet = extract_snippet(trace, max_lines=max_lines, context=context) if trace else ""
    return {
        "id": job.get("id"),
        "name": job.get("name"),
        "stage": job.get("stage"),
        "status": job.get("status"),
        "web_url": job.get("web_url"),
        "allow_failure": job.get("allow_failure"),
        "failure_reason": job.get("failure_reason"),
        "trace_error": error,
        "trace_snippet": snippet,
    }


def extract_snippet(text: str, max_lines: int, context: int) -> str:
    lines = text.splitlines()
    marker_index = None
    for index in range(len(lines) - 1, -1, -1):
        lowered = lines[index].lower()
        if any(marker in lowered for marker in TRACE_MARKERS):
            marker_index = index
            break
    if marker_index is None:
        selected = lines[-max_lines:]
    else:
        start = max(0, marker_index - context)
        end = min(len(lines), marker_index + context + 1)
        selected = lines[start:end]
        if len(selected) > max_lines:
            selected = selected[-max_lines:]
    return "\n".join(selected)


def normalize(value: Any) -> str:
    return str(value or "").strip().lower().replace("_", "-")


def pick(data: Any, keys: list[str]) -> dict[str, Any]:
    if not isinstance(data, dict):
        return {}
    return {key: data.get(key) for key in keys if key in data}


def render_text(payload: dict[str, Any]) -> None:
    project = payload.get("project", {})
    pipeline = payload.get("pipeline", {})
    print(f"Project: {project.get('path_with_namespace', 'unknown')}")
    print(f"Pipeline: {pipeline.get('id')} {pipeline.get('status')} {pipeline.get('web_url', '')}")
    print(f"Source: {payload.get('source')}")
    print(f"Failed jobs: {payload.get('failed_job_count', 0)}")
    for job in payload.get("failed_jobs", []):
        print("")
        print(f"Job: {job.get('name')} [{job.get('stage')}] {job.get('status')}")
        print(f"URL: {job.get('web_url', '')}")
        if job.get("failure_reason"):
            print(f"Reason: {job.get('failure_reason')}")
        if job.get("trace_error"):
            print(f"Trace error: {job.get('trace_error')}")
        snippet = job.get("trace_snippet") or ""
        if snippet:
            print("Trace snippet:")
            print(snippet)


if __name__ == "__main__":
    raise SystemExit(main())
