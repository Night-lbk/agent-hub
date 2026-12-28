---
id: CR-0002
title: "propagate session_epoch and route ProtocolEngine::Send through TxGate"
status: OPEN
priority: P1
from_module: transport
to_module: protocol
target_files:
  - src/protocol/include/protocol_types.h
  - src/protocol/src/protocol_engine.cpp
related_contract: rpc-core-contracts
created_at: 2026-12-28
updated_at: 2026-12-28
resolution_commit: ""
---

# CR-0002｜透传 `session_epoch` 并收口 `ProtocolEngine::Send` 至 `TxGate`

## 1. 背景与问题证据
- 当前 `SessionId` 缺少 `session_epoch`，`transport` 侧暂时通过适配层 `protocol_adapter.h` 填入常量 `1U`。
- 同时 `ProtocolEngine::Send` 仍走旧锁路径，未直连 `TxGate` 快速提交接口。

## 2. 影响范围与风险等级
- **P1（契约漂移 + 热路径冗余锁）**：缺少 `session_epoch` 会削弱连接复用时的陈旧完成事件隔离能力；双路径增加维护成本。

## 3. 最小建议 Diff
- 在 `protocol_types.h` 的 `SessionId` 结构中透传 64-bit `session_epoch`。
- 在 `ProtocolEngine::Send` 接线 `TxGate` 预占/部分受理退额接口，完成后通知 `transport` 删除 `protocol_adapter.h`。

## 4. 验收标准与回归测试
- [ ] `protocol` 模块单测与集成测试通过。
- [ ] 更新 `agent_hub/board/protocol.yaml` 中 `consumed_contracts.rpc-core-contracts` 为 `"1.2.0"`。

## 5. 备选方案与取舍
- 过渡期保留 `protocol_adapter.h` 并在 `board/transport.yaml` 的 `temporary_shims` 跟踪。

## 6. 处理记录与闭环回填
- 决策说明：（待 `protocol-agent` 填写）
- 验证命令与结果：
- 解决提交（`resolution_commit`）：
