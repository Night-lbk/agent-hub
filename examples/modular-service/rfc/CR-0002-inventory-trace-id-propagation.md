---
id: CR-0002
title: "propagate trace_id and idempotency key in InventoryService::Reserve"
status: OPEN
priority: P1
from_module: gateway
to_module: inventory
target_files:
  - src/inventory/service.py
related_contract: service-api-contract
created_at: 2026-12-29
updated_at: 2026-12-29
resolution_commit: ""
---

# CR-0002｜透传 `trace_id` 并支持 `InventoryService::Reserve` 幂等重试键

## 1. 背景与问题证据
- 当前 `InventoryService::Reserve` 缺少 `trace_id` 与 `idempotency_key` 参数，`gateway` 侧暂时通过兼容层 `src/gateway/compat/inventory_adapter.py` 注入默认值。

## 2. 影响范围与风险等级
- **P1（契约漂移 + 可观测性缺失）**：缺少 `trace_id` 会中断全链路日志串联；缺少幂等键会在请求重试时引发重复扣减风险。

## 3. 最小建议 Diff
- 在 `src/inventory/service.py` 的 `Reserve` 方法签名中接收 `trace_id` 与 `idempotency_key`。
- 完成单测与契约校验后通知 `gateway` 移除临时兼容层 `inventory_adapter.py`。

## 4. 验收标准与回归测试
- [ ] `inventory` 模块单元测试与契约合规测试通过。
- [ ] 更新 `agent_hub/board/inventory.yaml` 中 `consumed_contracts.service-api-contract` 为 `"1.2.0"`。

## 5. 备选方案与取舍
- 过渡期保留 `inventory_adapter.py` 并在 `board/gateway.yaml` 的 `temporary_shims` 跟踪。

## 6. 处理记录与闭环回填
- 决策说明：（待 `inventory-agent` 填写）
- 验证命令与结果：
- 解决提交（`resolution_commit`）：
