---
id: CR-0001
title: "add cursor and nextCursor fields to GET /v1/orders"
status: OPEN
priority: P1
from_module: frontend
to_module: backend
target_files:
  - packages/backend/src/routes/orders.ts
  - packages/contracts/openapi.yaml
related_contract: openapi-v1
created_at: 2026-12-28
updated_at: 2026-12-28
resolution_commit: ""
---

# CR-0001 | Add cursor pagination to GET /v1/orders

## 1. Context & Evidence
- The frontend orders table currently simulates cursor pagination locally via `packages/frontend/src/compat/ordersCursorShim.ts`.
- Page/offset queries duplicate rows when new orders arrive during scroll.

## 2. Impact & Risk
- **P1**: Incorrect list rendering under active order traffic.

## 3. Minimal Proposed Diff
```diff
-export interface OrdersResponse { items: Order[]; total: number; }
+export interface OrdersResponse { items: Order[]; nextCursor: string | null; }
```

## 4. Acceptance Criteria & Tests
- [ ] Contract test validates `nextCursor` on empty, partial, and full pages.
- [ ] Bump `openapi-v1` and notify `frontend` to remove `ordersCursorShim.ts`.

## 5. Alternatives Considered
- Offset pagination rejected due to duplicate/missing rows during concurrent inserts.

## 6. Resolution Log
