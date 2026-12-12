#!/usr/bin/env bash
# Gate script. Covers Phase 0 (health) and Phase 1 (tools tested with no AI).
#   1. API tests and lint, web tests, lint, typecheck, build  (no AI; real Postgres)
#   2. Compose up: db, api, web all report healthy
#   3. Live checks against the running stack, including a failure drill:
#      stop the database and prove readiness turns red instead of staying green.
# Usage: scripts/gate.sh [--keep]    (--keep leaves the stack running)
set -euo pipefail
cd "$(dirname "$0")/.."

KEEP=0; [[ "${1:-}" == "--keep" ]] && KEEP=1
step() { printf '\n==> %s\n' "$1"; }
fail() { printf 'GATE FAILED: %s\n' "$1" >&2; exit 1; }

[[ -f .env ]] || { cp .env.example .env; echo "created .env from .env.example"; }
set -a; source .env; set +a
API="http://127.0.0.1:${API_PORT:-8100}"
WEB="http://127.0.0.1:${WEB_PORT:-3100}"

cleanup() {
  rm -rf "${TMP:-}"
  [[ $KEEP -eq 1 ]] || docker compose down -v --remove-orphans >/dev/null 2>&1 || true
}
TMP=$(mktemp -d)
trap cleanup EXIT

step "Database: start Postgres with pgvector"
docker compose up -d db --wait --wait-timeout 120
export DATABASE_URL="postgresql://${POSTGRES_USER:-rootline}:${POSTGRES_PASSWORD}@127.0.0.1:${DB_PORT:-5440}/${POSTGRES_DB:-rootline}"
export ROOTLINE_REQUIRE_DB=1   # database tests must run, never skip, in the gate

step "API: lint and tests"
(cd apps/api
  [[ -d .venv ]] || python3 -m venv .venv
  .venv/bin/pip install -q -e ".[dev]"
  .venv/bin/ruff check . && .venv/bin/ruff format --check .
  .venv/bin/pytest -q
  .venv/bin/python -m app.seed)

step "Web: lint, typecheck, tests, build"
(cd apps/web
  [[ -d node_modules ]] || npm ci
  npm run lint && npm run typecheck && npm test && npm run build)

step "Compose: build and wait for healthy"
docker compose up -d --build --wait --wait-timeout 180

step "Live: API liveness and readiness"
curl -fsS "$API/health" | grep -q '"status":"ok"' || fail "API /health"
ready=$(curl -fsS "$API/health/ready")
echo "$ready"
echo "$ready" | grep -q '"database":{"state":"ok"' || fail "database not ok"
echo "$ready" | grep -q '"pgvector":{"state":"ok"' || fail "pgvector not ok"

step "Live: run an investigation through the API"
run=$(curl -fsS -X POST "$API/api/incidents/inc:bad_deploy/investigations")
rid=$(echo "$run" | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')
body=$(curl -fsS "$API/api/investigations/$rid")
echo "$body" | python3 -c 'import sys,json; r=json.load(sys.stdin)["report"]; assert r["status"]=="conclusive" and r["category"]=="bad_deploy" and r["rejections"]==[], r' || fail "scenario 1 investigation"
inc8=$(curl -fsS -X POST "$API/api/incidents/inc:missing_telemetry/investigations" | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')
curl -fsS "$API/api/investigations/$inc8" | python3 -c 'import sys,json; r=json.load(sys.stdin)["report"]; assert r["status"]=="inconclusive" and not r["interpretation"], r' || fail "scenario 8 must be inconclusive"
echo "scenario 1 conclusive and cited; scenario 8 inconclusive"

step "Live: web liveness and health page"
curl -fsS "$WEB/healthz" | grep -q '"status":"ok"' || fail "web /healthz"
page=$(curl -fsS "$WEB/health")
echo "$page" | grep -q 'All checks passed' || fail "health page does not show all checks passed"

step "Failure drill: stop the database, readiness must go red"
docker compose stop db >/dev/null
code=$(curl -s -o "$TMP/ready.json" -w '%{http_code}' "$API/health/ready")
[[ "$code" == "503" ]] || fail "expected 503 with db down, got $code"
grep -q '"database":{"state":"failing"' "$TMP/ready.json" || fail "db failure not reported"
grep -q '"pgvector":{"state":"unknown"' "$TMP/ready.json" || fail "pgvector should be unknown, not ok"
page=$(curl -fsS "$WEB/health")
echo "$page" | grep -q 'A check is failing' || fail "web page must show failing, not healthy"
echo "$page" | grep -q 'All checks passed' && fail "web page claims healthy with db down"
docker compose start db >/dev/null

printf '\nGATE PASSED: health checks pass and tool tests pass with no AI.\n'
