<!-- agent-hub-rules -->
## Agent Hub Collaboration Guidelines (GitHub Copilot)

- Start by running `python3 -B agent_hub/scripts/hub.py handoff --hub agent_hub --module <me>` (or `status`) and reading `agent_hub/board/DIGEST.md`.
- Check `agent_hub/OWNERSHIP.yaml` before proposing edits outside the active module.
- For cross-module changes, create a CR via `python3 -B agent_hub/scripts/hub.py cr new` instead of editing another module directly.
- Before committing or opening a PR, run `hub.py check --working-tree` (pre-commit), `hub.py board sync`, `hub.py check --git-base auto`, `hub.py verify`, and `hub.py pr-brief` (plus `hub.py upstream check` when `upstream_repos` are configured).
