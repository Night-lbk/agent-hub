# 15 分钟团队上手指南（可直接发给全体开发人员）

[返回总览](../README.md) · 配套演练：[20 分钟分组实战演练剧本](LIVE_WORKSHOP_DRILL.md)

---

## 0. 你只需要记住 1 句话

> **以后让 AI 改代码，只改自己模块的目录；切窗口开工先拉 `hub.py handoff`；发现别人模块要改，跑一条命令发 CR，不要让 AI 顺手改过去。**

---

## 1. 第一次接入（每人 2 分钟，只需执行一次）

假设仓库已经初始化了 `agent_hub/`（在仓库任意子目录执行 `hub.py` 都会自动向上发现 `agent_hub/`，无需手动传 `--hub`）：

```bash
# 1) 告诉 git 你负责哪个模块（例如 gateway / orders / inventory / billing）
git config agent.module <你的模块名>

# 2) （首次初始化仓库时由负责人执行一次，不要在已有定制 OWNERSHIP.yaml 的仓盲目重跑）
#    --install-ide-rules 会自动安装 .agents/skills/agent-hub/ 与 .claude/skills/agent-hub/
#    若只想补充安装 Skill，单独传 --install-skill
python3 -B /path/to/agent-hub/scripts/hub.py init --interactive

# 3) 一键体检
python3 -B agent_hub/scripts/hub.py doctor
```

---

## 2. 每天高频命令速查表

| 场景 | 复制即用命令 | 效果 |
|---|---|---|
| **① 开工看全局** | `python3 -B agent_hub/scripts/hub.py status --module <我>` | 一屏显示契约漂移、发给我的 Inbox CR、待清理 Shim |
| **② 切窗口拉交接单** | `python3 -B agent_hub/scripts/hub.py handoff --module <我> --lang zh` | 输出三区任务单（Checklist / 上游备注 / 安全收尾命令），无待办时返回 `UP_TO_DATE` |
| **③ 发现别人模块要改** | `python3 -B agent_hub/scripts/hub.py cr new --from <我> --to <对方> --priority P1 --title "<摘要>" --files "<路径>"` | 自动生成无碰撞 CR 编号 + 更新看板 |
| **④ 消化别人发来的 CR** | `python3 -B agent_hub/scripts/hub.py cr transition --id <CR-ID> --status RESOLVED --commit <SHA> --note "<测试结果>"` | 严格按状态机闭环并写回处理记录（`--note` 请写清验证结论，避免触发 `[NO_RESOLUTION_NOTE]`） |
| **⑤ 收工更新状态 / 清阻塞** | `python3 -B agent_hub/scripts/hub.py board sync --module <我> --status ACTIVE [--remove-blocker <CR-ID>] [--remove-shim <CR-ID>]` | 自动探测当前 Git 分支与 HEAD SHA；`--remove-blocker` 支持重复或逗号分隔精确移除 |
| **⑥ 提交前防越界自检** | `python3 -B agent_hub/scripts/hub.py check --working-tree` | **无需先 commit**：立即检查工作区未提交/未追踪越界文件、删 CR 与漂移（提交后再跑 `--git-base auto`） |
| **⑦ 运行验证与 PR 简报** | `python3 -B agent_hub/scripts/hub.py verify --module <我>` / `pr-brief --module <我> --target-branch <基线>` | 执行配置验证并核验目标基线分支、拆单建议与堆叠待剥离提交 |
| **⑧ 契约升版广播（架构师）** | `python3 -B agent_hub/scripts/hub.py contract bump --id <CID> --version <X.Y.Z>` | 校验严格 ASCII SemVer 递增、刷新 `DIGEST.md`、提示 `linked_docs` 与 `NEEDS_SYNC` 下游 |
| **⑨ 沉淀 / 替代架构决策** | `python3 -B agent_hub/scripts/hub.py adr new --title "<摘要>" --modules "a,b" [--status ACCEPTED --supersedes <OLD>]` | 自动递增生成 ADR（拦截重复 ID），`--supersedes` 自动置旧 ADR 为 `SUPERSEDED` |

> **AI Agent / CI 机器消费模式：** `status`、`handoff`、`cr list`、`check`、`doctor`、`verify`、`upstream check` 均支持追加 `--json` 输出结构化 JSON。

> **给领导 / 会前汇报看全局：** 跑 `python3 -B agent_hub/scripts/hub.py dashboard --open`（自动兼容 WSL / Windows / macOS / Linux 弹出浏览器打开交互式离线看板）。

---

## 3. 各 AI 工具怎么一句话用起来？

| 工具 | 接入方式 | 每天开场直接对 AI 说 |
|---|---|---|
| **Antigravity / Codex** | 自动读取根目录 `AGENTS.md` + `.agents/skills/agent-hub/SKILL.md` | “我负责 `<模块>`，先运行 `hub.py handoff --module <模块>`（或 `status`）看交接与待办，然后开始做 XXX。” |
| **Cursor** | 自动加载 `.cursor/rules/agent-hub.mdc` | 同上 |
| **Claude Code** | 自动读取 `CLAUDE.md` + `.claude/skills/agent-hub/SKILL.md` | 同上 |
| **GitHub Copilot** | 自动读取 `.github/copilot-instructions.md` | 同上 |

---

## 4. 常见疑问 FAQ

1. **Q：对方模块还没修 CR，我今天就被卡死了怎么办？**
   - **A：** 别去改对方源码！在**自己模块**里写一个最小临时适配层，然后执行 `hub.py board sync --module <我> --add-shim <CR-ID>=<我的临时文件>`。等对方把 CR 标记为 `RESOLVED` 后，`check_hub_integrity.py` 会自动弹出 `[CLEANUP_DUE]` 提醒你拆掉临时代码，绝不会变成永久债务。
2. **Q：紧急线上问题确实需要跨模块一起改怎么办？**
   - **A：** 本地可用 `git push --no-verify` 临时绕过 `pre-push`，但在 PR 上说明原因并请对方模块 Owner 点审批即可。
3. **Q：两个人同时跑 `DIGEST.md` 会冲突吗？**
   - **A：** `DIGEST.md` 默认**不含时间戳**，字节级确定性输出，极大降低冲突；真遇到冲突直接重新跑一次 `hub.py digest` 覆盖即可。
4. **Q：CR / ADR 编号会撞车吗？**
   - **A：** 不会。`hub.py cr new` 默认生成 `CR-<日期>-<发起模块>-<序号>`（如 `CR-20261229-gateway-01`），且 CI / `adr new` 均会硬拦截重复 ID。
5. **Q：还没 commit 就跑 `hub.py check --git-base auto`，为什么没报我改错的文件？**
   - **A：** `--git-base` 检查的是已提交差异。若此时存在未提交改动且已提交变更数为 0，工具会自动打印 `[UNCOMMITTED_CHANGES_NOT_CHECKED]`；提交前请改跑 `hub.py check --working-tree`。
