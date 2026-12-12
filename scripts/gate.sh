#!/usr/bin/env bash
# Gate script. Phases 0 to 4: health, tools with no AI, baseline, graph, approvals and audit.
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

step "Live: investigation, approval and audit through the API"
json() { python3 -c "import sys,json; d=json.load(sys.stdin); $1"; }
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$API/api/incidents/inc:bad_deploy/investigations")
[[ "$code" == "403" ]] || fail "a viewer must not start an investigation (got $code)"
R=(-H "X-Rootline-Role: responder" -H "X-Rootline-Actor: gate-responder")
A=(-H "X-Rootline-Role: approver" -H "X-Rootline-Actor: gate-approver" -H "Content-Type: application/json")
rid=$(curl -fsS -X POST "${R[@]}" "$API/api/incidents/inc:bad_deploy/investigations" | json 'print(d["id"])')
body=$(curl -fsS "$API/api/investigations/$rid")
echo "$body" | json 'r=d["report"]; assert d["status"]=="awaiting_approval", d["status"]; assert r["status"]=="conclusive" and r["category"]=="bad_deploy" and r["rejections"]==[], r; assert d["approval_rows"][0]["executed"] is False' || fail "scenario 1 must wait for approval, unexecuted"
aid=$(echo "$body" | json 'print(d["approval_rows"][0]["id"])')
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "${R[@]}" -H "Content-Type: application/json" -d '{"decision":"approved","reason":"x"}' "$API/api/approvals/$aid/decision")
[[ "$code" == "403" ]] || fail "a responder must not approve (got $code)"
curl -fsS "$API/api/investigations/$rid" | json 'assert d["approval_rows"][0]["executed"] is False' || fail "action ran without approval"
curl -fsS -X POST "${A[@]}" -d '{"decision":"approved","reason":"gate drill"}' "$API/api/approvals/$aid/decision" | json 'assert d["run_status"]=="complete", d' || fail "approval did not complete the run"
curl -fsS "$API/api/investigations/$rid/audit" | json 'k=[e["event_type"] for e in d]; assert k.index("action_proposed")<k.index("approval_decided")<k.index("action_executed"), k' || fail "audit order"
m8=$(curl -fsS -X POST "${R[@]}" "$API/api/incidents/inc:missing_telemetry/investigations" | json 'print(d["id"])')
curl -fsS "$API/api/investigations/$m8" | json 'r=d["report"]; assert r["status"]=="inconclusive" and not r["interpretation"] and d["approval_rows"]==[], r' || fail "scenario 8 must be inconclusive with nothing to approve"
echo "viewer blocked, responder cannot approve, approver can, action ran once, audit ordered, scenario 8 inconclusive"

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

printf '\nGATE PASSED: health, tools, graph, and no action possible without approval.\n'
