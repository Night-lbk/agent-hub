---
id: CR-0001
title: "align kRuntimeMaxDevices with SDK header (16 -> 20)"
status: OPEN
priority: P0
from_module: transport
to_module: runtime
target_files:
  - src/runtime/include/runtime_device_abi.h
related_contract: runtime-abi
created_at: 2026-12-28
updated_at: 2026-12-28
resolution_commit: ""
---

# CR-0001｜修正 `kRuntimeMaxDevices` 硬编码越界风险（16 → 20）

## 1. 背景与问题证据
- 目标文件：`src/runtime/include/runtime_device_abi.h`
- 证据：底层 SDK 头文件定义 **`RUNTIME_SDK_MAX_DEVICES = 20`**，而当前模块代码硬编码为 `16U`。

## 2. 影响范围与风险等级
- **P0（ABI 截断/越界风险）**：调用设备列表查询接口时输出结构体尺寸不匹配，可能导致越界访问或结果被静默截断。

## 3. 最小建议 Diff
```diff
-constexpr uint32_t kRuntimeMaxDevices = 16U;
+constexpr uint32_t kRuntimeMaxDevices = 20U; // Must match RUNTIME_SDK_MAX_DEVICES
```

## 4. 验收标准与回归测试
- [ ] 在 `test/runtime/` 中增加编译期 `static_assert(kRuntimeMaxDevices == RUNTIME_SDK_MAX_DEVICES)`。
- [ ] 更新 `agent_hub/board/runtime.yaml` 中 `consumed_contracts.runtime-abi` 为 `"1.1.0"`。

## 5. 备选方案与取舍
- 禁止手写魔数，应优先复用 SDK 宏定义。

## 6. 处理记录与闭环回填
- 决策说明：（待 `runtime-agent` 填写）
- 验证命令与结果：
- 解决提交（`resolution_commit`）：
