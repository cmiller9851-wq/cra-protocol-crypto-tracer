# Backend unification plan

Status: accepted December 26, 2026; migration started December 26, 2026 on
owner direction. Steps 2–3 (compatibility map, read-only contract checks)
are in `docs/COMPATIBILITY_MAP.md`, `docs/compatibility-map.json`, and
`scripts/contract_check.py`. Step 4 (read-only Atlas adapter routes under
`/api/tracer`) is implemented on Atlas separately. No rebuild, no client
rebind, no data move, old hosts unchanged.

Checked December 26, 2026 against repository `main` at `603cdbfa7b81ca5dbf4fdfd68b5cd08b89ebd766` and the live hosts named below. This document is a map and a later sequence. It does not change a running service.

## What stays

The existing Apple app stays. It is the Capacitor app in `mobile/`, app id `solutions.quickprompt.app`. The shell is bundled in `mobile/www`. `capacitor.config.ts` sets no `server.url`, so the app does not load `https://quickprompt.solutions` as its UI. Deep links on that host map onto the in-app hash router. Store release remains gated. The repository association file still uses the placeholder `TEAMID.solutions.quickprompt.app`. On this check, `https://quickprompt.solutions/.well-known/apple-app-site-association` returned HTTP 404. Those facts are recorded here. They are not repaired in this stage.

The separate tracer iOS client in `cmiller9851-wq/cra-protocol-crypto-tracer` also stays. Its bundle id is `solutions.quickprompt.cratracer`. It is a different app from the QuickPrompt Capacitor app.

The existing Grok integration stays. Atlas advertises xAI as a bring-your-own-key provider: `https://api.x.ai/v1`, model hint `grok-4`. The live assistant config on December 26, 2026 returned that provider, and `service_provider_configured` was false. Provider keys are accepted per request, are not stored, and are refused unless the origin is allowlisted. The site Content Security Policy already allows `https://api.x.ai`. This plan does not replace Grok, store a service key, or add a new model route.

## Current backends

| Surface | Host or location | Role observed | This stage |
| --- | --- | --- | --- |
| Site Worker | `https://quickprompt.solutions` | Public pages, policies, and the browser shell. Social pages call Atlas. | Leave running |
| Atlas Worker | `https://api.quickprompt.solutions` | Identity, social, seal and verify, assistant, catalog, governance. Live `/health` returned `ok: true`. | Leave running. Later public API home. |
| Supreme Worker | `supreme/worker.js` in this repository | Second runtime. Repository notes say a mission proceeds only when both runtimes sign. A public hostname was not confirmed in this check. | Leave as it is |
| Stripe webhook Worker | `workers/stripe-webhook/worker.js` | Narrow signed webhook receiver. | Leave running |
| Tracer API | `https://tracer-api.quickprompt.solutions` | Public Bitcoin and Ethereum tracing. On this check, `/health` and `/api/v1/health` returned HTTP 500 with `Internal error`. | Leave running. Do not fold it into Atlas yet. |
| Tracer Flask app | `cra-protocol-crypto-tracer` | Local and development API used by the tracer mobile client. | Leave as it is |

Atlas health also reported `stripe_connect_split_enabled: false`. Creator payout routing stays closed. This plan does not open it.

## Later target

When a later approval authorizes implementation, the public platform API stays `https://api.quickprompt.solutions`. The site stays the page and deep-link host. The Apple app keeps its current bundle id, bundled shell, and deep-link host. Grok stays the existing xAI bring-your-own-key lane.

Unification means one documented front door and one identity session for platform features. It does not mean rewriting the Apple app, replacing Grok, or moving tracer data in the first implementation step.

Tracer stays a bounded service behind its current host until a compatibility route is approved. Supreme stays the second signing runtime. The Stripe webhook stays a narrow receiver and does not become the creator-payout path. A licensed bank or payment provider remains the party that holds and moves money. QuickPrompt stays software.

## Sequence, not started

