---
id: ADR-0001
title: "OpenAPI schema is the single source of truth for API types"
status: ACCEPTED
owners: ["@platform-lead", "@backend-team"]
affected_modules: ["frontend", "backend", "worker"]
supersedes: ""
created_at: 2026-12-28
updated_at: 2026-12-28
---

# ADR-0001 | OpenAPI schema is the single source of truth

## 1. Context
Frontend and backend agents previously hand-wrote duplicate request/response interfaces, causing silent field mismatches at integration time.

## 2. Options Considered
| Option | Pros | Cons |
|---|---|---|
| Hand-maintained per-package types | Fast initially | Frequent drift between agents |
| Single schema under `packages/contracts/` | Verified in CI, zero drift | Requires small contract PRs first |

## 3. Decision
- Chosen option: **Single schema under `packages/contracts/`**.
- Non-negotiable invariant: agents must not redefine API payload types inside `packages/frontend/` or `packages/backend/`.

## 4. Consequences
- Tracked by `openapi-v1` and `shared-ts-types` in `contracts/REGISTRY.yaml`.
