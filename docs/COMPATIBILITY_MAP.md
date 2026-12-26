# Compatibility map — backend unification migration

Started December 26, 2026 on owner direction. Steps 2–3 of
`docs/BACKEND_UNIFICATION_PLAN.md`: compatibility map and read-only contract
checks. Step 4 (Atlas adapter routes) is implemented separately on Atlas.
No client is rebound, no data is moved, the Apple app is not rebuilt, and
the Grok bring-your-own-key lane is unchanged. Old hosts keep answering;
rollback is removing the adapter routes and redeploying the prior Atlas
Worker, with the tracer host untouched throughout.

Machine-readable map: `docs/compatibility-map.json`.
Read-only checker: `python3 scripts/contract_check.py` (GET only; a mismatch
is recorded, never auto-corrected).

## Clients today

| Client | Host / path today | Auth today | Migration state |
| --- | --- | --- | --- |
| Capacitor Apple app `solutions.quickprompt.app` | Bundled shell, no `server.url`; deep links on `https://quickprompt.solutions` | Atlas session when social pages call Atlas | Unchanged. Association file still HTTP 404, `TEAMID` placeholder. |
| Site Worker | `https://quickprompt.solutions` | Public pages; Atlas session for social calls | Unchanged page/deep-link host. Root HTTP 200 Dec 26, 2026. |
| Atlas Worker | `https://api.quickprompt.solutions` | `X-QP-Session`; gated admin/investor/approval headers | Later public API home. `/health` 200, `gateway_configured: false`. |
| Grok lane | `https://api.x.ai/v1`, model hint `grok-4`, via Atlas assistant config | Signed-in + BYOK per request, never stored | Unchanged. `service_provider_configured: false`. |
| Secure gateway | `POST /api/gateway/listen`, `GET /api/gateway/status` on Atlas | HMAC-SHA256 `x-qps-signature`, 300s replay window | Fail-closed, `configured: false`. Secret names only; no value entered. |
| Supreme Worker | `https://quickprompt.solutions/supreme/health` | Dual signing runtime | Unchanged. Health 200, signing configured. |
| Stripe webhook Worker | Narrow signed receiver, no custom domain recorded | Stripe webhook signature | Unchanged; not the creator-payout path. |
| Tracer API | `https://tracer-api.quickprompt.solutions` | Public tracing; Bearer tenant token for watchlist/investigations/alerts/reports | Bounded service; old host keeps answering. |
| Tracer Expo app `solutions.quickprompt.cratracer` | `EXPO_PUBLIC_API_BASE=https://tracer-api.quickprompt.solutions` | Bearer tenant token from `/api/v1/session` | Unchanged; not the first client rebound. |

## Tracer contract observed Dec 26, 2026

- `/` HTTP 200. `/health` HTTP 404 — the health contract is `/healthz`.
- `/healthz` HTTP 503 while Ethereum providers are unavailable
  (`ethereum.publicnode.com`, `cloudflare-eth.com`); Bitcoin providers ok.
- `/api/v1/networks` HTTP 200. `/api/v1/commercial` HTTP 200.
- `/api/v1/creator-pay/offers` HTTP 404 live while the route exists on
  tracer `main` — deployed drift, recorded, not auto-corrected.
- `/api/v1/privacy` probe timed out once; recheck before relying on it.

## Adapter (step 4, Atlas)

Read-only allowlist forwarding on Atlas under `/api/tracer`:
`status` (local), `networks`, `privacy`, `commercial`, `healthz` forward to
the tracer host. No auth or cookie forwarding. Every other
`/api/tracer/*` path is refused. The old tracer host answers in parallel
until adapter and old host return the same records for the agreed checks.

## Not started

Client rebind (step 5), stored-data migration (step 6), duplicate-route
retirement (step 7), Creator Pay routing, gateway secret entry, Apple
association repair. Each remains separately gated.