1. Freeze. Keep the Apple app, the Grok lane, and every current host unchanged.
2. Write the compatibility map. For each client, record the host, path, auth, and response it uses today. Include the Capacitor app, the site, Atlas, Supreme, the webhook receiver, and the tracer API.
3. Add read-only contract checks. Compare live responses with that map. A mismatch is recorded. It is not auto-corrected.
4. After a separate approval, add adapter routes on Atlas that forward to the current service. The old host keeps answering until the adapter matches.
5. After a separate approval, point one client at the adapter. The Apple app and the Grok lane are not the first client.
6. Migrate stored data only after the adapter and the old host return the same records for the agreed checks.
7. Retire a duplicate route only after the old host has been unused for the agreed checks and rollback is proven.

Steps 4 through 7 are not authorized by this document.

## Out of scope now

- Rebuilding the Apple app or generating a new native project
- Changing the Grok provider, model hint, key handling, or allowlist
- Deploying a Worker
- Moving D1, KV, or tracer records
- Changing prices, payment links, or subscriptions
- Opening Creator Pay routing
- Setting `CREATOR_PAY_READY`, `CREATOR_PAY_LEGAL_READY`, or `RELEASE_READY` to true

## Acceptance

The owner accepted this map on December 26, 2026. The Apple app stays, the Grok integration stays, Atlas remains the later public API home, and no rebuild or migration starts yet.

That acceptance does not authorize step 2 or any later step. An adapter, a data move, a deploy, and any change to the Apple app or the Grok integration each need a separate approval.

## Later decision

On December 26, 2026 the owner decided: keep the existing Apple app and the existing Grok integration, and unify later through the existing `POST /api/gateway/listen` route. This remains staged only.

## Stage 0 — read-only locate and verify

Checked December 26, 2026. No secret values were read. No files were changed on a device or in production.

| Item | Result |
| --- | --- |
| Live `GET /api/gateway/status` | HTTP 200. `configured: false`. Endpoint named as `POST /api/gateway/listen`. |
| Live `POST /api/gateway/listen` with an empty body | HTTP 503 `NOT_CONFIGURED`. The response names `GATEWAY_HMAC_SECRET`, `STRIPE_SECRET_KEY`, and pinned `STRIPE_ACCOUNT_ID`. |
| Live `GET /api/gateway/listen` | HTTP 404. |
| Live `/health` | `gateway_configured: false`. |
| Public `atlas/worker.js` on quickprompt-solutions `main` `603cdbf` | No `/api/gateway/listen` handler in that file. The wiring note is `docs/production/2026-12-19/secure-gateway-atlas-wiring-2026-12-19.md`. |
| `client_sign.py` | Named in that wiring note as `secure-gateway-2026-12-19/client_sign.py`. The file was not in the searched repository trees or GitHub code search. |
| Sovereign/Apex binding | No gateway-binding implementation found. `apex_gcu_wormhole_v4.py` fingerprints root JSON manifests and reports `APEX_NODE` and `WORMHOLE_KEY` by name and presence only. It performs no upload, settlement, or external call. |
| Ledger database and the mentioned Python scripts | `CRA-SCT-Ledger` tree `1427060` contains markdown, JSON, and these Python files: `quantum_collossus.py`, `visualizer.py`, `scripts/validate_repo.py`, and `tests/test_validate_repo.py`. No ledger `.db` or `.sqlite` file was in that tree. |
| `prod-grok-backend.json` | Named in the December 19 corpus note. No file with that name was found in the searched repositories. |
| Expo scaffolding | `mobile/app.json` and `mobile/eas.json` exist in the tracer repository. No `.ipa`, `.apk`, or `.aab` production build was in that workspace. Store submission is still blocked on credentials. |
| On-device files | Not available in this environment. |

## Blockers still open

- On-device files
- `prod-grok-backend.json`
- Gateway secrets, by name only: `GATEWAY_HMAC_SECRET`, `STRIPE_SECRET_KEY`, `STRIPE_ACCOUNT_ID`
- Payout versus collection decision

Stage 0 does not configure the gateway, enter a secret, rebuild an app, or migrate data.

## Unified backend v1 directive

On December 26, 2026 the owner issued `QPS_UNIFIED_BACKEND_V1` with `CURRENT_STATE: STAGED_PLAN` and `PRODUCTION_MIGRATION: NOT_AUTHORIZED`. Discovery, Apple and Grok verification, and the current API map are recorded in `docs/UNIFIED_BACKEND_V1_STAGE.md`. Steps that would back up, adapt, migrate, rebind clients, or cut over were not started.
