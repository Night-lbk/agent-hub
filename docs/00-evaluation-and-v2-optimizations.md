# 00｜v0.1 实战评估与 v1.0 生产可用化优化设计

[返回总览](../README.md) · 下一篇：[01｜架构全景与协作协议](01-architecture-and-protocol.md)

> **评估视角：** 站在“明天就要拉着真实研发团队一起学习并使用”的视角，对 v0.1 版 `agent-hub/` 做严格工程体检，识别 7 项会直接导致团队抵触、合并冲突或安全漏防的实战短板，并已在 v1.0 中全部落地修复。

---

## 1. 对 v0.1 的 7 项实战缺陷评估与 v1.0 优化对照

| 编号 | 严重度 | v0.1 实战短板 | 真实团队会踩的坑 | v1.0 优化落点（已实现） |
|---|:---:|---|---|---|
| **E1** | **P0** | 开发者/Agent 需手改 YAML 与 CR 模板，命令分散在 4 个脚本中 | 团队觉得“填表比写代码累”，两天后弃用 | 新增统一入口 CLI [`scripts/hub.py`](../scripts/hub.py)（含 `init` / `doctor` / `status` / `cr new|list|transition` / `board sync` / `check` / `digest` / `dashboard`）+ 根目录可执行入口 `agent-hub` |
| **E2** | **P0** | `DIGEST.md` 默认写入动态 UTC 分钟级时间戳 | 两个并行 PR 同时刷新 `DIGEST.md`，每次必现时间戳文本冲突 | `generate_digest.py` 默认改为**确定性无时间戳输出**（字节完全可复现；保留 `--with-timestamp` 可选开关） |
| **E3** | **P0** | 顺序编号 `CR-0001`、`CR-0002` 在并行分支极易撞号 | 模块 A 和模块 B 同天各开一个分支都建 `CR-0003`，合入撞车 | `hub.py cr new` 默认生成无碰撞编号 **`CR-<YYYYMMDD>-<from>-<NN>`**（仍兼容历史 `CR-0001`）；`check_hub_integrity.py` 新增**重复 CR ID 硬拦截** |
| **E4** | **P1** | `check_ownership.py` 只看 `git diff --name-only`，不区分删除/修改 | 某 Agent 可误删他人已定稿 CR，或静默篡改 `OWNERSHIP.yaml` / `AGENTS.md` / `scripts/**` | 升级为 `git diff --name-status`：**硬拦截删除 `rfc/CR-*.md`**；修改治理文件触发 **`[GOVERNANCE_APPROVAL_REQUIRED]`**（`--strict-governance` 可阻断）；支持自动读取 `git config agent.module` |
| **E5** | **P1** | 缺少跨模块阻塞期间的“合法软解耦”追踪 | 像 `transport` 的 `ProtocolCompatAdapter` 这种临时适配层，对方合入后容易遗忘成为永久债 | 在 `board/<mod>.yaml` 新增 **`temporary_shims`**（`{ "<CR-ID>": "<本模块临时适配路径>" }`）；当对应 CR 变为 `RESOLVED` 时 `check_hub_integrity.py` 自动报警 **`[CLEANUP_DUE]`** |
| **E6** | **P1** | 缺少主流 AI IDE 一键规则接入与本机体检 | 团队成员用 Cursor / Claude Code / Copilot / Antigravity 工具各异，配置参差不齐 | 新增 `templates/ide/` 规则模板 + `init_hub.py --install-ide-rules --install-hook --module-me <mod>` + **`hub.py doctor`** 一键体检 |
| **E7** | **P1** | 缺少可视化看板、一键现场演示与明天培训演练材料 | 纯靠文字讲概念，团队听不懂、没体感、不敢直接往主仓接 | 新增离线单文件 HTML 看板 [`generate_dashboard.py`](../scripts/generate_dashboard.py)、30 秒真实 Git 演示脚本 [`run_demo.py`](../scripts/run_demo.py)、15 分钟上手指南与 20 分钟实战演练剧本（[`onboarding/`](../onboarding/TEAM_QUICKSTART_15MIN.md)） |

---

## 2. 仍需在真实团队落地后观察的 v1.1 候选项（暂不过度设计）

为了保证明天就能清爽落地，以下重型能力刻意不在 v1.0 引入：
1. **Webhook 消息推送 Bot（飞书 / 钉钉 / 企业微信）**：等团队用 `hub.py status` 和 `DASHBOARD.html` 跑稳 1–2 周后再接。
2. **多仓联邦索引服务（跨 `repo-a` + `repo-b` + `repo-c`）**：目前单仓内嵌 `agent_hub/` 成本最低，后续可将 `contracts/REGISTRY.yaml` 抽离。
3. **LLM 自动 PR 评审评论**：先把确定性脚本门禁（越界 / 契约漂移 / 状态机 / 临时 shim 清理）做牢，再叠加 LLM 辅助评审。

---

## 3. 明天上手的 1 页式价值主张（可直接发群预告）

> **“不是多填表，而是给每个人的 AI Agent 配一套防撞车交通规则。”**
> - **开发变快**：本模块 Agent 自己跑单测、自己查状态，不再被别人的半成品分支卡死；
> - **零越界背锅**：谁改了谁的目录、谁的契约升级了，一条命令/CI 立即亮灯；
> - **30 秒看懂全局**：`hub.py status`（终端晨会）+ `DASHBOARD.html`（浏览器看板）+ `DIGEST.md`（AI 开工同步）。
