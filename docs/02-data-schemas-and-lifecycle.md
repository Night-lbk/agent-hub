# 02｜数据 Schema 与工件生命周期

[返回总览](../README.md) · 上一篇：[01｜架构全景与协作协议](01-architecture-and-protocol.md) · 下一篇：[03｜Agent 角色分工与协作规则](03-agent-roles-and-collaboration-rules.md)

---

## 1. 设计约束：轻量 YAML 子集，零第三方依赖

为了确保任何环境（WSL、精简 CI 容器、Windows PowerShell、内网离线构建机）都能直接运行治理脚本，`agent-hub/scripts/_hub_parser.py` 使用 **Python 3 标准库**解析以下确定性 YAML 子集：
- 支持 `#` 注释、嵌套字典（2 空格缩进）、缩进列表（`- item`）、行内数组（`[a, b, c]`）、单/双引号字符串、布尔值（`true`/`false`）与整数。
- 支持 Markdown 顶部 `---` 包围的 YAML frontmatter。
- **避免使用**多行折行块（`|`/`>`）、锚点（`&`/`*`）与复杂嵌套行内对象，确保机器与人类阅读都极致清晰。

---

## 2. `OWNERSHIP.yaml`（硬边界唯一事实源）

| 字段路径 | 必填 | 类型 | 说明 |
|---|:---:|---|---|
| `version` | 是 | string | Schema 版本，固定 `"1"` |
| `project` | 是 | string | 项目名称 |
| `hub_root` | 是 | string | 仓库内 Hub 根目录相对路径（如 `agent_hub`） |
| `contract_paths` | 是 | string[] | 公共契约文件 glob 列表（改动触发双签告警） |
| `shared_paths` | 否 | string[] | 允许各模块协作修改的非源码公共路径（如 `agent_hub/rfc/**`） |
| `contract_architects` | 否 | string[] | 具备契约审批权的负责人列表 |
| `modules.<name>.agent_id` | 是 | string | 模块对应 Agent 标识（如 `transport-agent`） |
| `modules.<name>.owners` | 是 | string[] | 人类模块 Owner 列表 |
| `modules.<name>.write_paths` | 是 | string[] | 独占可写路径 glob（支持 `*` 与 `**`） |
| `modules.<name>.readonly_deps` | 否 | string[] | 声明依赖的其他模块名（供影响面分析） |
| `modules.<name>.board_file` | 是 | string | 模块专属状态卡路径（相对于 `hub_root`，如 `board/transport.yaml`） |
| `modules.<name>.approval_required` | 否 | bool | 跨模块改动是否必须经过该模块 Owner 审批（默认 `true`） |

**越界判定规则（`check_ownership.py`）：**
对于任意变更文件 `p`，模块 `M` 合法修改 `p` 的充要条件是满足以下任一：
1. `p` 匹配 `modules[M].write_paths`；
2. `p` 精确等于 `<hub_root>/<modules[M].board_file>`；
3. `p` 匹配 `<hub_root>/rfc/**`（且不得删除已定稿 CR）或 `shared_paths`；
4. 若 `p` 匹配 `contract_paths` → 允许提交但强制输出 **`[CONTRACT_APPROVAL_REQUIRED]`** 并列出受影响的下游模块（可在 `--strict` 下阻断无授权提交）；
5. 否则，若 `p` 匹配他人模块 `write_paths` 或其他未授权目录 → **直接判定违规（退出码 `1`）**，打印归属模块与“改发 CR”指引。

---

## 3. `contracts/REGISTRY.yaml`（单一契约源台账）

| 字段路径 | 必填 | 类型 | 说明 |
|---|:---:|---|---|
| `version` | 是 | string | Schema 版本，固定 `"1"` |
| `contracts.<id>.current_version` | 是 | string | 当前冻结 SemVer（如 `"1.2.0"`） |
| `contracts.<id>.owner` | 是 | string | 契约归属角色/模块 |
| `contracts.<id>.files` | 是 | string[] | 真实契约文件路径清单 |
| `contracts.<id>.consumers` | 是 | string[] | 下游消费模块名列表 |
| `contracts.<id>.verify_cmd` | 否 | string | ABI / 编译期断言校验命令（如 `cmake --build ...`） |
| `contracts.<id>.summary` | 否 | string | 一句话说明契约职责 |
| `contracts.<id>.updated_at` | 否 | string | 最近变更日期 `YYYY-MM-DD` |

