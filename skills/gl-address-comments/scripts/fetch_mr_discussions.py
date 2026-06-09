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


class CommandResult:
    def __init__(self, returncode: int, stdout: str, stderr: str):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch GitLab merge request discussions through glab api.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--repo", default=".", help="Path inside the target Git repository.")
    parser.add_argument("--mr", default=None, help="Merge request IID or URL. Defaults to current branch MR.")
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

    mr_iid = resolve_mr_iid(args.mr, repo_root)
    if mr_iid is None:
        return 1

    project = glab_api_json(["projects/:fullpath"], repo_root)
    mr = glab_api_json([f"projects/:fullpath/merge_requests/{mr_iid}"], repo_root)
    discussions = glab_api_json(
        [f"projects/:fullpath/merge_requests/{mr_iid}/discussions", "--paginate"],
        repo_root,
    )
    if not isinstance(discussions, list):
        print("Error: unexpected discussions JSON shape.", file=sys.stderr)
        return 1

    unresolved = count_unresolved(discussions)
    payload = {
        "project": pick(project, ["id", "path_with_namespace", "web_url", "default_branch"]),
        "merge_request": pick(
            mr,
            [
                "iid",
                "title",
                "state",
                "draft",
                "web_url",
                "source_branch",
                "target_branch",
                "author",
            ],
        ),
        "summary": {
            "discussion_count": len(discussions),
            "unresolved_discussion_count": unresolved,
        },
        "discussions": discussions,
    }

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        render_text(payload)
    return 0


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


def resolve_mr_iid(value: str | None, repo_root: Path) -> str | None:
    if value:
        parsed = parse_mr_iid(value)
        if parsed:
            return parsed
        print(f"Error: unable to parse MR IID from {value!r}.", file=sys.stderr)
        return None

    branch = git_current_branch(repo_root)
    if not branch:
        print("Error: unable to resolve current branch.", file=sys.stderr)
        return None
    result = run_glab(
        ["mr", "list", "--source-branch", branch, "--output", "json", "--per-page", "20"],
        repo_root,
    )
    if result.returncode != 0:
        message = (result.stderr or result.stdout or "").strip()
        print(message or "Error: unable to list merge requests.", file=sys.stderr)
        return None
    try:
        matches = json.loads(result.stdout or "[]")
    except json.JSONDecodeError as exc:
        print(f"Error: unable to parse MR list JSON: {exc}.", file=sys.stderr)
        return None
    if not isinstance(matches, list) or not matches:
        print(f"Error: no merge request found for branch {branch!r}.", file=sys.stderr)
        return None
    open_matches = [mr for mr in matches if str(mr.get("state", "")).lower() == "opened"]
    selected = open_matches[0] if open_matches else matches[0]
    iid = selected.get("iid") or selected.get("number") or selected.get("id")
    if iid is None:
        print("Error: MR list did not include an IID.", file=sys.stderr)
        return None
    return str(iid)


def parse_mr_iid(value: str) -> str | None:
    stripped = value.strip()
    if stripped.isdigit():
        return stripped
    match = re.search(r"/-/merge_requests/(\d+)", stripped)
    if match:
        return match.group(1)
    return None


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


def count_unresolved(discussions: list[dict[str, Any]]) -> int:
    count = 0
    for discussion in discussions:
        notes = discussion.get("notes") or []
        if any(note.get("resolvable") and not note.get("resolved") for note in notes):
            count += 1
    return count


def pick(data: Any, keys: list[str]) -> dict[str, Any]:
    if not isinstance(data, dict):
        return {}
    return {key: data.get(key) for key in keys if key in data}


def render_text(payload: dict[str, Any]) -> None:
    project = payload.get("project", {})
    mr = payload.get("merge_request", {})
    summary = payload.get("summary", {})
    print(f"Project: {project.get('path_with_namespace', 'unknown')}")
    print(f"MR: !{mr.get('iid')} {mr.get('title', '')}")
    print(f"URL: {mr.get('web_url', '')}")
    print(
        "Discussions: "
        f"{summary.get('discussion_count', 0)} total, "
        f"{summary.get('unresolved_discussion_count', 0)} unresolved"
    )
    for discussion in payload.get("discussions", []):
        notes = discussion.get("notes") or []
        unresolved = any(note.get("resolvable") and not note.get("resolved") for note in notes)
        if not unresolved:
            continue
        print("")
        print(f"Discussion {discussion.get('id', '')}: unresolved")
        for note in notes:
            author = (note.get("author") or {}).get("username") or "unknown"
            body = " ".join(str(note.get("body") or "").split())
            print(f"- {author}: {body[:240]}")


if __name__ == "__main__":
    raise SystemExit(main())
