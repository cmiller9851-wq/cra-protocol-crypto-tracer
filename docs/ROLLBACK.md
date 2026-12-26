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

1. Keep the previous Worker version of `qps-cra-tracer`.
2. Roll the Worker back to that version, or detach `tracer-api.quickprompt.solutions` if the tracer host must be taken offline.
3. Confirm `GET /healthz` on the restored Worker.
4. Tenant data lives in D1 database `qp-cra-tracer`. Rolling back Worker code does not delete tenant rows; restore D1 from time travel if a schema change must be undone.
5. Do not roll back or alter `quickprompt-atlas` or `quickprompt-site` as part of a tracer rollback.

## Mobile

1. Do not submit a new store build.
2. If a build was already uploaded to TestFlight or Play internal testing, halt the rollout in the store console and keep the previous build as the active tester binary.
3. Cached client data can be cleared in Settings.

## Data

Demo seed data must remain off (`SEED_DEMO_DATA` unset). If a graph was accidentally seeded, restore Neo4j from backup rather than serving those fixtures as live evidence.
