# Agent Hub v1.0：多人 + 多 AI Agent 团队协作公共空间

> **一句话定位：** 面向“不同开发者各带一个 AI Agent 并行开发不同模块”的 **Git-Native 协作公共空间**。通过 **统一 CLI (`hub.py`) + 共享黑板 + 硬所有权边界 + 单一契约源 + 无碰撞 CR 状态机 + 临时 Shim 清理追踪 + 离线可视化看板**，明天就能让整个团队直接学习使用。
>
> **独立性声明：** 本目录（`agent-hub/`）完全独立于任意业务仓库，**零第三方依赖**（纯 Python 3 标准库），兼容 Antigravity / Cursor / Claude Code / GitHub Copilot / Codex。

---

## 1. 明天带团队上手的 3 个最快入口

1. **先看 30 秒真实 Git 现场演示（投屏神器）：**
   ```bash
   python3 agent-hub/scripts/run_demo.py --keep
   ```
   自动演练：`init_hub` → 模拟越界修改被拦截 → 发 CR → 登记临时 shim → 对方 `RESOLVED` → 自动报警 `CLEANUP_DUE` → 生成离线 HTML 看板 `DASHBOARD.html`。
2. **发给全体开发人员的速查手册：** [15 分钟上手指南](onboarding/TEAM_QUICKSTART_15MIN.md)
3. **20 分钟分组实战演练剧本：** [LIVE_WORKSHOP_DRILL.md](onboarding/LIVE_WORKSHOP_DRILL.md)

---

## 2. 四层架构速览

```mermaid
flowchart TB
    L1["L1 共享黑板: agent_hub/ (AGENTS.md + board/ + rfc/ + decisions/)"]
    L2["L2 边界与契约: OWNERSHIP.yaml + contracts/REGISTRY.yaml + temporary_shims"]
    L3["L3 统一 CLI 与 IDE 接入: hub.py + templates/ide/ (Cursor/Claude/Copilot/Codex)"]
    L4["L4 自动门禁与可视化: check_ownership.py + check_hub_integrity.py + DIGEST.md + DASHBOARD.html"]
    L4 -->|"阻断越界/删CR + 漂移与CLEANUP_DUE告警"| L1
    L3 <-->|"status / cr new|transition / board sync"| L1
    L3 -->|"严格遵守"| L2
    L4 -->|"确定性校验"| L2
```

---

## 3. 全目录导航

### A. 评估与详细设计文档（`docs/`）

| 序号 | 文档 | 核心内容 |
|---:|---|---|
| 00 | [v0.1 实战评估与 v1.0 优化设计](docs/00-evaluation-and-v2-optimizations.md) | 识别的 7 项团队实战短板（E1–E7）及 v1.0 全部落地修复对照表 |
| 01 | [架构全景与协作协议](docs/01-architecture-and-protocol.md) | 四层架构、跨模块异步 CR 时序图、契约广播流、5 种反模式硬防线 |
| 02 | [数据 Schema 与工件生命周期](docs/02-data-schemas-and-lifecycle.md) | `OWNERSHIP.yaml`、`REGISTRY.yaml`、`board/*.yaml`、`CR` 状态机与 `ADR` |
| 03 | [Agent 角色分工与协作规则](docs/03-agent-roles-and-collaboration-rules.md) | 4 类角色权限矩阵、3-1-2 纪律、有界 Sync Swarm 会诊协议（<= 3 轮） |
| 04 | [CI 自动化与 Git 集成指南](docs/04-ci-automation-and-git-integration.md) | 单仓内嵌 vs 多仓联邦、GitCode/GitLab/GitHub Actions YAML、`pre-push` hook |
| 05 | [落地路线图与治理指标](docs/05-adoption-roadmap-and-metrics.md) | Day 1 → Week 4 推进节奏、4 项核心 KPI、人类 4 条审批红线 |

### B. 明日培训与演练包（`onboarding/`）

- [TEAM_QUICKSTART_15MIN.md](onboarding/TEAM_QUICKSTART_15MIN.md) — 首次接入 3 步 + 日常 5 条命令 + AI 工具开场白 + 常见 FAQ
- [LIVE_WORKSHOP_DRILL.md](onboarding/LIVE_WORKSHOP_DRILL.md) — 20 分钟团队会议流程 + 5 关分组演练任务卡

### C. 统一 CLI 与零依赖治理脚本（`scripts/` + `agent-hub`）

