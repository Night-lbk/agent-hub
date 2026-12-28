# 01｜架构全景与协作协议

[返回总览](../README.md) · 下一篇：[02｜数据 Schema 与工件生命周期](02-data-schemas-and-lifecycle.md)

---

## 1. 为什么不能把“公共空间”做成自由群聊？

多人 + 多 AI 并行研发时，最直觉但最容易失败的做法是建一个共享聊天室让多个 Agent 自由讨论、共同编辑同一工作区。实践证明这会迅速触发三个致命问题：
1. **上下文爆炸与幻觉传染**：A 模块的调试噪声灌进 B 模块的上下文，Token 暴涨且代码质量骤降。
2. **共识死循环**：两个 Agent 就接口命名或锁粒度来回礼貌妥协，迟迟无法收敛。
3. **无审计静默覆写**：两个 Agent 几乎同时编辑同一个公共头文件或依赖文件，人类难以追溯是谁改坏了不变量。

**Agent Hub 的核心设计原则：**
> **用“版本化的共享黑板（Git）”替代“易失性群聊”；用“硬所有权边界 + 可编译契约”替代“口头约定”；用“异步结构化 CR”替代“越界改码”。**

---

## 2. 四层架构全景

```mermaid
flowchart TB
    subgraph L1["L1: Git 共享黑板 (agent_hub/)"]
        A["AGENTS.md (统一协作宪法)"]
        D["board/DIGEST.md (自动压缩全局视图)"]
        M["board/*.yaml (各模块状态卡)"]
        R["rfc/CR-*.md (跨模块变更提案)"]
        ADR["decisions/ADR-*.md (不可逆架构决策)"]
    end

    subgraph L2["L2: 边界与契约层"]
        OWN["OWNERSHIP.yaml (目录写权限白名单)"]
        REG["contracts/REGISTRY.yaml (契约版本与消费者台账)"]
        HDR["代码仓 contracts/ 头文件 + static_assert"]
    end

    subgraph L3["L3: 多 Agent 协作执行层"]
        AG1["Module A Agent (本地 IDE/CLI)"]
        AG2["Module B Agent (本地 IDE/CLI)"]
        AG3["Contract Architect Agent"]
        SWARM["有界 Sync Swarm (仅关键节点 <= 3 轮)"]
    end

    subgraph L4["L4: 自动化裁判与广播层 (CI / Bot)"]
        C1["check_ownership.py (越界阻断)"]
        C2["check_hub_integrity.py (契约漂移检测)"]
        C3["generate_digest.py (更新全局 Digest)"]
    end

    AG1 -->|"只读 DIGEST + 写本模块与 board/A"| L1
    AG2 -->|"只读 DIGEST + 写本模块与 board/B"| L1
    AG3 -->|"演进契约与 ADR"| L2
    AG1 -.->|"跨模块需求: 新建 CR"| R
    R -.->|"拉取消化"| AG2
    SWARM -->|"收敛产出: 契约PR + ADR + CR"| L1
    AG1 -->|"提交 PR"| L4
    AG2 -->|"提交 PR"| L4
    L4 -->|"校验规则"| L2
    L4 -->|"回写 Digest 与告警"| D
```

### 各层职责边界

| 层级 | 所在位置 | 核心职责 | 关键约束 |
|---|---|---|---|
| **L1 共享黑板** | 主仓 `agent_hub/`（或独立联邦仓） | 存储所有 Agent 共享的事实源：规则、状态卡、变更单、架构决策 | 纯文本（YAML/Markdown），天然随 `git pull` / PR 同步 |
| **L2 边界与契约** | `OWNERSHIP.yaml` + `REGISTRY.yaml` + 真实头文件 | 唯一决定“谁能改哪个目录”与“接口当前长什么样” | 必须机器可读、编译期可校验（`static_assert` / Mock 测试） |
| **L3 执行层** | 各自开发机上的任意 AI 工具 | 按角色分工完成代码实现、单测与跨模块提案 | **工具无关**：支持 Antigravity、Cursor、Claude Code、Codex |
| **L4 自动裁判** | CI Pipeline / `pre-push` hook / Integrator Bot | 在合入前硬拦截越界修改、检出契约漂移、刷新 `DIGEST.md` | 不依赖 Agent “自觉”，由确定性脚本保底 |

---

## 3. 核心协议一：跨模块异步协作（零越界修改）

当模块 A 的 Agent 在实现或联调过程中发现模块 B 存在缺陷、缺失字段或常量错误时，**严禁直接修改模块 B 的源码**，而是走标准 CR 闭环：

