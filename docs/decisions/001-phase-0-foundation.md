# 001: Phase 0 foundation

## What was built
A monorepo with a FastAPI service, a Next.js app shell, Postgres with pgvector, Docker
Compose, CI, and a gate script (`scripts/gate.sh`) that proves the stack is healthy.

## Choices, in plain English
- **Two health endpoints.** `/health` says the process is alive and never touches the
  database. `/health/ready` checks Postgres and the pgvector extension. Splitting them
  stops a database blip from making Compose restart a perfectly healthy API.
- **Unknown is not ok.** If the database cannot be reached, pgvector is reported as
  `unknown`, not `ok`. The web page then reads "A check is failing" and never "healthy".
  This is hard rule 3 (a failed tool is never "no issue found") applied from day one.
  The gate proves it by stopping the database and checking the page turns red.
- **The web page judges individual checks.** It ignores the API's top-level status if a
  single check disagrees with it.
- **No error text leaks.** Only a bare exception class name reaches the response; a test
  covers a connection string with a password in it.
- **Server-side fetch.** The browser never talks to the API, so no CORS surface and no API
  URL in client code. `API_URL` is a server env var.
- **Tokens stay in `globals.css`.** Your token file is used as given; only the font stack
  was wired to `next/font`. `scripts/check-no-hex.mjs` fails CI if a hex value appears in
  components, and was shown to fail on a violation.
- **Ports 3100/8100/5440**, bound to localhost, because 3000/8000/5433 were already in use
  on this machine. All three are overridable in `.env`.
- **Standalone Next.js output** and non-root users in both images.

## Dependencies added beyond CLAUDE.md (tooling only; flag if you object)
- API: psycopg, pydantic-settings, pytest, httpx, ruff.
- Web: vitest, jsdom, @testing-library/*, @vitejs/plugin-react; from shadcn init:
  @base-ui/react, class-variance-authority, lucide-react, tw-animate-css and `cn`
  (shadcn's own class-merge package, maintained by shadcn).
`motion` is deferred to Phase 5, where it is first used.

## Known limits
- Starlette warns that `httpx` in its test client is deprecated; harmless, third party.
- Skills (Superpowers, gemini-api-dev, LangGraph, etc.) are not installed yet. They run
  third-party instructions, so each SKILL.md should be read first (PRD section 5).
