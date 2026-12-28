# fullstack-webapp-demo — Agent Hub DIGEST

> **Auto-generated — do not edit by hand.** Source: `generate_digest.py`  
> **Startup read order:** This file -> `OPEN/ACCEPTED` CRs targeting your module -> relevant `ACCEPTED` ADRs.

## 1. Shared Contracts

| Contract ID | Version | Owner | Consumers | Files |
|---|---:|---|---|---|
| `openapi-v1` | `1.3.0` | backend | frontend, backend | `packages/contracts/openapi.yaml` |
| `shared-ts-types` | `1.2.0` | platform | frontend, backend, worker | `packages/contracts/types.ts` |

## 2. Module Status

| Module | Status | Branch / SHA | Contract Sync | Blockers |
|---|---|---|---|---|
| `backend` | `READY_FOR_MERGE` | `feat/checkout-idempotency` @ `9b1d7e20` | OK | CR-0002: worker retries can double-charge without idempotency key |
| `frontend` | `ACTIVE` | `feat/orders-infinite-scroll` @ `4f2a9c11` | **NEEDS_SYNC** (openapi-v1:1.2.0->1.3.0) | Waiting for backend CR-0001 cursor pagination field |
| `worker` | `BLOCKED` | `fix/payment-retry-queue` @ `77a3c8d2` | **NEEDS_SYNC** (shared-ts-types:1.1.0->1.2.0) | CR-0002 P0 idempotency check pending |

## 3. Open Cross-Module CRs

| CR | Priority | Status | From -> To | Title | File |
|---|---|---|---|---|---|
| `CR-0002` | **P0** | `OPEN` | `backend` -> `worker` | enforce idempotencyKey deduplication in PaymentJobConsumer | `rfc/CR-0002-worker-idempotency-key.md` |
| `CR-0001` | **P1** | `OPEN` | `frontend` -> `backend` | add cursor and nextCursor fields to GET /v1/orders | `rfc/CR-0001-orders-cursor-pagination.md` |

## 4. Temporary Shims

| Module | Linked CR | CR Status | Path / Action |
|---|---|---|---|
| `frontend` | `CR-0001` | `OPEN` | `packages/frontend/src/compat/ordersCursorShim.ts` (WAIT_CR) |

## 5. Architecture Decision Records (ADR)

- `ADR-0001` [`ACCEPTED`] OpenAPI schema is the single source of truth for API types (`decisions/ADR-0001-openapi-single-source-of-truth.md`)
