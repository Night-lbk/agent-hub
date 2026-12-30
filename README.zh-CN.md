# Agent Hub

[English](README.md) | **简体中文**

[![License: MIT + NO CLAUDE](https://img.shields.io/badge/License-MIT%20%2B%20NO%20CLAUDE-red.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-zero%20(stdlib%20only)-brightgreen.svg)](pyproject.toml)
[![CI](https://github.com/Night-lbk/agent-hub/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)

**面向“多人 + 多 AI Agent 并行研发”团队的 Git 原生协作公共空间。**

不要再让不同人的 AI Agent 顺手改坏别人模块、静默漂移接口契约、或者把关键决策遗失在个人聊天记录里。Agent Hub 为任意代码仓提供**版本化共享黑板**、**硬所有权护栏**、**无碰撞跨模块变更单（CR）**、**临时适配层清理追踪**与**离线交互式看板**——**零第三方依赖，仅需 Python 3.9+ 标准库**。

---

## 1. 适合哪些人使用？

- **多人协作团队**：不同开发者各带 Cursor / Claude Code / Codex / Copilot / Antigravity 在同一个 Monorepo 并行开发。
- **独立全栈开发者**：同时开多个 Agent 分工推进 `frontend`、`backend` 与 `worker`，不想它们互相覆写。
- **平台 / 基础架构 / 系统研发团队**：对 C++/Go/Rust/Python 公共契约、ABI 与 OpenAPI Schema 有严格防漂移要求。

---

## 2. 三步看懂怎么用

1. **先画边界**：在 `OWNERSHIP.yaml` 里写清哪个目录归哪个模块（以及对应哪个 AI Agent）。
2. **一页同步**：每个人开工前，让 AI 只读约 30 行的 `board/DIGEST.md`，不用通读全仓和翻群聊。
3. **发单不越界**：需要改别人模块的代码时，跑一条 `hub.py cr new` 发变更单，**绝不让 AI 顺手改别人代码**。

---

## 3. 60 秒直接体验（自动弹出浏览器）

```bash
git clone https://github.com/Night-lbk/agent-hub.git
# 国内镜像（GitCode）：
# git clone https://gitcode.com/gcw_37kVsS6X/agent-hub.git

cd agent-hub

# WSL / macOS / Linux 一键演示并自动打开交互看板
python3 scripts/hub.py demo --open

# Windows PowerShell / CMD 一键演示并自动打开交互看板
.\agent-hub.cmd demo --open
```

> **自动兼容多平台弹出浏览器（`--open`）：**
> - **WSL**：自动调用 `wslpath -w` 转成 Windows 路径并直接拉起 Windows 默认浏览器（同时打印备用路径）。
> - **原生 Windows**：自动调用 `os.startfile`。
> - **macOS / Linux 桌面**：自动调用 `open` / `xdg-open`。
> - **无头 SSH 终端**：不会报错，自动给出 `python3 -m http.server 8765 -d ...` 提示。

---

## 4. 一条命令接入你的项目（支持交互式向导）

懒得记参数？直接用交互式问答向导（回车即选默认值）：

```bash
python3 /path/to/agent-hub/scripts/hub.py init --interactive
```

或者用命令行一次性初始化：

```bash
python3 /path/to/agent-hub/scripts/hub.py init \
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

> **提示：** 在仓库任意子目录执行 `hub.py` 都会自动向上发现 `agent_hub/`，无需手动传 `--hub`。也支持通过 `pip install -e .` 安装全局 `agent-hub` 命令（零依赖）。

### 内置 5 大技术栈预设（`--stack`）

| 预设 | 契约目录 | 模块写权限路径 | 适用场景 |
|---|---|---|---|
| `web` | `packages/contracts/**` | `packages/<mod>/**` | TypeScript / React / Next.js / Node Monorepo |
| `python` | `src/contracts/**` | `src/<mod>/**`, `tests/<mod>/**` | Python 服务、AI/ML 与数据工程 |
| `go` | `pkg/contracts/**` | `internal/<mod>/**`, `pkg/<mod>/**` | Go 微服务 |
| `cpp` | `src/contracts/**` | `src/<mod>/**`, `test/<mod>/**` | C/C++、系统与嵌入式研发 |
| `generic` | `src/contracts/**` | `src/<mod>/**`, `test/<mod>/**` | 任意自定义目录结构 |

---

## 5. v1.3.1 核心能力亮点

- **即插即用 Agent Skill（[`skills/agent-hub/`](skills/agent-hub/SKILL.md)）**：新增符合 Agent Skills 规范的通用技能包（`SKILL.md` + `references/cli-reference.md` + `references/collaboration-playbook.md`）。`hub.py init --install-skill`（或随 `--install-ide-rules` 自动执行）会一键安装到 `.agents/skills/agent-hub/` 与 `.claude/skills/agent-hub/`；也可复制到全局目录（如 `~/.gemini/config/skills/agent-hub/`、`~/.claude/skills/agent-hub/`），让任意 Agent 读 Skill 即可按标准 4 阶段流程协同开发。
- **`hub.py doctor` 技能检测**：自动检查仓库内是否已安装 `agent-hub` skill。
- **跨仓基线校验（`hub.py upstream check`）**：在 `contracts/REGISTRY.yaml` 声明 `upstream_repos` 与 `pinned_sha`，一键检测关联兄弟仓 HEAD 漂移。
- **契约与模块验证执行器（`hub.py verify`）**：统一运行 `verify_cmd` / `verify_cmds`，支持 `--dry-run`、`--timeout` 与 `--json`。
- **PR 就绪简报（`hub.py pr-brief`）**：一键核验目标基线分支（`default_base_branch`）、越界/拆单建议（`[SCOPE_SPLIT_SUGGESTED]`）、契约升版与联动文档（`[CONTRACT_BUMP_MISSING]`、`linked_docs`）、堆叠 PR 待剥离提交（`strip_before_merge`）与验证证据。
- **ADR 自动替代与完整性防漂移**：`adr new --status ACCEPTED --supersedes <OLD>` 自动将旧 ADR 置为 `SUPERSEDED`；`check_hub_integrity.py` 额外告警 `ADR_SUPERSEDE_DRIFT`、`STRIP_REQUIRED` 与 `VERIFICATION_STALE`。
- **工程体验修复**：消除 `DIGEST.md` / `DASHBOARD.html` 尾随空格、恢复动态连续章节号与近期已关闭 CR、`init_hub.py` 自动写入 `.gitignore` 且忽略 `__pycache__/*.pyc`、`agent-hub.cmd` 优先使用 `py -3 -B`。
- **v1.2.0 基础能力保留**：跨平台 `--open` 浏览器弹窗、交互式向导 `init --interactive`、NUL-safe `-z` Git 解析、中英双语、离线交互看板与 `safe_resolve_under()` 路径安全护栏。

---

## 5. 双技术栈完整示例

- **Web 全栈示例（英文）：** [`examples/fullstack-webapp/`](examples/fullstack-webapp/OWNERSHIP.yaml) — [DIGEST.md](examples/fullstack-webapp/board/DIGEST.md) · [DASHBOARD.html](examples/fullstack-webapp/board/DASHBOARD.html)
- **模块化后端服务示例（中文）：** [`examples/modular-service/`](examples/modular-service/OWNERSHIP.yaml) — [DIGEST.md](examples/modular-service/board/DIGEST.md) · [DASHBOARD.html](examples/modular-service/board/DASHBOARD.html)

---

## 6. 文档与培训入口

- **英文快速上手：** [docs/QUICKSTART.md](docs/QUICKSTART.md)
- **团队培训包：** [15 分钟上手指南](onboarding/TEAM_QUICKSTART_15MIN.md) · [20 分钟分组演练剧本](onboarding/LIVE_WORKSHOP_DRILL.md)
- **设计文档：** [00 优化评估](docs/00-evaluation-and-v2-optimizations.md) · [01 架构协议](docs/01-architecture-and-protocol.md) · [02 Schema 与状态机](docs/02-data-schemas-and-lifecycle.md) · [03 角色分工](docs/03-agent-roles-and-collaboration-rules.md) · [04 CI 集成](docs/04-ci-automation-and-git-integration.md) · [05 路线图与指标](docs/05-adoption-roadmap-and-metrics.md)

## 7. 开源贡献与协议

欢迎提交 Issue 与 PR！请参阅 [CONTRIBUTING.md](CONTRIBUTING.md)、[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)、[SECURITY.md](SECURITY.md) 与 [CHANGELOG.md](CHANGELOG.md)。

本项目采用 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE)（`LicenseRef-MITNC-1.0`）许可。
