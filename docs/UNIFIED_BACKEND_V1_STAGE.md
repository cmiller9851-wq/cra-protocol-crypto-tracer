# QPS unified backend v1 — staged discovery

Status: `STAGED_PLAN`. Production migration: `NOT_AUTHORIZED`.

Checked December 26, 2026. This record covers execution steps 1 through 3 only: discover, verify, and map. No DNS change, production database change, account-setting change, payment-routing change, secret entry, backup export, adapter, client rebind, or deploy was performed.

The existing Apple app, the existing Grok lane, Supreme, CRA Protocol records, Creator Pay copy, the web application, and current URLs were left as they are.

## Release position

| Item | Result |
| --- | --- |
| Current state | Staged plan |
| Production migration | Not authorized |
| Deployment candidate for cutover | None. No candidate was built. |
| Migration comparison | Not run. No records were copied. |
| Production cutover approval | Not requested. Acceptance gates are unmet. |
| Tracer plan commit at the start of this check | `c768709fdcb46cf38d07bc92503f39a72a1d6eff` |
| quickprompt-solutions `main` | `f766c5a550be1485ed66042f1a769e7392b01aa0` |

## Repositories in this check

The connected GitHub account listed 55 repositories. The platform surfaces used here are:

| Repository | Role |
| --- | --- |
| `cmiller9851-wq/quickprompt-solutions` | Site Worker, Atlas Worker, Supreme Worker, Capacitor Apple/Android shell |
| `cmiller9851-wq/cra-protocol-crypto-tracer` | Tracer API, tracer Expo client, this staged plan |
| `cmiller9851-wq/CRA-SCT-Ledger` | Ledger manifests and Python files. No `.db` or `.sqlite` file in the tree |

## Live deployments

Cloudflare account `1125d67c9b47c29e70b898f03d65ea48`. Secret values were not read. Secret names only.

| Service | Hostname | Latest deployment | Version at 100% | Deployed |
| --- | --- | --- | --- | --- |
| `quickprompt-site` | `quickprompt.solutions`, `www.quickprompt.solutions` | `470c486a-9c10-4ebf-b72e-f37500f658d9` | `306173bf-09f4-4ee4-9c2e-f3fc29335f89` | December 26, 2026, 2:17 AM ET |
| `quickprompt-atlas` | `api.quickprompt.solutions` | `59a664ed-1db1-4ca6-b386-6ccd1f0afa06` | `304efd19-4216-45d9-b674-907df8d7494b` | December 26, 2026, 8:04 AM ET |
| `qps-cra-tracer` | `tracer-api.quickprompt.solutions` | `d68cfe8b-eadf-4349-bc84-4a70c521838c` | `18beb477-3300-4632-8169-97210ef00e50` | December 25, 2026, 11:26 PM ET |
| `quickprompt-supreme-intelligence` | `https://quickprompt.solutions/supreme/health` returned HTTP 200. No custom domain is attached to this Worker. | `be35d770-b400-4e7d-9a14-ec3c97288ff2` | `66e29340-0fd9-4636-b4bc-bb5b3c38fa8d` | December 25, 2026, 12:43 AM ET |
| `quickprompt-stripe-webhook` | No custom domain in the Worker domain list | `5f646153-c1c9-4951-a907-62f11e5c26d3` | `5f7262db-0d9b-4a99-8548-90708e3978db` | December 6, 2026, 1:53 AM ET |

Vercel project `quickprompt-solutions` (`prj_rGurW2kSJHSxuPzHSVePKynpurTF`) reports `live: false`. The five most recent production deployments listed are all `ERROR`. The public site that answered HTTP 200 is the Cloudflare site Worker.

## Apple and Expo

| Check | Evidence |
| --- | --- |
| Capacitor app id | `solutions.quickprompt.app` in `mobile/capacitor.config.ts` |
| Shell | Bundled `mobile/www`. No `server.url`. The shell links to `https://quickprompt.solutions` and does not call Atlas itself. |
| Native projects | `mobile/ios` and `mobile/android` were absent from the searched tree. Release notes say those projects are generated later. |
| Association files | Live `/.well-known/apple-app-site-association` and `/.well-known/assetlinks.json` returned HTTP 404. The repository association file still uses `TEAMID.solutions.quickprompt.app`. |
| On-device build | Not available in this environment. End-to-end Apple test was not run. |
| Tracer Expo app | Bundle id `solutions.quickprompt.cratracer`. `mobile/eas.json` production profile sets `EXPO_PUBLIC_API_BASE` to `https://tracer-api.quickprompt.solutions`. No `.ipa`, `.apk`, or `.aab` was in the workspace. |

## Grok

Live `GET https://api.quickprompt.solutions/api/assistant/config` returned HTTP 200.

- Provider `xai`, base URL `https://api.x.ai/v1`, model hint `grok-4`
- Model lane auth: signed-in, bring-your-own provider key, per request, never stored
- `service_provider_configured`: false
- Public `atlas/worker.js` on `f766c5a` allowlists `https://api.x.ai` and lists the same provider

`prod-grok-backend.json` is named in `docs/production/2026-12-19/corpus-crossreference-2026-12-19.md`. GitHub code search did not find that filename in `cmiller9851-wq` repositories. A live Grok completion was not attempted, because no owner key was supplied and the service provider is not configured.

