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

### 开工 4 步（低 Token 同步，通常 < 1,500 tokens）
1. 执行 `git pull` 拉取最新代码与 `agent_hub/`。
2. 运行 `python3 -B agent_hub/scripts/hub.py handoff --module <mod>`（或 `hub.py status --module <mod>`）直接获取优先级 Checklist、上游 CR 备注与缺口提示（如 `[NO_RESOLUTION_NOTE]` / `[TEMPLATE_AC]`）；若配置了跨仓依赖，加跑 `hub.py upstream check`。
3. 浏览两类共享文件：
   - `agent_hub/board/DIGEST.md`（全局一屏态势：契约版本、各模块状态、漂移告警）；
   - `agent_hub/rfc/` 下 `to_module == <本模块>` 且状态为 `OPEN` / `ACCEPTED` 的 CR，以及相关 `ACCEPTED` ADR。
4. 检查自己模块是否被标为 **`NEEDS_SYNC`** 或 **`CLEANUP_DUE`**：若是，先向人类确认是否优先适配/清理临时 shim，再开始新功能开发。

### 编码 1 条红线
- **严格守界**：编辑任何文件前确认是否位于本模块 `write_paths`。一旦发现需要修改他人模块代码或公共契约，**立即停手**，运行 `hub.py cr new` 发起 CR；若被上游阻塞，只在**本模块目录**写最小适配层并用 `hub.py board sync --add-shim <CR-ID>=<path>` 登记；若是堆叠分支，用 `--stacked-on` 与 `--add-strip-commit` 登记待剥离提交。

### 收工 3 步（完成校验与状态广播）
1. 提交前先跑 `python3 -B agent_hub/scripts/hub.py check --module <mod> --working-tree`（防止脏工作区误用 `--git-base` 出现假绿），提交后再跑 `--git-base auto` 与 `hub.py verify --module <mod>`。
2. 运行 `hub.py board sync --module <mod> --status <STATUS> [--remove-blocker <CR-ID>] [--remove-shim <CR-ID>] [--verify-profiles unit,integration --verify-status PASS]`（`--remove-blocker` 支持重复传参或逗号分隔）；如解决了某张 CR，用 `hub.py cr transition --id <CR-ID> --status RESOLVED --commit <SHA> --note "<测试结果>"` 闭环。
3. 提 PR 前运行 `hub.py pr-brief --module <mod> --target-branch <target>` 核对目标基线分支与就绪状态。

---

## 3. Contract Architect Agent 协作规则

1. **契约优先于实现**：任何新增跨模块能力，先合入小体积的契约 PR（含完整注释 + 默认值 + Schema / 契约合规校验），再由各模块 Agent 并行实现。
2. **禁止“未登记先改”**：修改 `contract_paths` 下任意文件时，必须通过 `hub.py contract bump --id <contract> --version <X.Y.Z>` 同步递增严格 SemVer（否则触发 `[CONTRACT_BUMP_MISSING]`），并同步更新输出的 `[SYNC_DOCS]` / `linked_docs`；`contracts/REGISTRY.yaml` 改动会触发 `[CONTRACT_APPROVAL_REQUIRED]`，不再被误判为越界。
3. **破坏性变更保护**：若为 `MAJOR` 升级，必须在 PR 描述中列出 `REGISTRY.yaml` 中所有 `consumers`，并附带对应的适配 CR 编号或迁移指南；推翻旧架构决策时使用 `hub.py adr new --status ACCEPTED --supersedes <OLD-ID>` 自动将旧 ADR 置为 `SUPERSEDED`。
4. **杜绝双套定义**：发现某模块私自拷贝结构体或保留过期 `Fake` 定义时，直接向该模块发 `P1` CR 要求收敛至单一契约源。

---

## 4. Integrator / Gatekeeper Agent 审查清单

在每次 PR 提交或定时巡检时，Integrator 依次执行 6 项确定性检查（不靠主观猜测）：
1. **越界与范围检查**：运行 `hub.py check --module <mod> --git-base auto`（未提交阶段加跑 `--working-tree`），拦截非授权目录改动、删 CR 与 `[SCOPE_SPLIT_SUGGESTED]`。
2. **契约同步与跨仓基线检查**：确认 `contract_paths` 改动无 `[CONTRACT_BUMP_MISSING]`，且配置了 `upstream_repos` 时运行 `hub.py upstream check`。
3. **Hub 完整性检查**：核查 `NEEDS_SYNC`、`CLEANUP_DUE`、`STRIP_REQUIRED`、`VERIFICATION_STALE`、`ADR_SUPERSEDE_DRIFT` 与重复 CR/ADR ID。
4. **高优 CR 提醒**：列出与本次 PR 涉及模块相关的未关闭 `P0`/`P1` CR，防止“带病合入”。
5. **PR 就绪简报**：运行 `hub.py pr-brief --module <mod> --target-branch <target>` 核验目标基线分支与验证证据。
6. **刷新视图**：在主干分支合入后重跑 `hub.py digest` 与按需 `hub.py dashboard`，把最新态势写回公共黑板。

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
