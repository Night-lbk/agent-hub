<!-- agent-hub-rules -->
## Agent Hub 团队协作规则（Claude Code）

- 开工前先运行：`python3 -B agent_hub/scripts/hub.py handoff --hub agent_hub --module <你的模块>`（或 `status`），并阅读 `agent_hub/board/DIGEST.md`。
- 严格遵守 `agent_hub/OWNERSHIP.yaml` 的目录写权限；遇到跨模块问题用 `python3 -B agent_hub/scripts/hub.py cr new` 发提案，严禁越界修改他人模块代码。
- 收工与提 PR 前依次运行：`hub.py check --working-tree`（提交前）、`hub.py board sync`（精确清理阻塞可用 `--remove-blocker`）、`hub.py check --git-base auto`、`hub.py verify` 与 `hub.py pr-brief`（若涉及跨仓依赖，加跑 `hub.py upstream check`）。
