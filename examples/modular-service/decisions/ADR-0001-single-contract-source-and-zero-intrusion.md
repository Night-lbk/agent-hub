---
id: ADR-0001
title: "enforce single contract source and zero cross-module agent edits"
status: ACCEPTED
owners: ["@platform-architect", "@gateway-owner"]
affected_modules: ["gateway", "orders", "inventory", "billing"]
supersedes: ""
created_at: 2026-12-29
updated_at: 2026-12-29
---

# ADR-0001｜强制单一契约源与零越界 Agent 修改

## 1. 背景与需要拍板的问题
多模块并行使用 AI Agent 开发期间，容易出现跨模块顺手改码（导致 PR 冲突与归属混乱）以及各自维护契约副本导致常量不一致的问题。

## 2. 备选方案对比
| 方案 | 优点 | 缺点 |
|---|---|---|
| A：允许 Agent 为联调直接改其他模块源码 | 单次联调看似快 | 合入冲突爆炸、契约静默分叉、归属混乱 |
| B：硬边界 + 单一契约源 + 异步 CR 协作 | 职责清晰、零越界、PR 小而独立、可自动 CI 拦截 | 首次需建立 `agent_hub/` 并习惯发 CR |

## 3. 最终决定
- 选定 **方案 B**。
- **不可违反的不变量**：
  1. 每个模块的 Agent 只能编辑 `OWNERSHIP.yaml` 声明的 `write_paths` 和自己的 `board/<module>.yaml`。
  2. 跨模块接口类型与共享 Schema 仅允许在 `src/contracts/` 单点定义。

## 4. 后果与后续动作
- 关联契约：`service-api-contract`（`1.2.0`）、`event-schema`（`1.1.0`）。
- 首批试点 CR：`CR-0001`（`orders -> billing`）、`CR-0002`（`gateway -> inventory`）。
