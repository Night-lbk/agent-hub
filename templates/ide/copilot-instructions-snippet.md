<!-- agent-hub-rules -->
## Agent Hub Collaboration Guidelines (GitHub Copilot)

- Check `agent_hub/OWNERSHIP.yaml` before proposing edits outside the active module.
- Read `agent_hub/board/DIGEST.md` for current contract versions and open CRs.
- For cross-module changes, create a CR via `python3 -B agent_hub/scripts/hub.py cr new` instead of editing another module directly.
- Before opening a PR, run `hub.py check --git-base auto`, `hub.py verify`, and `hub.py pr-brief` (plus `hub.py upstream check` when `upstream_repos` are configured).
