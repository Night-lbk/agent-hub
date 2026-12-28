---
id: CR-0002
title: "enforce idempotencyKey deduplication in PaymentJobConsumer"
status: OPEN
priority: P0
from_module: backend
to_module: worker
target_files:
  - packages/worker/src/consumers/payment.ts
related_contract: shared-ts-types
created_at: 2026-12-28
updated_at: 2026-12-28
resolution_commit: ""
---

# CR-0002 | Enforce idempotencyKey deduplication in PaymentJobConsumer

## 1. Context & Evidence
- `shared-ts-types` v1.2.0 added `idempotencyKey: string` to `PaymentJobPayload`.
- The worker is still on `1.1.0` and processes duplicate queue deliveries after network timeouts.

## 2. Impact & Risk
- **P0**: Risk of duplicate payment charges during retry storms.

## 3. Minimal Proposed Diff
- Check `idempotencyKey` in Redis/DB unique constraint before invoking the payment gateway.

## 4. Acceptance Criteria & Tests
- [ ] Replaying the same `PaymentJobPayload` twice triggers exactly one charge.
- [ ] Update `board/worker.yaml` `consumed_contracts.shared-ts-types` to `"1.2.0"`.

## 5. Alternatives Considered
- Client-only deduplication is insufficient under at-least-once queue delivery.

## 6. Resolution Log
