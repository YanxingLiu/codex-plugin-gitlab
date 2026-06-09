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
- GitLab CLI:

```bash
brew install glab
glab auth login
```

For self-hosted GitLab, authenticate against the same host used by your repository remote.

## Install Locally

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
