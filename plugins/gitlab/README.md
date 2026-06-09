# Codex GitLab Plugin

A local Codex plugin for GitLab repository, merge request, discussion, CI, and publishing workflows.

This plugin is intentionally `glab`-first. It uses the authenticated GitLab CLI plus local `git` instead of a hosted connector, so it works with GitLab.com and self-hosted GitLab instances supported by `glab`.

## Capabilities

- `gitlab`: General GitLab entrypoint for repository, issue, merge request, and pipeline triage.
- `gl-address-comments`: Fetch and reason over GitLab merge request discussions, including unresolved resolvable notes.
- `gl-fix-ci`: Inspect GitLab CI pipelines, failed jobs, and job trace snippets.
- `gl-publish`: Publish local changes by staging, committing, pushing, and creating a draft merge request.

## Requirements

- Codex with local plugin support.
- GitLab CLI `glab`.
- A `glab` login for the GitLab host used by your repository.

Install and authenticate `glab`:

```bash
brew install glab
glab auth login
glab auth status
```

For self-hosted GitLab, authenticate against the same host used by your repository remote:

```bash
glab auth login --hostname gitlab.example.com
glab auth status --hostname gitlab.example.com
```

This plugin does not use a GitLab MCP server or a Codex connector. It uses your local `glab` credentials and local `git` checkout.

## Installation

Recommended install from GitHub:

```bash
codex plugin marketplace add YanxingLiu/codex-plugin-gitlab --ref main
codex plugin add gitlab@codex-plugin-gitlab
```

Start a new Codex thread after installation so the GitLab skills are loaded.

Verify installation:

```bash
codex plugin list
```

You should see `gitlab@codex-plugin-gitlab` as `installed, enabled`.

## Local Development Install

Clone the repository into a plugin folder named `gitlab`, because Codex plugin folder names must match the manifest name:

```bash
mkdir -p ~/plugins
git clone https://github.com/YanxingLiu/codex-plugin-gitlab.git ~/plugins/gitlab
```

Add or update your personal marketplace entry at `~/.agents/plugins/marketplace.json`:

```json
{
  "name": "personal",
  "interface": {
    "displayName": "Personal"
  },
  "plugins": [
    {
      "name": "gitlab",
      "source": {
        "source": "local",
        "path": "./plugins/gitlab"
      },
      "policy": {
        "installation": "AVAILABLE",
        "authentication": "ON_INSTALL"
      },
      "category": "Developer Tools"
    }
  ]
}
```

Then install it from the personal marketplace:

```bash
codex plugin add gitlab@personal
```

Start a new Codex thread after installing so the new skills are loaded.

## Usage

Use the plugin from inside a local GitLab repository checkout, or provide a GitLab project URL / MR URL / issue URL explicitly. The plugin will use local `git` plus authenticated `glab`.

Common prompts:

```text
Summarize the GitLab MR for this branch.
```

```text
Address unresolved review comments on MR !123.
```

```text
Debug the failing GitLab pipeline for this branch.
```

```text
Publish these changes as a draft GitLab merge request.
```

The bundled skills are:

- `gitlab`: General repository, issue, merge request, diff, and pipeline triage.
- `gl-address-comments`: Read unresolved merge request discussions and implement selected fixes.
- `gl-fix-ci`: Inspect failing pipelines and job traces before changing code.
- `gl-publish`: Commit, push, and open a draft merge request through `glab`.

Before using the plugin in a repository, confirm `glab` can see the right GitLab host:

```bash
git remote -v
glab auth status
glab repo view
```

For write workflows, ask explicitly. The skills do not push, comment, resolve discussions, retry jobs, cancel jobs, approve, merge, or create merge requests unless requested.

## Helper Scripts

Fetch merge request discussions:

```bash
python skills/gl-address-comments/scripts/fetch_mr_discussions.py --repo . --mr 123 --json
```

Inspect a pipeline or the current branch/MR pipeline:

```bash
python skills/gl-fix-ci/scripts/inspect_mr_pipelines.py --repo . --pipeline-id 456 --json
```

Both scripts use `glab api` and avoid third-party Python dependencies.

## Safety Model

The skills are conservative about write actions. They do not comment, resolve discussions, retry jobs, cancel jobs, approve, merge, push, or create merge requests unless the user explicitly asks for that action.

## License

MIT
