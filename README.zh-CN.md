# Agent Hub

[English](README.md) | **简体中文**

[![License: MIT + NO CLAUDE](https://img.shields.io/badge/License-MIT%20%2B%20NO%20CLAUDE-red.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-zero%20(stdlib%20only)-brightgreen.svg)](pyproject.toml)
[![CI](https://github.com/Night-lbk/agent-hub/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)

**面向“多人 + 多 AI Agent 并行研发”团队的 Git 原生协作公共空间。**

不要再让不同人的 AI Agent 顺手改坏别人模块、静默漂移接口契约、或者把关键决策遗失在个人聊天记录里。Agent Hub 为任意代码仓提供**版本化共享黑板**、**硬所有权护栏**、**无碰撞跨模块变更单（CR）**、**临时适配层清理追踪**与**离线交互式看板**——**零第三方依赖，仅需 Python 3.9+ 标准库**。

---

## 1. 痛点与解法

| 多 AI 并行研发痛点 | Agent Hub 解法 |
|---|---|
| **越界修改他人模块** — Agent A 联调时“好心”改坏模块 B | `OWNERSHIP.yaml` 写权限白名单 + NUL-safe Git 检查（`--working-tree` / `--staged` / `--git-base`）硬拦截越界与删 CR |
| **契约 / ABI 静默漂移** — 前后端或系统模块各自拷贝过期类型与常量 | 单一事实源 `contracts/REGISTRY.yaml` + 严格 SemVer `contract bump`，自动标出全部 `NEEDS_SYNC` 下游 |
| **临时兼容代码变成永久债务** — 上游修复后适配层无人清理 | `temporary_shims` 绑定 CR ID；CR 一旦 `RESOLVED`，自动触发 `[CLEANUP_DUE]` |
| **上下文丢失与 Token 膨胀** — 每次新会话不知道别人改了什么 | 确定性、无时间戳冲突的 `board/DIGEST.md`（约 30 行）同步全局态势 |
| **跨窗口交接靠“人肉消息队列”** — 切 worktree 时每次都要重拼约束提示词 | 拉取式 `hub.py handoff --module <me>` 输出中英双语三区任务单（Checklist / 上游备注 / 安全收尾命令），无待办时输出 `UP_TO_DATE` |
| **关键决策被反复推翻** — 今天的架构约束明天被另一个 Agent 暗自违背 | 轻量 `decisions/ADR-*.md` 沉淀不可逆决策，重复 ID 硬拦截，`supersedes` 自动标记旧 ADR 为 `SUPERSEDED` |

## 2. 适合哪些人使用？

- **多人协作团队**：不同开发者各带 Cursor / Claude Code / Codex / Copilot / Antigravity 在同一个 Monorepo 并行开发。
- **独立全栈开发者**：同时开多个 Agent 分工推进 `frontend`、`backend` 与 `worker`，不想它们互相覆写。
- **平台 / 基础架构 / 系统研发团队**：对 C++/Go/Rust/Python 公共契约、ABI 与 OpenAPI Schema 有严格防漂移要求。

---

## 3. 三步看懂怎么用

1. **先画边界**：在 `OWNERSHIP.yaml` 里写清哪个目录归哪个模块（以及对应哪个 AI Agent）。
2. **一页同步 / 拉取交接**：开工前让 AI 读约 30 行的 `board/DIGEST.md`，或运行 `hub.py handoff --module <me>` 直接拿到待办任务单。
3. **发单不越界**：需要改别人模块的代码时，跑一条 `hub.py cr new` 发变更单，**绝不让 AI 顺手改别人代码**。

---

## 4. 60 秒直接体验（自动弹出浏览器）

```bash
git clone https://github.com/Night-lbk/agent-hub.git
# 国内镜像（GitCode）：
# git clone https://gitcode.com/gcw_37kVsS6X/agent-hub.git

cd agent-hub

# WSL / macOS / Linux 一键演示并自动打开交互看板
python3 -B scripts/hub.py demo --open

# Windows PowerShell / CMD 一键演示并自动打开交互看板
.\agent-hub.cmd demo --open
```

> **自动兼容多平台弹出浏览器（`--open`）：**
> - **WSL**：自动调用 `wslpath -w` 转成 Windows 路径并转义 `cmd.exe` 元字符后直接拉起 Windows 默认浏览器（同时打印备用路径）。
> - **原生 Windows**：自动调用 `os.startfile`。
> - **macOS / Linux 桌面**：自动调用 `open` / `xdg-open`。
> - **无头 SSH 终端**：不会报错，自动给出 `python3 -m http.server 8765 -d ...` 提示。

---

## 5. 一条命令接入你的项目（支持交互式向导）

懒得记参数？直接用交互式问答向导（回车即选默认值）：

```bash
python3 -B /path/to/agent-hub/scripts/hub.py init --interactive
```

或者用命令行一次性初始化：

```bash
python3 -B /path/to/agent-hub/scripts/hub.py init \
  --target /path/to/your-repo \
  --project my-app \
  --modules frontend,backend,worker \
  --stack web \
  --lang zh \
  --install-ide-rules \
  --install-ci github \
  --install-hook \
  --module-me frontend
```

> **提示：** 在仓库任意子目录执行 `hub.py` 都会自动向上发现 `agent_hub/`（或 `.agent_hub/`），无需手动传 `--hub`。也支持通过 `pip install -e .` 安装全局 `agent-hub` 命令（零依赖）。

### 内置 5 大技术栈预设（`--stack`）

| 预设 | 契约目录 | 模块写权限路径 | 适用场景 |
|---|---|---|---|
| `web` | `packages/contracts/**` | `packages/<mod>/**` | TypeScript / React / Next.js / Node Monorepo |
| `python` | `src/contracts/**` | `src/<mod>/**`, `tests/<mod>/**` | Python 服务、AI/ML 与数据工程 |
| `go` | `pkg/contracts/**` | `internal/<mod>/**`, `pkg/<mod>/**` | Go 微服务 |
| `cpp` | `src/contracts/**` | `src/<mod>/**`, `test/<mod>/**` | C/C++、系统与嵌入式研发 |
| `generic` | `src/contracts/**` | `src/<mod>/**`, `test/<mod>/**` | 任意自定义目录结构 |

### 开箱即用 AI 工具与 Agent Skill

`init --install-ide-rules` 会安全追加各 AI 工具原生规则，并自动安装通用 **`agent-hub` Skill**（不覆盖已有文档）：

| AI 工具 | 生成文件 |
|---|---|
| **Antigravity / Codex / Agent Skills** | `.agents/skills/agent-hub/SKILL.md` + 根目录 `AGENTS.md` |
| **Claude Code** | `.claude/skills/agent-hub/SKILL.md` + `CLAUDE.md`（带标记安全追加） |
| **Cursor** | `.cursor/rules/agent-hub.mdc`（`alwaysApply: true`） |
| **GitHub Copilot** | `.github/copilot-instructions.md` |

若只想为已有仓库单独安装 Skill，传入 `--install-skill`（或手动复制 [`skills/agent-hub/`](skills/agent-hub/SKILL.md) 到 `.agents/skills/agent-hub/` / `.claude/skills/agent-hub/`）。

---

## 6. 核心能力与最新特性

- **拉取式任务交接（`hub.py handoff`）**：面向多 worktree / 多会话场景，生成紧凑的中英双语三区交接单（顶部作用域与冲突仲裁规则 + 优先级 `- [ ]` Checklist、中部 CR/ADR 上游备注与 `[NO_RESOLUTION_NOTE]`/`[TEMPLATE_AC]` 缺口告警、底部安全参数收尾命令），无待办时输出单行 `UP_TO_DATE`。
- **精准移除阻塞与零噪音未提交提示**：`board sync --remove-blocker <ID>` 支持重复传参或逗号分隔批量移除；`check --git-base` 在 0 个已提交变更且工作区存在未提交改动时主动提示 `[UNCOMMITTED_CHANGES_NOT_CHECKED]`，工作区干净时完全静默。
- **即插即用 Agent Skill（[`skills/agent-hub/`](skills/agent-hub/SKILL.md)）**：`SKILL.md` + `references/cli-reference.md` + `references/collaboration-playbook.md`，`hub.py doctor` 自动体检安装状态。
- **跨仓基线校验（`hub.py upstream check`）**：在 `contracts/REGISTRY.yaml` 声明 `upstream_repos` 与 `pinned_sha`，一键检测关联兄弟仓 HEAD 漂移。
- **契约与模块验证执行器（`hub.py verify`）**：统一运行 `verify_cmd` / `verify_cmds`，支持 `--dry-run`、`--timeout`、`--json`，未知目标名返回退出码 `2`。
- **PR 就绪简报（`hub.py pr-brief`）**：一键核验目标基线分支（`default_base_branch`）、越界/拆单建议（`[SCOPE_SPLIT_SUGGESTED]`）、契约升版与联动文档（`[CONTRACT_BUMP_MISSING]`、`linked_docs`）、堆叠 PR 待剥离提交（`strip_before_merge`）与验证证据。
- **严格校验与安全加固**：`contracts/REGISTRY.yaml` 归类为契约文件（`[CONTRACT_APPROVAL_REQUIRED]`，不再误拦 `contract bump`）；重复 ADR ID 硬拦截；`adr new --status ACCEPTED --supersedes <OLD>` 自动将旧 ADR 置为 `SUPERSEDED`；严格 ASCII SemVer 与无损 YAML 引号/转义往返；`.github`/`.env` dotfile 路径保留与跨平台 `safe_resolve_under()` 路径穿越防护。

### CLI 命令速查表

| 任务 | 命令 |
|---|---|
| 本机体检 | `hub.py doctor [--json]` |
| 一屏状态简报 | `hub.py status --module <me> [--json]` |
| 拉取式交接任务单 | `hub.py handoff --module <me> [--lang en\|zh] [--json]` |
| 发起无碰撞 CR | `hub.py cr new --from <me> --to <owner> --priority P1 --title "..."` |
| 查看未关闭 CR | `hub.py cr list --to <me> --open [--json]` |
| 流转 CR 状态 | `hub.py cr transition --id <CR-ID> --status RESOLVED --commit <sha>` |
| 契约升版与广播 | `hub.py contract bump --id <contract> --version 1.4.0` |
| 新增 / 替代架构决策 | `hub.py adr new --title "..." --modules "frontend,backend"` |
| 同步模块状态卡 | `hub.py board sync --module <me> --status ACTIVE [--add-shim CR=path] [--remove-blocker ID]` |
| 提交 / 推送前检查 | `hub.py check --working-tree`（或 `--staged` / `--git-base auto`） |
| 运行验证命令 | `hub.py verify [--module <me>] [--dry-run] [--json]` |
| 核对上游兄弟仓 | `hub.py upstream check [--strict] [--json]` |
| 生成 PR 就绪简报 | `hub.py pr-brief --module <me> --target-branch <base>` |
| 生成确定性摘要 | `hub.py digest [--lang en\|zh]` |
| 打开离线交互看板 | `hub.py dashboard [--open] [--lang en\|zh]` |
| 运行 30 秒真实演示 | `hub.py demo [--open]` |

---

## 7. 四层架构概览

```mermaid
flowchart TB
    L1["L1 共享黑板：agent_hub/ (AGENTS.md + board/ + rfc/ + decisions/)"]
    L2["L2 边界与契约：OWNERSHIP.yaml + contracts/REGISTRY.yaml + temporary_shims"]
    L3["L3 CLI、Skill 与 IDE 规则：hub.py (status/handoff/cr/board) + Agent Skill + Cursor/Claude/Copilot/AGENTS.md"]
    L4["L4 确定性门禁与看板：NUL-safe 越界与 REGISTRY.yaml 校验 + verify / upstream / pr-brief + DIGEST.md + DASHBOARD.html"]
    L4 -->|"拦截越界 / 删 CR / 漂移"| L1
    L3 <-->|"status / handoff / cr / contract / board sync"| L1
    L3 -->|"执行边界"| L2
    L4 -->|"校验一致"| L2
```

---

## 8. 双技术栈完整示例

- **Web 全栈示例（英文）：** [`examples/fullstack-webapp/`](examples/fullstack-webapp/OWNERSHIP.yaml) — [DIGEST.md](examples/fullstack-webapp/board/DIGEST.md) · [DASHBOARD.html](examples/fullstack-webapp/board/DASHBOARD.html)
- **模块化后端服务示例（中文）：** [`examples/modular-service/`](examples/modular-service/OWNERSHIP.yaml) — [DIGEST.md](examples/modular-service/board/DIGEST.md) · [DASHBOARD.html](examples/modular-service/board/DASHBOARD.html)

---

## 9. 文档、培训与开源协议

- **英文快速上手：** [docs/QUICKSTART.md](docs/QUICKSTART.md)
- **Agent Skill 规范与参考：** [SKILL.md](skills/agent-hub/SKILL.md) · [CLI 参考](skills/agent-hub/references/cli-reference.md) · [协作剧本](skills/agent-hub/references/collaboration-playbook.md)
- **团队培训包：** [15 分钟上手指南](onboarding/TEAM_QUICKSTART_15MIN.md) · [20 分钟分组演练剧本](onboarding/LIVE_WORKSHOP_DRILL.md)
- **设计文档：** [00 优化评估](docs/00-evaluation-and-v2-optimizations.md) · [01 架构协议](docs/01-architecture-and-protocol.md) · [02 Schema 与状态机](docs/02-data-schemas-and-lifecycle.md) · [03 角色分工](docs/03-agent-roles-and-collaboration-rules.md) · [04 CI 集成](docs/04-ci-automation-and-git-integration.md) · [05 路线图与指标](docs/05-adoption-roadmap-and-metrics.md)

欢迎提交 Issue 与 PR！请参阅 [CONTRIBUTING.md](CONTRIBUTING.md)、[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)、[SECURITY.md](SECURITY.md) 与 [CHANGELOG.md](CHANGELOG.md)。

本项目采用 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE)（`LicenseRef-MITNC-1.0`）许可。
