# Deployment instructions

Production deployment requires explicit owner approval. This document is the procedure, not an authorization to deploy.

## Backend (tracer API)

The live QPS Atlas API (`https://api.quickprompt.solutions`) does not currently expose tracer routes. Deploy this Flask app as a separate authorized service.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export HOST=127.0.0.1
export PORT=5000
# Optional Neo4j:
# export NEO4J_URI=bolt://localhost:7687
# export NEO4J_USER=neo4j
# export NEO4J_PASSWORD=...   # never commit
export TOKEN_PEPPER=...       # required in production
export RATE_LIMIT_PER_MINUTE=60
export TRACER_DATA_DIR=/var/lib/qps-tracer
python app.py
```

Put TLS termination in front of the app (HTTPS only). Do not expose Neo4j ports publicly. Do not set `SEED_DEMO_DATA=true` in production.

Health: `GET /healthz`

## Mobile client

```bash
cd mobile
npm ci
export EXPO_PUBLIC_API_BASE=https://<authorized-tracer-host>
npx expo start
```

The client contains no Neo4j URI, password, or paid provider keys.

## Store builds (after approval)

```bash
cd mobile
npx eas-cli login          # owner account
npx eas-cli build --platform ios --profile production
npx eas-cli build --platform android --profile production
```

iOS TestFlight and Play internal testing uploads also require owner approval. Do not submit from CI without that approval.

## CI

GitHub Actions workflow `.github/workflows/ci.yml` runs validator, unit/security/tenancy tests, live public-chain checks, and mobile typecheck.
