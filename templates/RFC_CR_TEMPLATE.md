---
id: CR-0000
title: "short imperative summary of the cross-module change"
status: OPEN
priority: P1
from_module: module_a
to_module: module_b
target_files:
  - src/module_b/example.h
related_contract: ""
created_at: 2026-12-28
updated_at: 2026-12-28
resolution_commit: ""
---

# CR-0000｜跨模块变更请求标题

## 1. 背景与问题证据
- 精确文件路径与行号：
- 现象或失败日志：

## 2. 影响范围与风险等级
- 若不修复的影响：

## 3. 最小建议 Diff
```diff
--- a/src/module_b/example.h
+++ b/src/module_b/example.h
@@ -1,1 +1,1 @@
-old
+new
```

## 4. 验收标准与回归测试
- [ ] 单测 / 编译检查命令通过：

## 5. 备选方案与取舍（可选）
- 无

## 6. 处理记录与闭环回填（由目标模块 Agent 填写）
- 决策说明：
- 验证命令与结果：
- 解决提交（`resolution_commit`）：
