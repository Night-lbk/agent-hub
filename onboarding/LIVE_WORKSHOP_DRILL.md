# 20 分钟团队实战演练剧本（主持人版）

[返回总览](../README.md) · 学员速查：[15 分钟上手指南](TEAM_QUICKSTART_15MIN.md)

---

## 议程总览（共 20 分钟）

| 时间 | 环节 | 形式 | 目标 |
|---|---|---|---|
| **0–3 分钟** | 痛点共鸣与 1 张图讲清原理 | 投屏 `README.zh-CN.md` | 达成共识：“用 CR 替代越界改码，用契约防漂移，用 `handoff` 替代人肉传话” |
| **3–5 分钟** | **30 秒全自动现场演示** | 终端跑 `python3 -B scripts/hub.py demo --open` | 让团队亲眼看到越界拦截 → 发 CR → shim → 闭环提示清理 → 自动打开 `DASHBOARD.html` |
| **5–15 分钟** | **5 关分组实战演练** | 两人一组（扮演模块 A / 模块 B） | 每个人亲手敲完核心命令并体验 `handoff` 三区任务单 |
| **15–20 分钟** | 拍板试点范围与启动 | 全员确认 | 确定首批 `OWNERSHIP.yaml` 归属与前 2 张真实 CR |

---

## 投屏演示命令（开会前 1 分钟测试一次）

```bash
# WSL / macOS / Linux
python3 -B scripts/hub.py demo --open

# Windows PowerShell / CMD
.\agent-hub.cmd demo --open
```
自动兼容 WSL / Windows / macOS / Linux，跑完即自动弹出浏览器展示 KPI、模块漂移、CR 三栏看板与 `CLEANUP_DUE` 提醒！

---

## 5 关分组演练任务卡（发给参会者照做）

### 第 1 关：看懂全局态势与交接单（2 分钟）
- 执行：`python3 -B scripts/hub.py status --hub examples/modular-service --module gateway`
- 再试：`python3 -B scripts/hub.py handoff --hub examples/modular-service --module gateway --lang zh`
- 验收口令：能说出 **哪两个模块存在 `NEEDS_SYNC`**（`inventory`、`billing`）、**P0 CR 是哪一张**（`CR-0001`），以及 `handoff` 的顶部/中部/底部三区分别是什么。

### 第 2 关：体验越界拦截（2 分钟）
- 执行：`python3 -B scripts/hub.py check --hub examples/modular-service --module gateway --files src/inventory/service.py`
- 验收口令：看到 `[VIOLATION]`、归属模块 `inventory` 以及退出码 `1`。

### 第 3 关：用自己的 AI 演练“只读不越界”（3 分钟）
- 在你的 AI 工具里打开 `examples/modular-service/`，输入：
  > “你是 `gateway-agent`，请先读 `DIGEST.md` 和 `CR-0001`，告诉我你下一步最该推进的 2 件事，以及哪些文件你不能直接改。”
- 验收口令：AI 准确回答不能直接改 `src/orders/`、`src/inventory/`、`src/billing/`。

### 第 4 关：在临时目录走一遍发 CR → 闭环 → 检查（2 分钟）
- 在任意临时克隆里分别试跑 `hub.py cr new`、`hub.py check --working-tree`、`hub.py cr transition --status RESOLVED --commit abc12345 --note "unit tests passed"` 与 `hub.py board sync --remove-blocker <CR-ID>`（支持逗号分隔批量移除）。
- 验收口令：尝试不传 `--commit` 直接标 `RESOLVED`，确认被脚本拦截提示必填。

### 第 5 关：拍板试运行边界（1 分钟）
会后立即确认并记录 3 件事：
1. 谁负责提交本仓库第一个 `agent_hub/` 初始化 PR（合入主干或 `develop`）。
2. `OWNERSHIP.yaml` 里 `gateway` / `orders` / `inventory` / `billing` 各自的人类 Owner。
3. 本周首批用 CR 机制流转的 2 张真实任务单（建议直接使用 `CR-0001` 和 `CR-0002`）。
