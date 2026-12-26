# Backend unification plan

Status: accepted on December 26, 2026. No rebuild. No migration. No deploy.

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