```mermaid
sequenceDiagram
    participant DevA as 开发者 A
    participant AgA as Module A Agent
    participant Hub as Git 共享黑板 (agent_hub/)
    participant CI as Integrator / CI 门禁
    participant AgB as Module B Agent
    participant DevB as 开发者 B

    DevA->>AgA: "联调时发现 B 的常量与 SDK 不一致"
    AgA->>Hub: 1. 检查 OWNERSHIP.yaml，确认目标文件归 B 所有
    AgA->>Hub: 2. 在 rfc/ 新建 CR-XXXX.md (status: OPEN, 附建议 diff 与复现测试)
    AgA->>Hub: 3. 更新 board/A.yaml 的 blocked_by 或 related_crs
    AgA->>CI: 4. 提交 PR (只含 A 目录 + rfc/CR-XXXX.md)
    CI-->>AgA: check_ownership.py 退出码 0 (无越界，通过)
    DevB->>AgB: "拉最新代码，处理发给 B 的 CR"
    AgB->>Hub: 5. 读取 DIGEST.md 与 CR-XXXX.md
    AgB->>AgB: 6. 在 B 模块分支内修改代码并跑通 B 模块单测
    AgB->>Hub: 7. 更新 CR 为 RESOLVED (填 commit SHA) 并更新 board/B.yaml
    AgB->>CI: 8. 提交 B 的 PR
    CI-->>Hub: 校验通过，刷新 board/DIGEST.md 通知 A 解除阻塞
```

---

## 4. 核心协议二：契约变更广播与同步流

```mermaid
flowchart LR
    P["契约变更提案 (CR/ADR)"] --> CA["Contract Architect Agent 编写契约 PR"]
    CA --> SIGN["人类契约 Owner + 关键消费者双签"]
    SIGN --> VER["contracts/REGISTRY.yaml 升级 SemVer"]
    VER --> HOOK["CI 触发 check_hub_integrity.py + generate_digest.py"]
    HOOK --> DIFF{"消费者 board 版本 < current_version?"}
    DIFF -->|"是"| FLAG["DIGEST.md 自动标 NEEDS_SYNC + 列出影响模块"]
    DIFF -->|"否"| OK["保持 OK"]
    FLAG --> SYNC["下游 Agent 下次开工强制先读新契约并完成适配"]
    SYNC --> DONE["更新 board/<mod>.yaml 契约版本，告警自动清除"]
```

### SemVer 破坏性分级规则
- **PATCH（`x.y.Z`）**：注释、文档、向后兼容的断言补充 → 消费者无需阻塞合入。
- **MINOR（`x.Y.0`）**：新增可选字段（带默认值）、新增独立方法/枚举值 → 下游模块标 `NEEDS_SYNC`（告警，不强制阻断既有构建）。
- **MAJOR（`X.0.0`）**：修改/删除已有签名、结构体布局变化、语义不变量变更 → **必须**走两阶段弃用窗口或同步更新全部受影响消费者，CI `--strict` 模式阻断未对齐合入。

---

## 5. 五种常见多 Agent 反模式与硬防线

| 反模式 | 风险表现 | Agent Hub 硬防线 |
|---|---|---|
| **1. 越界静默改码** | Agent 顺手“帮隔壁修个 bug”，埋下未审批回归 | `check_ownership.py` 在 `pre-push` 与 CI 双重拦截（退出码 `1`） |
| **2. 无限共识循环** | 多 Agent 互评 PR 或群聊反复修改同一接口 | 异步 CR 单轮明确 `ACCEPTED/REJECTED`；同步会诊硬限制 `<= 3` 轮，未收敛强制升级人类拍板 |
| **3. 上下文腐烂 / Token 爆炸** | 每次开工让 Agent 通读几十篇设计文档和他人代码 | 统一只读紧凑的 `board/DIGEST.md`（目标 `< 150` 行）+ 发给本模块的 `OPEN` CR |
| **4. Mock 与真实契约漂移** | 单测全绿，真联调才发现 `Fake` 定义与真实头不一致 | `contracts/REGISTRY.yaml` 绑定真实头文件路径与 `static_assert` / `verify_cmd` |
| **5. 双边修改竞态** | 两个 Agent 同时编辑公共汇总文件导致冲突 | `board/<module>.yaml` **一模块一文件**（天然零冲突）；`DIGEST.md` 由 CI 单点自动生成，人类与模块 Agent 不手改 |
