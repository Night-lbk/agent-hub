# 03｜Agent 角色分工与协作规则

[返回总览](../README.md) · 上一篇：[02｜数据 Schema 与工件生命周期](02-data-schemas-and-lifecycle.md) · 下一篇：[04｜CI 自动化与 Git 集成指南](04-ci-automation-and-git-integration.md)

---

## 1. 四类角色与读写权限矩阵

| 角色 | 职责定位 | 业务代码写权限 | `OWNERSHIP.yaml` | `contracts/` | `board/*.yaml` | `rfc/` | `decisions/` |
|---|---|---|:---:|:---:|:---:|:---:|:---:|
| **Module Owner Agent** | 负责单一模块的设计、实现、单测与状态上报 | **仅本模块 `write_paths`** | 只读 | 只读（可提 CR） | **仅本模块卡** | 新建 / 更新归己 CR | 只读（可起草提案） |
| **Contract Architect Agent** | 维护公共契约、SemVer 与 ABI 护栏 | 仅 `contract_paths` | 只读（可提案） | **写（需人类双签）** | 只读 | 审阅 / 发起 | 维护 ADR |
| **Integrator / Gatekeeper Agent** | CI/PR 自动化裁判、越界阻断与全局 Digest | **只读（绝不改业务码）** | 只读 | 只读 | **仅生成 `DIGEST.md`** | 评论/打标 | 只读 |
| **Human Owner（人类开发者）** | 拍板方向、审批越界/契约/合入主干 | 最终决策权 | **审批权** | **双签权** | 抽查 | 裁决争议 | **拍板权** |

---

## 2. Module Owner Agent 标准工作流（开工 / 编码 / 收工）

每个开发者的 AI Agent 在每个任务会话中遵循 **3-1-2 纪律**：

### 开工 3 步（低 Token 同步，通常 < 1,500 tokens）
1. 执行 `git pull` 拉取最新代码与 `agent_hub/`。
2. 只读两类共享文件：
   - `agent_hub/board/DIGEST.md`（全局一屏态势：契约版本、各模块状态、漂移告警）；
   - `agent_hub/rfc/` 下 `to_module == <本模块>` 且状态为 `OPEN` / `ACCEPTED` 的 CR。
3. 检查自己模块是否被标为 **`NEEDS_SYNC`**：若是，先向人类汇报“存在契约版本升级，建议先完成适配”，再开始新功能开发。

### 编码 1 条红线
- **严格守界**：编辑任何文件前心算是否位于本模块 `write_paths`。一旦发现需要修改他人模块代码或公共契约，**立即停手**，在 `agent_hub/rfc/` 新建 `CR-XXXX.md` 并继续用最小接口适配推进本模块工作。

### 收工 2 步（完成状态广播）
1. 本地跑通 `check_ownership.py --hub agent_hub --module <mod> --git-base <base>` 与 `check_hub_integrity.py --hub agent_hub`。
2. 更新 `agent_hub/board/<mod>.yaml`（分支名、最新 `head_sha`、已适配契约版本、阻塞项、已处理的 CR 状态与 `resolution_commit`），随本模块 PR 一并提交。

---

## 3. Contract Architect Agent 协作规则

1. **契约优先于实现**：任何新增跨模块能力，先合入小体积的契约 PR（含完整注释 + 默认值 + 编译期 `static_assert` / Mock 合规校验），再由各模块 Agent 并行实现。
2. **禁止“未登记先改”**：修改 `contract_paths` 下任意文件时，必须同步更新 `contracts/REGISTRY.yaml` 中的 `current_version` 与 `updated_at`。
3. **破坏性变更保护**：若为 `MAJOR` 升级，必须在 PR 描述中列出 `REGISTRY.yaml` 中所有 `consumers`，并附带对应的适配 CR 编号或迁移指南。
4. **杜绝双套定义**：发现某模块私自拷贝结构体或保留过期 `Fake` 定义时，直接向该模块发 `P1` CR 要求收敛至单一契约源。

---

## 4. Integrator / Gatekeeper Agent 审查清单

在每次 PR 提交或定时巡检时，Integrator 依次执行 5 项确定性检查（不靠主观猜测）：
1. **越界检查**：运行 `check_ownership.py`，任何非授权目录改动直接阻断并列出对应 Owner。
2. **契约同步检查**：若 PR 改动了 `contract_paths`，确认 `REGISTRY.yaml` 版本号已递增且说明了受影响消费者。
3. **Hub 完整性检查**：运行 `check_hub_integrity.py`，确保无损坏 Schema、无非法 CR 状态、无遗漏的 `board/*.yaml`。
4. **高优 CR 提醒**：列出与本次 PR 涉及模块相关的未关闭 `P0`/`P1` CR，防止“带病合入”。
5. **刷新 `DIGEST.md`**：在主干分支合入后自动重跑 `generate_digest.py`，把最新态势写回公共黑板。

---

## 5. 有界 Sync Swarm 联合会诊协议（20% 关键场景）

日常 **80%** 的开发走上述异步黑板；仅在以下 **3 类高耦合节点** 启动同工作区多 Agent 同步会诊（例如使用 `/teamwork`）：
- 大版本架构评审与新契约冻结；
- 跨 >= 3 个模块的疑难联合排障或性能回归定位；
- 里程碑封板前的跨模块一致性审查。

**硬性收敛纪律（防止无限群聊）：**
1. **明确角色集合**：通常 3–5 个（受影响模块 Agent + 1 名 Integrator 主持人），严禁无关模块加入噪声。
2. **严格轮次上限 `<= 3` 轮**：
   - **Round 1（各自陈述事实）**：每个 Agent 仅输出本模块证据（文件/行号/契约约束/风险），不提跨模块猜测。
   - **Round 2（冲突对齐与方案收敛）**：针对接口、状态机与所有权边界提出唯一推荐方案与备选方案。
   - **Round 3（产出落地物）**：形成明确的契约变更草案、各模块 CR 清单与 ADR；**若第 3 轮仍有分歧，主持人立即冻结讨论并把二选一决策表交给人类拍板**。
3. **会诊必落盘**：会诊结束的唯一有效产出是 Git 里的 **契约 PR + `ADR-XXXX.md` + 若干 `CR-XXXX.md`**，绝不把关键结论仅留在聊天记录里。
