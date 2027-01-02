# 00｜实战评估与版本演进（v0.1 → v1.3+）

[返回总览](../README.md) · 下一篇：[01｜架构全景与协作协议](01-architecture-and-protocol.md)

> **评估视角：** 站在“真实研发团队（以及单人多 worktree 并行场景）开箱即用”的视角，对 v0.1 版 `agent-hub/` 做工程体检，识别 7 项会直接导致抵触、合并冲突或安全漏防的短板，并持续演进至当前的 v1.3+（含 Agent Skill、拉取式 `handoff` 与 QA 全量加固）。

---

## 1. 对 v0.1 的 7 项实战缺陷评估与 v1.0 优化对照

| 编号 | 严重度 | v0.1 实战短板 | 真实团队会踩的坑 | v1.0 优化落点（已实现） |
|---|:---:|---|---|---|
| **E1** | **P0** | 开发者/Agent 需手改 YAML 与 CR 模板，命令分散在 4 个脚本中 | 团队觉得“填表比写代码累”，两天后弃用 | 新增统一入口 CLI [`scripts/hub.py`](../scripts/hub.py)（含 `init` / `doctor` / `status` / `cr new|list|transition` / `board sync` / `check` / `digest` / `dashboard`）+ 根目录可执行入口 `agent-hub` |
| **E2** | **P0** | `DIGEST.md` 默认写入动态 UTC 分钟级时间戳 | 两个并行 PR 同时刷新 `DIGEST.md`，每次必现时间戳文本冲突 | `generate_digest.py` 默认改为**确定性无时间戳输出**（字节完全可复现；保留 `--with-timestamp` 可选开关） |
| **E3** | **P0** | 顺序编号 `CR-0001`、`CR-0002` 在并行分支极易撞号 | 模块 A 和模块 B 同天各开一个分支都建 `CR-0003`，合入撞车 | `hub.py cr new` 默认生成无碰撞编号 **`CR-<YYYYMMDD>-<from>-<NN>`**（仍兼容历史 `CR-0001`）；`check_hub_integrity.py` 新增**重复 CR ID 硬拦截** |
| **E4** | **P1** | `check_ownership.py` 只看 `git diff --name-only`，不区分删除/修改 | 某 Agent 可误删他人已定稿 CR，或静默篡改 `OWNERSHIP.yaml` / `AGENTS.md` / `scripts/**` | 升级为 `git diff --name-status`：**硬拦截删除 `rfc/CR-*.md`**；修改治理文件触发 **`[GOVERNANCE_APPROVAL_REQUIRED]`**（`--strict-governance` 可阻断）；支持自动读取 `git config agent.module` |
| **E5** | **P1** | 缺少跨模块阻塞期间的“合法软解耦”追踪 | 像 `gateway` 的 `CompatAdapter` 这种临时适配层，对方合入后容易遗忘成为永久债 | 在 `board/<mod>.yaml` 新增 **`temporary_shims`**（`{ "<CR-ID>": "<本模块临时适配路径>" }`）；当对应 CR 变为 `RESOLVED` 时 `check_hub_integrity.py` 自动报警 **`[CLEANUP_DUE]`** |
| **E6** | **P1** | 缺少主流 AI IDE 一键规则接入与本机体检 | 团队成员用 Cursor / Claude Code / Copilot / Antigravity 工具各异，配置参差不齐 | 新增 `templates/ide/` 规则模板 + `init_hub.py --install-ide-rules --install-hook --module-me <mod>` + **`hub.py doctor`** 一键体检 |
| **E7** | **P1** | 缺少可视化看板、一键现场演示与培训演练材料 | 纯靠文字讲概念，团队听不懂、没体感、不敢直接往主仓接 | 新增离线单文件 HTML 看板 [`generate_dashboard.py`](../scripts/generate_dashboard.py)、30 秒真实 Git 演示脚本 [`run_demo.py`](../scripts/run_demo.py)、15 分钟上手指南与 20 分钟实战演练剧本（[`onboarding/`](../onboarding/TEAM_QUICKSTART_15MIN.md)） |

---

## 2. v1.1 → v1.3+ 关键能力里程碑

| 阶段 | 已落地核心能力 | 解决的新问题 |
|---|---|---|
| **v1.1** | 多技术栈预设（`generic`/`web`/`python`/`go`/`cpp`）、`agent_hub/` 自动发现、NUL-safe `-z` Git 解析、`safe_resolve_under()`、双语离线看板 | 降低不同语言团队接入成本，消除特殊文件名误报与路径穿越隐患 |
| **v1.2** | 跨平台 `--open` 自动弹出浏览器（WSL/Windows/macOS/Linux）、交互式向导 `init --interactive`、`agent-hub.cmd` | 零参数记忆门槛，解决 WSL 无法直接打开本地看板的痛点 |
| **v1.3 / v1.3.1** | `default_base_branch` 守卫、`hub.py upstream check`、`hub.py verify`、`hub.py pr-brief`、堆叠 PR `strip_before_merge`、ADR 自动 `SUPERSEDED`、便携式 Agent Skill（`skills/agent-hub/`） | 补齐跨仓基线核对、验证证据留痕、PR 就绪审核与即插即用 Agent 技能分发 |
| **Unreleased（`8b9aa63`）** | 拉取式 `hub.py handoff`（中英双语三区交接单）、`board sync --remove-blocker`（重复或逗号分隔）、`[UNCOMMITTED_CHANGES_NOT_CHECKED]` 零噪音提示、`REGISTRY.yaml` `[CONTRACT_APPROVAL_REQUIRED]`、重复 ADR ID 拦截、严格 ASCII SemVer 与无损 YAML 往返、dotfile 与跨平台路径加固 | 消除“人肉消息队列”切换成本，消灭未提交检查假绿与 `contract bump` 误拦 |

---

## 3. 仍刻意延后的候选项（避免过度设计）

1. **Webhook 消息推送 Bot（飞书 / 钉钉 / 企业微信）**：等团队用 `hub.py status`、`hub.py handoff` 和 `DASHBOARD.html` 跑稳 1–2 周后再接。
2. **完整多仓联邦索引服务**：跨仓基线偏移检测已由轻量的 `upstream_repos` + `hub.py upstream check` 覆盖；重型联邦索引服务仅在多仓耦合显著上升后考虑。
3. **LLM 自动 PR 评审评论**：先把确定性脚本门禁（越界 / 契约漂移 / 状态机 / 临时 shim 清理 / 验证证据）做牢，再叠加 LLM 辅助评审。

---

## 4. 一页式价值主张（可直接发群介绍）

> **“不是多填表，而是给每个人的 AI Agent 配一套防撞车交通规则。”**
> - **开发变快**：本模块 Agent 自己跑单测、自己拉 `handoff` 任务单，不再靠人类当“人肉消息队列”重拼上下文；
> - **零越界背锅**：谁改了谁的目录、谁的契约升级了，一条命令/CI 立即亮灯；
> - **30 秒看懂全局**：`hub.py status`（终端晨会）+ `DASHBOARD.html`（浏览器看板）+ `DIGEST.md`（AI 开工同步）。