| 入口 / 脚本 | 核心职责 |
|---|---|
| [`agent-hub`](agent-hub) / [`scripts/hub.py`](scripts/hub.py) | 统一进程内 CLI：`init` / `doctor` / `status` / `cr new|list|transition` / `contract bump` / `adr new` / `board sync` / `check` / `digest` / `dashboard`（支持 `--json`） |
| [`scripts/_hub_model.py`](scripts/_hub_model.py) | 统一领域模型与单遍快照加载器（消除重复解析与漂移计算） |
| [`scripts/init_hub.py`](scripts/init_hub.py) | 一键初始化骨架，支持 `--install-hook`、`--install-ide-rules`、`--module-me` |
| [`scripts/check_ownership.py`](scripts/check_ownership.py) | 支持 `--files` / `--git-base` / `--working-tree` / `--staged` 与 `--json`：拦越界、拦删除 CR、标契约与治理审批 |
| [`scripts/check_hub_integrity.py`](scripts/check_hub_integrity.py) | 校验 Schema、重复 CR ID、契约漂移（`NEEDS_SYNC`）、临时适配层到期（`CLEANUP_DUE`） |
| [`scripts/generate_digest.py`](scripts/generate_digest.py) | 生成**确定性无时间戳** `DIGEST.md`（消除并行 PR 冲突） |
| [`scripts/generate_dashboard.py`](scripts/generate_dashboard.py) | 生成单文件离线 HTML 看板 `DASHBOARD.html`（KPI / 漂移 / 三栏 CR / Shims） |
| [`scripts/run_demo.py`](scripts/run_demo.py) | 30 秒真实 Git 仓库全流程端到端演示 |
| [`scripts/_hub_parser.py`](scripts/_hub_parser.py) | 轻量 YAML 与 frontmatter 读写解析器 + 状态机跳转表 |

### D. 模板、多 IDE 规则、样例与测试

- 核心模板：`templates/`（[AGENTS.md](templates/AGENTS.md)、[OWNERSHIP.yaml](templates/OWNERSHIP.yaml)、[CONTRACT_REGISTRY.yaml](templates/CONTRACT_REGISTRY.yaml)、[BOARD_MODULE.yaml](templates/BOARD_MODULE.yaml)、[RFC_CR_TEMPLATE.md](templates/RFC_CR_TEMPLATE.md)、[ADR_TEMPLATE.md](templates/ADR_TEMPLATE.md)）
- 角色 Prompt：`templates/prompts/`（[module-owner](templates/prompts/module-owner-agent.md)、[contract-architect](templates/prompts/contract-architect-agent.md)、[integrator](templates/prompts/integrator-agent.md)）
- 多 IDE 规则：`templates/ide/`（[Cursor `.mdc`](templates/ide/cursor-agent-hub.mdc)、[Claude Code](templates/ide/claude-md-snippet.md)、[GitHub Copilot](templates/ide/copilot-instructions-snippet.md)）
- distributed-rpc 样例：`examples/distributed-rpc/`（含 [CR-0001](examples/distributed-rpc/rfc/CR-0001-runtime-max-devices-20.md)、[CR-0002](examples/distributed-rpc/rfc/CR-0002-protocol-session-epoch.md)、[ADR-0001](examples/distributed-rpc/decisions/ADR-0001-single-contract-header-and-no-intrusion.md)、[DIGEST.md](examples/distributed-rpc/board/DIGEST.md)、[DASHBOARD.html](examples/distributed-rpc/board/DASHBOARD.html)）
- 单元测试：[`tests/test_agent_hub.py`](tests/test_agent_hub.py)（纯 `unittest`，覆盖解析、越界、删 CR、重复 ID、状态机、shim 清理、确定性 Digest、HTML 看板与 CLI）

---

## 4. 在真实仓库 1 分钟启用

```bash
# 1) 初始化并一键安装 IDE 规则 + pre-push 防越界钩子 + 当前模块标识
python3 agent-hub/scripts/hub.py init \
  --target /path/to/your-repo \
  --project distributed-rpc-demo \
  --modules transport,protocol,scheduler,runtime \
  --install-ide-rules \
  --install-hook \
  --module-me transport

# 2) 本机一键体检 + 晨会简报
cd /path/to/your-repo
python3 agent_hub/scripts/hub.py doctor --hub agent_hub --repo .
python3 agent_hub/scripts/hub.py status --hub agent_hub --module transport
```
