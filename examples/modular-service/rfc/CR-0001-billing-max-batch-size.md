---
id: CR-0001
title: "align MAX_BATCH_SIZE with event-schema (50 -> 100)"
status: OPEN
priority: P0
from_module: orders
to_module: billing
target_files:
  - src/billing/batch_config.py
related_contract: event-schema
created_at: 2026-12-29
updated_at: 2026-12-29
resolution_commit: ""
---

# CR-0001｜对齐 `MAX_BATCH_SIZE` 批处理上限（50 → 100）

## 1. 背景与问题证据
- 目标文件：`src/billing/batch_config.py`
- 证据：共享契约 `src/contracts/order_events.json` 定义 **`MAX_BATCH_SIZE = 100`**，而 `billing` 模块仍硬编码为 `50`。

## 2. 影响范围与风险等级
- **P0（数据截断 / 结算丢失风险）**：批处理消费超过 50 条事件时可能出现静默截断或重试堆积。

## 3. 最小建议 Diff
```diff
-MAX_BATCH_SIZE = 50
+MAX_BATCH_SIZE = 100  # Must match event-schema MAX_BATCH_SIZE
```

## 4. 验收标准与回归测试
- [ ] 在 `test/billing/` 中增加针对 `src/contracts/order_events.json` 的 Schema 校验测试。
- [ ] 更新 `agent_hub/board/billing.yaml` 中 `consumed_contracts.event-schema` 为 `"1.1.0"`。

## 5. 备选方案与取舍
- 禁止在模块内复制魔数，应直接从共享契约配置读取。

## 6. 处理记录与闭环回填
- 决策说明：（待 `billing-agent` 填写）
- 验证命令与结果：
- 解决提交（`resolution_commit`）：
