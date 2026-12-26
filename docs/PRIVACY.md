# QPS CRA Crypto Tracer privacy notice

Effective: 2026-12-25  
Operator: QuickPrompt Solutions LLC  
Contact: info@quickprompt.solutions  
Website policy: https://quickprompt.solutions/privacy  
Tracer privacy page: https://tracer-api.quickprompt.solutions/privacy

## Scope

This notice covers the QPS CRA Crypto Tracer mobile apps and tracer API. The product analyzes **public** blockchain data only.

## Data processed

- Public wallet addresses and transaction hashes submitted for lookup.
- Professional license key and tenant token for watchlists, saved investigations, alerts, and reports.
- Creator Pay quote id, offer id, consent time, and authorization id. These records do not include card data.
- This workspace does not open checkout and does not collect card numbers.
- Standard request metadata (time, path, truncated network address) with identifiers redacted in logs.

## Data not collected

- Seed phrases, private keys, wallet signing material
- Payment card numbers
- Precise device location
- Contacts, photos, or microphone audio

Camera access is used only to scan a QR code that contains a public address or transaction hash.

## Storage

- Optional session tokens are stored with the platform secure store on device.
- Cached investigation results stay on device until cleared.
- Server-side watchlists and investigations are isolated by tenant id in the production D1 database `qp-cra-tracer`.

## Deletion

- In app: Settings → Delete account and local data
- API: `DELETE /api/v1/account` with the tenant token
- Website: https://tracer-api.quickprompt.solutions/delete-account or email info@quickprompt.solutions

## Third parties

Public-chain lookups contact independent public providers (Blockstream, mempool.space, PublicNode, Cloudflare Ethereum gateway, Routescan, Ethplorer). Those providers receive the queried public address or transaction hash. Neo4j credentials and provider secrets are never shipped in the mobile client.

## Children

The tracer is not directed at children under 13.
