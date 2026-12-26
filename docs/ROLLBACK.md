# Rollback procedure

## Git

```bash
git fetch origin main
git checkout main
git revert <merge-commit-sha>   # preferred on shared main
# or, with owner approval only:
# git reset --hard 036be13f7e38ce64adbab2cdf7a8cef6515d2aae
```

The pre-change production baseline for this work is `036be13f7e38ce64adbab2cdf7a8cef6515d2aae`.

## Backend

1. Keep the previous process image or checkout.
2. Point the HTTPS reverse proxy back to the previous tracer process.
3. Confirm `GET /healthz` on the restored process.
4. SQLite tenant data lives in `TRACER_DATA_DIR`. Rolling back code does not delete tenant files; restore from backup if a schema change must be undone.

## Mobile

1. Do not submit a new store build.
2. If a build was already uploaded to TestFlight or Play internal testing, halt the rollout in the store console and keep the previous build as the active tester binary.
3. Cached client data can be cleared in Settings.

## Data

Demo seed data must remain off (`SEED_DEMO_DATA` unset). If a graph was accidentally seeded, restore Neo4j from backup rather than serving those fixtures as live evidence.
