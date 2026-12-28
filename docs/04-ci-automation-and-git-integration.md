# 04｜CI 自动化与 Git 集成指南

[返回总览](../README.md) · 上一篇：[03｜Agent 角色分工与协作规则](03-agent-roles-and-collaboration-rules.md) · 下一篇：[05｜落地路线图与治理指标](05-adoption-roadmap-and-metrics.md)

---

## 1. 两种部署形态对比与选型

| 维度 | 模式 A：单仓内嵌 `agent_hub/`（**推荐起步**） | 模式 B：独立联邦 Hub 仓 |
|---|---|---|
| **适用场景** | 主要模块都在同一个 Git 仓内（如 `monorepo` 的 `transport`/`protocol`/`scheduler`/`runtime`） | 需要同时协调多个独立仓库（如 `repo-a` + `repo-b` + `repo-c`） |
| **优势** | 与代码**同分支、同 PR、零跨仓同步延迟**；Agent 开工只需一次 `git pull` | 跨仓单一事实源；独立权限控制，避免业务仓提交噪声 |
| **成本** | 极低（10 分钟落地） | 中（需配置跨仓 SHA 引用与 Webhook 同步） |
| **建议** | 团队先用模式 A 跑通；多仓耦合增强后将 `contracts/REGISTRY.yaml` 上移至联邦仓，各仓保留各自 `OWNERSHIP.yaml` | — |

---

## 2. GitCode / GitLab CI 集成示例（`.gitlab-ci.yml`）

```yaml
stages:
  - agent_hub_gate

agent_hub_integrity:
  stage: agent_hub_gate
  image: python:3.11-slim
  script:
    - python3 agent_hub/scripts/check_hub_integrity.py --hub agent_hub
    # 如需在发布分支把契约漂移升级为阻断，追加 --strict

agent_hub_ownership:
  stage: agent_hub_gate
  image: python:3.11-slim
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - git fetch origin "$CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
    # 约定分支命名 feat/<module>-... 或通过 PR 标签/变量传入 MODULE_NAME
    - MODULE="${MODULE_NAME:-$(echo "$CI_COMMIT_REF_NAME" | sed -n 's|^feat/\([a-zA-Z0-9_-]*\).*|\1|p')}"
    - |
      if [ -z "$MODULE" ]; then
        echo "Hint: set MODULE_NAME or use branch pattern feat/<module>-* to enforce ownership."
        exit 0
      fi
      python3 agent_hub/scripts/check_ownership.py \
        --hub agent_hub \
        --module "$MODULE" \
        --git-base "origin/$CI_MERGE_REQUEST_TARGET_BRANCH_NAME"
```

---

## 3. GitHub Actions 集成示例（`.github/workflows/agent-hub.yml`）

```yaml
name: Agent Hub Gate
on:
  pull_request:
    branches: [main, develop, develop]
  push:
    branches: [main, develop, develop]
    paths: ["agent_hub/**", "src/contracts/**"]

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - name: Check hub integrity
        run: python3 agent_hub/scripts/check_hub_integrity.py --hub agent_hub
      - name: Check module ownership (PR only)
        if: github.event_name == 'pull_request' && env.MODULE_NAME != ''
        env:
          MODULE_NAME: ${{ vars.MODULE_NAME }}
        run: |
          python3 agent_hub/scripts/check_ownership.py \
            --hub agent_hub \
            --module "$MODULE_NAME" \
            --git-base "origin/${{ github.base_ref }}"
      - name: Regenerate DIGEST.md preview
        run: python3 agent_hub/scripts/generate_digest.py --hub agent_hub --out /tmp/DIGEST.md
```

---

## 4. 本地 `pre-push` Hook（最先拦住 Agent 越界）

将以下内容保存为 `.git/hooks/pre-push`（赋予执行权限 `chmod +x`），每个开发者设置一次 `git config agent.module transport`：

```bash
#!/usr/bin/env bash
set -euo pipefail

MODULE="$(git config --get agent.module || true)"
if [ -z "$MODULE" ]; then
  exit 0
fi

BASE="${AGENT_HUB_BASE:-origin/main}"
if git rev-parse --verify "$BASE" >/dev/null 2>&1; then
  python3 agent_hub/scripts/check_ownership.py \
    --hub agent_hub \
    --module "$MODULE" \
    --git-base "$BASE"
fi
python3 agent_hub/scripts/check_hub_integrity.py --hub agent_hub
```

> **提示：** 当开发者临时帮他人修复应急 bug 并确实需要跨模块修改时，可通过 `git push --no-verify` 显式绕过本地 hook，但 CI 上仍会要求目标模块 Owner 审批。

---

## 5. 进阶：自动 Integrator Bot 事件流

当团队进入多模块高频协作阶段，可挂接一个极简 Webhook / 定时任务作为 Integrator Bot：

```mermaid
flowchart LR
    EV1["PR 合并至主干"] --> BOT["Integrator Bot"]
    EV2["CR 状态变为 OPEN/RESOLVED"] --> BOT
    EV3["契约头文件变动"] --> BOT
    BOT --> RUN1["重跑 check_hub_integrity.py"]
    RUN1 --> RUN2["重跑 generate_digest.py 更新 board/DIGEST.md"]
    RUN2 --> NOTI["通过 PR 评论 / 飞书 / 钉钉 / 企业微信通知受影响模块 Owner"]
```

- Bot **只有**写 `agent_hub/board/DIGEST.md` 和发评论通知的权限，**绝不直接修改任何业务代码或自动合入 PR**。
