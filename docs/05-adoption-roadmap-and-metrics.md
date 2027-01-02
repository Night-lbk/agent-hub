# 05｜落地路线图与治理指标

[返回总览](../README.md) · 上一篇：[04｜CI 自动化与 Git 集成指南](04-ci-automation-and-git-integration.md)

---

## 1. 三阶段无痛落地路线（Day 1 → Week 4）

| 阶段 | 周期 | 最小动作 | 退出标准 |
|---|---|---|---|
| **Phase 1：骨架与试点 MVP** | Day 1（0.5–1 天） | 用 `hub.py init --interactive`（或带 `--install-ide-rules --install-skill --install-hook`）生成 `agent_hub/`；配好 `OWNERSHIP.yaml` 与 `default_base_branch`；每人设 `git config agent.module <mod>` 并跑 `hub.py doctor`；迁移 **2 张真实跨模块待办**为试点 CR，并用 `hub.py dashboard --open` 对齐全局 | 至少 2 个模块各自用本模块 Agent 完整跑通一次“发 CR → `handoff` 拉取交接 → 闭环” |
| **Phase 2：CI 硬门禁与验证证据** | Week 2 | 接入 `hub.py check` 与 `check_hub_integrity.py` 到 CI/PR；配置 `verify_cmd` / `verify_cmds`，提 PR 前跑 `hub.py verify` 与 `hub.py pr-brief`；主干合入后自动刷新 `board/DIGEST.md` | 连续 1 周零“未审批越界修改”混入主干，且 `READY_FOR_MERGE` 模块验证记录新鲜 |
| **Phase 3：跨仓基线与 Bot** | Week 3–4 | 多仓协作场景先在 `REGISTRY.yaml` 配置 `upstream_repos` 并启用 `hub.py upstream check`；按需挂接 Webhook 通知 Bot（推送 `P0` CR 与 `NEEDS_SYNC` 到群聊）或抽离联邦契约仓 | 跨仓 ABI/常量漂移在 PR 阶段即可自动告警 |

> **单人多 Agent（多 worktree）简化路径：** 若目前只有 1 名开发者同时驱动 2–4 个 worktree，可跳过 CI Webhook，直接落地 `OWNERSHIP.yaml` + `board/*.yaml` + `hub.py handoff --module <me>` + `hub.py check --working-tree`，把跨窗口切换成本降到最低，后续再平滑扩展到多人团队。

---

## 2. 可量化治理 KPI

建议团队每两周复盘一次以下 4 项指标（全部可从 Git 历史与 `agent_hub/` 自动统计）：

| 指标 | 定义 | 启用前典型值 | 健康目标 |
|---|---|---:|---:|
| **越界修改率** | PR 修改了非本模块 `write_paths` 的比例 | 高（常在联调期顺手改他人代码） | **< 5%**（且 100% 经对方审批） |
| **契约漂移事故数** | 合入主干/联调后才暴露的接口签名或常量不一致次数 | 每迭代数次 | **0 次**（编译期/CI 阶段拦截） |
| **跨模块 rebase 耗时** | 因拷贝他人分支临时修复而导致的合入前手工剥离耗时 | 数小时–1 天 / 次 | **< 15 分钟 / 次** |
| **CR 周转时长（P0/P1）** | `rfc/CR-XXXX.md` 从 `OPEN` 到 `RESOLVED` 的中位时长 | 口头沟通易石沉大海 | **P0 <= 0.5 天，P1 <= 2 天** |

---

## 3. 人类不可让渡的 4 条审批红线

Agent 团队能极大提升实现、评审、测试与沟通效率，但以下 **4 个动作必须永远保留人类最终拍板权**：

1. **修改 `OWNERSHIP.yaml` 边界**：防止 Agent 为省事自行扩大写权限。
2. **契约 `MAJOR` 破坏性升级**：需人类契约负责人与核心消费模块 Owner 双签。
3. **推翻或替代 `ACCEPTED` 状态的 ADR**：防止多个 Agent 反复摇摆。
4. **最终合入主干分支**：AI 负责提议、实现、自证测试与审查，人类负责为生产稳定性签字。
