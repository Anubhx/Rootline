# Phase 0 plan: repo, Compose, tokens, app shell, CI

Gate: health checks pass (API liveness and readiness, web health page, Compose healthy).

## Scope
In: monorepo layout, Postgres with pgvector, FastAPI health endpoints, Next.js shell with
design tokens, Docker Compose, CI, decision record 001.
Out: schema (Phase 1), LangGraph and Gemini (Phase 3), any real feature screens (Phase 5).

## Layout
```
apps/web   Next.js App Router, TS strict, Tailwind v4, shadcn/ui, motion
apps/api   FastAPI, Pydantic, pytest, ruff
docs/      reference/, plans/, decisions/
scripts/   gate.sh
docker-compose.yml, .env.example, .github/workflows/ci.yml
```

## Order of work (tests first)
1. API tests for `/health` and `/health/ready`, then the API.
2. Web tests for the app shell and health states, then the shell.
3. Compose with healthchecks.
4. CI mirroring the gate.
5. `scripts/gate.sh`, run it, write `docs/decisions/001.md`.

## Dependencies beyond the CLAUDE.md stack (tooling only, flagged for review)
- Python: pytest, httpx (test client), ruff, psycopg (Postgres driver), pydantic-settings.
- Web: vitest, @testing-library/react, jsdom, eslint (from create-next-app).
No new services. No Redis. No paid services.

## Done means
- `scripts/gate.sh` exits 0 on a clean checkout with Docker running.
- No hex values in components. All five UI states exist on the health page.