---

## 4. `board/<module>.yaml`（模块状态卡）

每个模块**独占一个状态卡文件**，由该模块的 Agent 在收工前更新，天然消除多人并发冲突。

| 字段路径 | 必填 | 类型 | 说明 |
|---|:---:|---|---|
| `module` | 是 | string | 模块名（须与 `OWNERSHIP.yaml` 键一致） |
| `agent_id` | 是 | string | 负责 Agent ID |
| `branch` | 是 | string | 当前开发分支名 |
| `head_sha` | 是 | string | 最近验证通过的 commit SHA（短 SHA 即可） |
| `status` | 是 | enum | `ACTIVE` / `BLOCKED` / `READY_FOR_MERGE` / `IDLE` |
| `updated_at` | 是 | string | 最后更新时间 `YYYY-MM-DD` |
| `summary` | 否 | string | 一句话概括当前进度 |
| `provided_interfaces` | 否 | string[] | 本模块对外提供的核心接口/头文件 |
| `consumed_contracts` | 是 | map | `{ <contract_id>: "<adapted_semver>" }`，用于自动检测漂移 |
| `blockers` | 否 | string[] | 当前阻塞项（无则 `[]`） |
| `related_crs` | 否 | string[] | 关联 CR 编号列表（如 `[CR-0001, CR-0002]`） |
| `next_steps` | 否 | string[] | 下一步计划（建议 <= 3 条） |

---

## 5. `rfc/CR-XXXX-*.md`（跨模块变更请求与状态机）

### 5.1 YAML Frontmatter 必填字段

```yaml
---
id: CR-0001
title: "align kRuntimeMaxDevices with runtime-sdk (16 -> 20)"
status: OPEN              # DRAFT | OPEN | ACCEPTED | IMPLEMENTING | VERIFIED | RESOLVED | REJECTED | DEFERRED
priority: P0              # P0 | P1 | P2 | P3
from_module: transport
to_module: runtime
target_files:
  - src/runtime/include/runtime_device_abi.h
related_contract: runtime-abi
created_at: 2026-12-28
updated_at: 2026-12-28
resolution_commit: ""
---
```

### 5.2 正文 6 段标准结构
1. **背景与问题证据**：精确的文件路径、行号、真实头文件/单测复现输出。
2. **影响范围与风险等级**：不修会怎样（越界/崩溃/死锁/性能回退/契约失配）。
3. **最小建议 Diff**：可直接被对方 Agent 参考落地的最小补丁片段（**严禁夹带无关重构**）。
4. **验收标准与回归测试**：可机器执行的断言、单测名或编译检查命令。
5. **备选方案与取舍**（可选）：若有多个修法，说明为何推荐当前方案。
6. **处理记录与闭环回填**：由目标模块 Agent 填写采纳/拒绝理由、验证结果与 `resolution_commit`。

### 5.3 CR 完整生命周期状态机

```mermaid
stateDiagram-v2
    [*] --> DRAFT : "发起方 Agent 起草"
    DRAFT --> OPEN : "发起方提交并推送 PR"
    OPEN --> ACCEPTED : "目标模块 Owner/Agent 确认排期"
    OPEN --> REJECTED : "附技术理由拒绝"
    OPEN --> DEFERRED : "延后至后续迭代"
    ACCEPTED --> IMPLEMENTING : "目标模块 Agent 编码修复"
    IMPLEMENTING --> VERIFIED : "目标模块单测与门禁全绿"
    VERIFIED --> RESOLVED : "已合入目标分支并回填 commit SHA"
    DEFERRED --> OPEN : "重新激活"
    REJECTED --> [*]
    RESOLVED --> [*]
```

---

## 6. `decisions/ADR-XXXX-*.md`（轻量架构决策记录）

ADR 用于锁定**“已经被团队拍板、后续所有 Agent 不得擅自推翻”**的关键决定（如：单一契约源位置、线程模型、错误码归属、零越界原则）。

- **命名**：`decisions/ADR-0001-<slug>.md`（递增编号）。
- **状态枚举**：`PROPOSED` / `ACCEPTED` / `SUPERSEDED` / `DEPRECATED`。
- **核心约束**：任何 Agent 若认为某条 `ACCEPTED` ADR 已过时，**严禁在代码里暗自违反**，必须新建一条 `ADR-YYYY` 引用并声明 `supersedes: ADR-XXXX`，交由人类架构师拍板。
