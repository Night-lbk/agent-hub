<!-- agent-hub-rules -->
## Agent Hub 团队协作规则（Claude Code）

- 开工前先运行：`python3 agent_hub/scripts/hub.py status --hub agent_hub --module <你的模块>` 并阅读 `agent_hub/board/DIGEST.md`。
- 严格遵守 `agent_hub/OWNERSHIP.yaml` 的目录写权限；遇到跨模块问题用 `hub.py cr new` 发提案，严禁越界修改他人模块代码。
- 收工前运行 `hub.py board sync` 与 `hub.py check --git-base <base>`。
