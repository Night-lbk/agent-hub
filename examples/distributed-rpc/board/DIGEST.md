# distributed-rpc-demo — Agent Hub DIGEST

> **自动生成文件，请勿手改。** 来源：`generate_digest.py`  
> **开工阅读顺序：** 本文件 → 发给本模块的 `OPEN/ACCEPTED` CR → 相关 `ACCEPTED` ADR。

## 1. 公共契约当前版本

| 契约 ID | 当前版本 | Owner | 下游消费者 | 核心文件 |
|---|---:|---|---|---|
| `rpc-core-contracts` | `1.2.0` | transport | protocol, scheduler, runtime | `src/transport/include/transport_contracts.h` |
| `runtime-abi` | `1.1.0` | transport | runtime, transport | `src/runtime/include/runtime_device_abi.h` |

## 2. 模块状态总览

| 模块 | 状态 | 分支 / SHA | 契约同步 | 阻塞项 |
|---|---|---|---|---|
| `protocol` | `ACTIVE` | `feat/protocol-engine` @ `e5f6a7b8` | **NEEDS_SYNC** (rpc-core-contracts:1.0.0->1.2.0) | 无 |
| `runtime` | `BLOCKED` | `feat/runtime-device-abi` @ `13579bdf` | **NEEDS_SYNC** (runtime-abi:1.0.0->1.1.0) | CR-0001: kRuntimeMaxDevices hardcoded to 16 instead of 20 |
| `scheduler` | `ACTIVE` | `feat/scheduler-demux` @ `c9d0e1f2` | OK | 无 |
| `transport` | `READY_FOR_MERGE` | `feat/transport-pool-v2` @ `a1b2c3d4` | OK | Waiting for runtime CR-0001 and protocol CR-0002 to remove compatibility shim |

## 3. 未关闭跨模块 CR

| CR | 优先级 | 状态 | 发起 → 目标 | 标题 | 文件 |
|---|---|---|---|---|---|
| `CR-0001` | **P0** | `OPEN` | `transport` → `runtime` | align kRuntimeMaxDevices with SDK header (16 -> 20) | `rfc/CR-0001-runtime-max-devices-20.md` |
| `CR-0002` | **P1** | `OPEN` | `transport` → `protocol` | propagate session_epoch and route ProtocolEngine::Send through TxGate | `rfc/CR-0002-protocol-session-epoch.md` |

## 4. 临时适配层跟踪（Temporary Shims）

| 归属模块 | 关联 CR | CR 状态 | 临时路径 / 动作 |
|---|---|---|---|
| `transport` | `CR-0002` | `OPEN` | `src/transport/compat/protocol_adapter.h` (WAIT_CR) |

## 5. 已生效架构决策（ADR）

- `ADR-0001` [`ACCEPTED`] enforce single contract header and zero cross-module agent edits (`decisions/ADR-0001-single-contract-header-and-no-intrusion.md`)
