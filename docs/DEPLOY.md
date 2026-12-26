# Deployment instructions

Owner approval for production deployment was recorded on 2026-12-25. Atlas at `https://api.quickprompt.solutions` remains the governance API and is not overwritten by the tracer.

## Production tracer API

- Worker: `qps-cra-tracer`
- HTTPS host: `https://tracer-api.quickprompt.solutions`
- workers.dev: `https://qps-cra-tracer.swervincurvin.workers.dev`
- D1: `qp-cra-tracer` (`9df4f869-3ba7-45c5-b3fe-b912e8f7c5ec`)
- Secrets: `TOKEN_PEPPER` and `STRIPE_WEBHOOK_SECRET` (Worker secrets, never commit)
- Paid license webhook: `POST /api/v1/stripe/webhook`
- Product page: https://quickprompt.solutions/tracer
- Source: `workers/qps-cra-tracer/`

Health: `GET /healthz`

Privacy: `https://tracer-api.quickprompt.solutions/privacy`  
Account deletion: `https://tracer-api.quickprompt.solutions/delete-account`

Do not set `SEED_DEMO_DATA=true`. Do not expose Neo4j ports publicly.

## Local Flask backend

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

## Mobile client

```bash
cd mobile
npm ci
export EXPO_PUBLIC_API_BASE=https://tracer-api.quickprompt.solutions
npx expo start
```

The client contains no Neo4j URI, password, or paid provider keys.

## Store builds

```bash
cd mobile
npx eas-cli login          # owner account
npx eas-cli build --platform ios --profile production
npx eas-cli build --platform android --profile production
```

This environment is not logged into Expo, Apple, or Google Play. iOS TestFlight and Play internal testing uploads still require those credentials. Do not submit from CI without them.

## CI

GitHub Actions workflow `.github/workflows/ci.yml` runs validator, unit/security/tenancy tests, live public-chain checks, and mobile typecheck.