The six archives uploaded on December 26, 2026 are part of the owner corpus. They are indexed in `docs/corpus/CORPUS_REGISTER_2026-12-26.md` and `docs/corpus/corpus-index-2026-12-26.json`. That integration records hashes and the read-only cross-check. It does not copy private-key material into this public repository, and it does not authorize migration.

## Gateway

Live `GET /api/gateway/status` returned `configured: false`. Live health returned `gateway_configured: false`. Integrations list `secure_gateway` as `configured-pending-secret`.

Public `atlas/worker.js` on `f766c5a` still contains no `/api/gateway/listen` handler. The live route answers, so the deployed Atlas Worker and the public repository copy are not the same source.

Atlas secret names present: `ADMIN_TOKEN`, `ATLAS_SIGNING_PRIVATE_KEY`, `CDP_API_KEY_ID`, `CDP_API_KEY_SECRET`, `CF_ANALYTICS_API_TOKEN`, `RESEND_API_KEY`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `TURNSTILE_SECRET_KEY`, `VAPID_PRIVATE_KEY`.

`GATEWAY_HMAC_SECRET` is not in that secret-name list. `STRIPE_ACCOUNT_ID` is bound as plain text. The value was not recorded. The live unconfigured response still names `GATEWAY_HMAC_SECRET`, `STRIPE_SECRET_KEY`, and pinned `STRIPE_ACCOUNT_ID`.

## Database, media, and identity

The directive names PostgreSQL/Supabase, pending migration validation. The stores found in this check are Cloudflare D1:

| Database | Id | Bound to |
| --- | --- | --- |
| `qp-atlas` | `ce0b4e2b-57fe-4403-a680-03517d9bfd01` | Atlas `DB` |
| `qp-supreme-intelligence` | `5bdd6dd3-9f3d-412b-aad9-ce103b532d6b` | Supreme `DB` |
| `qp-cra-tracer` | `9df4f869-3ba7-45c5-b3fe-b912e8f7c5ec` | Tracer `DB` |

No PostgreSQL or Supabase connection string, schema, or project was found in the searched `quickprompt-solutions` or tracer trees. The Supabase connection is not authenticated, so a live Supabase project was not independently confirmed.

A read-only D1 table listing was refused: the account has exceeded D1's free-tier daily row-read limit. Repository schema remains the available map. Atlas schema on `f766c5a` includes `users`, `sessions`, `posts`, `messages`, `creations`, `permissions`, `payment_collection_ledger`, `payout_profiles`, and `connect_accounts`. It does not define `gateway_manifests`. Tracer schema defines `tenants`, `watchlist`, `investigations`, `alerts`, `rate_limits`, `licenses`, and `creator_pay_quotes`.

KV namespaces: `qp-site-assets`, `qp-preview-assets`, `qp-gov-preview-assets`, `quickprompt-stripe-events`. The site Worker binds `QP_ASSETS` to `qp-site-assets`. R2 bucket listing returned HTTP 403 because R2 is not enabled on this account. Live `/media` and `/api/media` returned HTTP 404.

Identity observed on Atlas: session header `X-QP-Session`, plus admin, investor, and approval headers named in the December 19 endpoint note. Permissions in the Atlas schema deny by default.

## Creator Pay

Live `/pay` states that payment routing is not yet active and settled creator revenue is `$0`. Atlas health reports `stripe_connect_split_enabled: false`. Integrations report `platform_fee_percent: 0`, while the pay page states a 5% Creator Pay fee. Those two published figures were recorded. Neither was changed.

## Live checks

| URL | Result |
| --- | --- |
| `https://quickprompt.solutions/` | HTTP 200 |
| `https://api.quickprompt.solutions/health` | HTTP 200, `ok: true`, `gateway_configured: false` |
| `https://quickprompt.solutions/supreme/health` | HTTP 200, `database: d1`, `signing_configured: true` |
| `https://api.quickprompt.solutions/supreme/health` | HTTP 404 |
| `https://tracer-api.quickprompt.solutions/health` | HTTP 500, `Internal error` |
| `https://tracer-api.quickprompt.solutions/healthz` | HTTP 500, `Internal error` |

## Steps not started

Steps 4 through 12 were not started: encrypted backup and restore, PostgreSQL adapter, record migration, count and hash comparison, staging client bind, signup-through-deletion tests, Creator Pay sandbox reconciliation, outage tests, and a cutover candidate.

A PostgreSQL adapter is not staged, because no existing PostgreSQL or Supabase source was located to migrate from. The located stores are D1.

## Rollback

No production change was made in this stage. The current rollback is to leave the deployments listed above running. A later cutover still needs a proven restore and an owner approval.

## Blockers

- On-device Apple and Expo builds
- `prod-grok-backend.json`
- Corpus source files named by Kernel and Recon, including `prod-grok-backend_4.json`, `FOUND_DATA.txt`, and `master_wallets.json`
- `GATEWAY_HMAC_SECRET` absent from Atlas secret names; gateway still fail-closed
- Public Atlas source does not contain the live listen handler
- No PostgreSQL/Supabase source located
- D1 daily row-read limit blocked a live schema listing
- Tracer health HTTP 500
- Apple association files HTTP 404
- R2 not enabled; `/media` HTTP 404
- Payout versus collection decision
- Creator Pay routing inactive; settled revenue published as `$0`
