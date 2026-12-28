# AGENTS.md — 团队多 Agent 协作宪法（所有 AI 工具通用）

> 将本文件纳入每个开发者所用 AI 工具的项目规则（Antigravity Rules / Cursor `.cursorrules` / Claude Code `CLAUDE.md` / Codex `AGENTS.md`）。
> 请在对话开始时明确告知 Agent：`当前负责模块：<module_name>`。

## 1. 角色与硬边界

1. 唯一写权限事实源是 `agent_hub/OWNERSHIP.yaml`。
2. 你**只能**修改以下三类路径：
   - 本模块 `write_paths` 下的代码与测试；
   - 本模块专属状态卡 `agent_hub/board/<module_name>.yaml`；
   - 在 `agent_hub/rfc/` 下新建跨模块变更请求（或更新 `to_module == <module_name>` 的 CR 处理记录）。
3. **绝对禁止**直接修改其他模块的源码、删除他人已定稿的 CR，或未经双签私自修改 `contract_paths` 与 `OWNERSHIP.yaml`。

## 2. 开工必做 3 步（低 Token 同步）

1. 确认已拉取最新目标分支代码。
2. 依次读取：
   - `agent_hub/board/DIGEST.md`（全局状态、契约版本、漂移告警）；
   - `agent_hub/rfc/` 中 `to_module == <module_name>` 且状态为 `OPEN` / `ACCEPTED` 的 CR；
   - 与本任务相关的 `agent_hub/decisions/ADR-*.md`（不得擅自推翻 `ACCEPTED` 决策）。
3. 若本模块存在 `NEEDS_SYNC` 契约漂移，先提醒人类确认是否优先完成适配。

## 3. 遇到跨模块问题怎么办？

发现他人模块有 Bug、缺字段、常量错误或接口不匹配时：
1. **停止**编辑他人模块文件；
2. 复制 `agent_hub/rfc/TEMPLATE.md`，新建 `agent_hub/rfc/CR-XXXX-<slug>.md`（`status: OPEN`，附精确行号、证据、最小建议 diff 与验证断言）；
3. 在 `agent_hub/board/<module_name>.yaml` 的 `related_crs` / `blockers` 中登记该 CR 编号，继续推进本模块工作。

## 4. 收工必做 2 步

1. 运行自检（若环境可用）：
   - `python3 agent_hub/scripts/check_ownership.py --hub agent_hub --module <module_name> --git-base <base_ref>`
   - `python3 agent_hub/scripts/check_hub_integrity.py --hub agent_hub`
2. 更新 `agent_hub/board/<module_name>.yaml` 的 `branch`、`head_sha`、`status`、`consumed_contracts`、`updated_at` 与 `next_steps`；如解决了某张 CR，将其状态更新为 `VERIFIED`/`RESOLVED` 并填入 `resolution_commit`。

## 5. 人类最终拍板红线

涉及以下事项时必须暂停并请求人类明确确认：
- 修改 `OWNERSHIP.yaml`；
- 公共契约的 `MAJOR` 破坏性变更；
- 推翻已处于 `ACCEPTED` 状态的 ADR；
- 推送或合入受保护主干分支。
