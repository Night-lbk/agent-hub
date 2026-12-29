# modular-service-demo — Agent Hub DIGEST

> **自动生成文件，请勿手改。** 来源：`generate_digest.py` · 目标基线: `main`
> **开工阅读顺序：** 本文件 → 发给本模块的 `OPEN/ACCEPTED` CR → 相关 `ACCEPTED` ADR。

## 1. 公共契约当前版本

| 契约 ID | 当前版本 | Owner | 下游消费者 | 核心文件 |
|---|---:|---|---|---|
| `event-schema` | `1.1.0` | orders | inventory, billing | `src/contracts/order_events.json` |
| `service-api-contract` | `1.2.0` | gateway | orders, inventory, billing | `src/contracts/service_api.yaml` |

## 2. 模块状态总览

| 模块 | 状态 | 分支 / SHA | 契约同步 | 阻塞项 |
|---|---|---|---|---|
| `billing` | `BLOCKED` | `feat/billing-settlement` @ `13579bdf` | **NEEDS_SYNC** (event-schema:1.0.0->1.1.0) | CR-0001: MAX_BATCH_SIZE hardcoded to 50 instead of 100 |
| `gateway` | `READY_FOR_MERGE` | `feat/gateway-routing-v2` @ `a1b2c3d4` | OK | Waiting for billing CR-0001 and inventory CR-0002 to remove compatibility shim |
| `inventory` | `ACTIVE` | `feat/inventory-reserve` @ `e5f6a7b8` | **NEEDS_SYNC** (service-api-contract:1.0.0->1.2.0) | 无 |
| `orders` | `ACTIVE` | `feat/orders-batch-events` @ `c9d0e1f2` | OK | 无 |

## 3. 未关闭跨模块 CR

| CR | 优先级 | 状态 | 发起 → 目标 | 标题 | 文件 |
|---|---|---|---|---|---|
| `CR-0001` | **P0** | `OPEN` | `orders` → `billing` | align MAX_BATCH_SIZE with event-schema (50 -> 100) | `rfc/CR-0001-billing-max-batch-size.md` |
| `CR-0002` | **P1** | `OPEN` | `gateway` → `inventory` | propagate trace_id and idempotency key in InventoryService::Reserve | `rfc/CR-0002-inventory-trace-id-propagation.md` |

## 4. 临时适配层跟踪（Temporary Shims）

| 归属模块 | 关联 CR | CR 状态 | 临时路径 / 动作 |
|---|---|---|---|
| `gateway` | `CR-0002` | `OPEN` | `src/gateway/compat/inventory_adapter.py` (WAIT_CR) |

## 5. 已生效架构决策（ADR）

- `ADR-0001` [`ACCEPTED`] enforce single contract source and zero cross-module agent edits (`decisions/ADR-0001-single-contract-source-and-zero-intrusion.md`)
