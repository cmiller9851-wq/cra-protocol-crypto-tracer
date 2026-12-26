# HEAD audit — cra-protocol-crypto-tracer

Audited commit: `036be13f7e38ce64adbab2cdf7a8cef6515d2aae` (`main`).

## What existed

- Flask factory in `app.py` with `/healthz`, `/api/v1/address/<hash>`, `/api/v1/trace_graph`, `/api/v1/analyze_mixer`.
- Neo4j engine in `tracer_core.py` with MERGE ingestion, entity attribution, peel-chain Cypher, and mixer correlation Cypher.
- Demo mixer fixtures in `tracer_core_test_data.py`, seeded only when `SEED_DEMO_DATA=true`.
- Tests used a fake core; they did not query a live chain or Neo4j.
- No mobile client, no live public-chain ingestion, no tenant isolation, no rate limits.

## Defects found at HEAD

1. Live tracing could not run without Neo4j, and Neo4j had no public-chain loader.
2. Demo addresses (`0xIllicitSource_A`, `CryptoBlender Mixer`) could be mistaken for live evidence if seeded.
3. Peel-chain Cypher interpolated `max_hops` without clamping.
4. Address intelligence returned `OWNED_BY` entity data without an ownership disclaimer.
5. Error payloads included raw exception strings.
6. `api.quickprompt.solutions` is live for Atlas/governance, but `GET /api/v1/trace_graph` returns 404. No tracer Worker exists among the seven Cloudflare scripts on the QPS account.
7. Manifest/settlement JSON files are not chain evidence and are unused by the tracer.

## Repair approach

Keep the Flask factory, Neo4j algorithms, and existing routes. Add live Bitcoin/Ethereum readers, an in-memory observed graph when Neo4j is unset, tenant-isolated saved work, and a shared Expo client. Mixer correlation stays withheld until labels are independently verified.
