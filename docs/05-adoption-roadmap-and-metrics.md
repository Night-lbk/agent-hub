# 05｜落地路线图与治理指标

[返回总览](../README.md) · 上一篇：[04｜CI 自动化与 Git 集成指南](04-ci-automation-and-git-integration.md)

---

## 1. 三阶段无痛落地路线（Day 1 → Week 4）

| 阶段 | 周期 | 最小动作 | 退出标准 |
|---|---|---|---|
| **Phase 1：骨架与试点 MVP** | Day 1（0.5–1 天） | 用 `init_hub.py` 在目标仓生成 `agent_hub/`；配好 `OWNERSHIP.yaml`；每人把 `agent_hub/AGENTS.md` 纳入本地 AI 工具规则并设 `git config agent.module <mod>`；迁移 **2 张真实跨模块待办**为试点 `CR-0001` / `CR-0002` | 至少 2 个模块各自用本模块 Agent 完整跑通一次“发 CR → 消化 → 闭环” |
| **Phase 2：CI 硬门禁** | Week 2 | 接入 `check_ownership.py` 与 `check_hub_integrity.py` 到 CI/PR；在主干合入后自动生成更新 `board/DIGEST.md`；契约 PR 强制附 `static_assert` 或 Mock 校验 | 连续 1 周零“未审批越界修改”混入主干 |
| **Phase 3：Bot 与多仓联邦** | Week 3–4 | 按需挂接 Webhook 通知 Bot（推送 `P0` CR 与 `NEEDS_SYNC` 到群聊）；若存在 `repo-a` + `repo-b` + `repo-c` 多仓协作，将 `contracts/REGISTRY.yaml` 抽离到独立联邦仓 | 跨仓 ABI/常量漂移在 PR 阶段即可自动告警 |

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
