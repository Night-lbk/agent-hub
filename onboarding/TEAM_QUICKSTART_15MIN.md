# 明天 15 分钟上手指南（可直接发给全体开发人员）

[返回总览](../README.md) · 配套演练：[20 分钟分组实战演练剧本](LIVE_WORKSHOP_DRILL.md)

---

## 0. 你只需要记住 1 句话

> **以后让 AI 改代码，只改自己模块的目录；发现别人模块要改，跑一条命令发 CR，不要让 AI 顺手改过去。**

---

## 1. 第一次接入（每人 2 分钟，只需执行一次）

假设仓库已经通过 `init_hub.py` 初始化了 `agent_hub/`：

```bash
# 1) 告诉 git 你负责哪个模块（例如 transport / protocol / scheduler / runtime）
git config agent.module <你的模块名>

# 2) （可选）启用本地防越界 pre-push 钩子
python3 agent_hub/scripts/hub.py init --target . --project <项目名> --modules transport,protocol,scheduler,runtime --install-hook --install-ide-rules --module-me <你的模块名>
# 注意：若仓库已有定制过的 OWNERSHIP.yaml，不要加 --force，只需手动复制 pre-push 钩子即可。

# 3) 一键体检
python3 agent_hub/scripts/hub.py doctor --hub agent_hub --repo .
```

---

## 2. 每天高频 5 条命令速查表

| 场景 | 复制即用命令 | 效果 |
|---|---|---|
| **① 早上开工看全局** | `python3 agent_hub/scripts/hub.py status --hub agent_hub --module <我>` | 一屏显示契约漂移、发给我的 Inbox CR、待清理 Shim |
| **② 发现别人模块要改** | `python3 agent_hub/scripts/hub.py cr new --hub agent_hub --from <我> --to <对方> --priority P1 --title "<摘要>" --files "<路径>"` | 自动生成无碰撞 CR 编号 + 更新看板 |
| **③ 消化别人发来的 CR** | `python3 agent_hub/scripts/hub.py cr transition --hub agent_hub --id <CR-ID> --status RESOLVED --commit <SHA> --note "<说明>"` | 严格按状态机闭环并写回处理记录 |
| **④ 收工更新我的状态** | `python3 agent_hub/scripts/hub.py board sync --hub agent_hub --module <我> --status ACTIVE` | 自动探测当前 Git 分支与 HEAD SHA 写回状态卡 |
| **⑤ 提交前防越界自检** | `python3 agent_hub/scripts/hub.py check --hub agent_hub --working-tree` | **无需先 commit**：立即检查工作区未提交/未追踪越界文件、删 CR 与漂移（也可换成 `--staged` 或 `--git-base origin/main`） |
| **⑥ 契约升版广播（架构师）** | `python3 agent_hub/scripts/hub.py contract bump --hub agent_hub --id <CID> --version <X.Y.Z>` | 校验 SemVer 递增、刷新 `DIGEST.md` 并列出全部 `NEEDS_SYNC` 下游模块 |
| **⑦ 沉淀不可逆决策** | `python3 agent_hub/scripts/hub.py adr new --hub agent_hub --title "<摘要>" --modules "a,b"` | 自动递增生成 `ADR-000N` 并收录进 `DIGEST.md` |

> **AI Agent / CI 机器消费模式：** `status`、`cr list`、`check`、`doctor` 均支持追加 `--json` 输出结构化 JSON。

> **给领导 / 会前汇报看全局：** 跑 `python3 agent_hub/scripts/hub.py dashboard --hub agent_hub`，直接双击打开 `agent_hub/board/DASHBOARD.html`（完全离线，无需服务器）。

---

## 3. 各 AI 工具怎么一句话用起来？

| 工具 | 接入方式 | 每天开场直接对 AI 说 |
|---|---|---|
| **Antigravity / Codex** | 自动读取根目录 `AGENTS.md` | “我负责 `<模块>`，先运行 `hub.py status --module <模块>` 看待办，然后开始做 XXX。” |
| **Cursor** | 自动加载 `.cursor/rules/agent-hub.mdc` | 同上 |
| **Claude Code** | 自动读取 `CLAUDE.md` | 同上 |
| **GitHub Copilot** | 自动读取 `.github/copilot-instructions.md` | 同上 |

---

## 4. 常见疑问 FAQ

1. **Q：对方模块还没修 CR，我今天就被卡死了怎么办？**
   - **A：** 别去改对方源码！在**自己模块**里写一个最小临时适配层，然后执行 `hub.py board sync --module <我> --add-shim <CR-ID>=<我的临时文件>`。等对方把 CR 标记为 `RESOLVED` 后，`check_hub_integrity.py` 会自动弹出 `[CLEANUP_DUE]` 提醒你拆掉临时代码，绝不会变成永久屎山。
2. **Q：紧急线上问题确实需要跨模块一起改怎么办？**
   - **A：** 本地可用 `git push --no-verify` 临时绕过 `pre-push`，但在 PR 上说明原因并请对方模块 Owner 点审批即可。
3. **Q：两个人同时跑 `DIGEST.md` 会冲突吗？**
   - **A：** v1.0 的 `DIGEST.md` 默认**不含时间戳**，确定性输出，极大降低冲突；真遇到冲突直接重新跑一次 `hub.py digest` 覆盖即可。
4. **Q：CR 编号会撞车吗？**
   - **A：** 不会。`hub.py cr new` 默认生成 `CR-<日期>-<发起模块>-<序号>`（如 `CR-20261229-transport-01`），且 CI 会拦截重复 ID。
