-- Rootline schema. Telemetry tables carry a `scenario` column so all eight
-- seeded incidents can live in one database. Synthetic data only.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE scenarios (
  slug         text PRIMARY KEY,
  number       int  NOT NULL UNIQUE,
  title        text NOT NULL,
  window_start timestamptz NOT NULL,
  window_end   timestamptz NOT NULL
);

-- Ground truth for evaluation only. The tool layer never reads this table.
CREATE TABLE scenario_truth (
  slug  text PRIMARY KEY REFERENCES scenarios(slug) ON DELETE CASCADE,
  truth jsonb NOT NULL
);

CREATE TABLE services (
  scenario     text NOT NULL REFERENCES scenarios(slug) ON DELETE CASCADE,
  name         text NOT NULL,
  owner        text NOT NULL,
  dependencies text[] NOT NULL DEFAULT '{}',
  PRIMARY KEY (scenario, name)
);

CREATE TABLE incidents (
  id            text PRIMARY KEY,
  scenario      text NOT NULL REFERENCES scenarios(slug) ON DELETE CASCADE,
  service       text NOT NULL,
  severity      text NOT NULL CHECK (severity IN ('SEV1','SEV2','SEV3')),
  status        text NOT NULL DEFAULT 'open' CHECK (status IN ('open','investigating','resolved')),
  started_at    timestamptz NOT NULL,
  summary       text NOT NULL,
  alert_payload jsonb NOT NULL
);

CREATE TABLE telemetry_logs (
  scenario text NOT NULL REFERENCES scenarios(slug) ON DELETE CASCADE,
  id       text NOT NULL,
  service  text NOT NULL,
  ts       timestamptz NOT NULL,
  level    text NOT NULL CHECK (level IN ('DEBUG','INFO','WARN','ERROR')),
  message  text NOT NULL,
  trace_id text,
  PRIMARY KEY (scenario, id)
);
CREATE INDEX telemetry_logs_lookup ON telemetry_logs (scenario, service, ts);

CREATE TABLE telemetry_metrics (
  scenario text NOT NULL REFERENCES scenarios(slug) ON DELETE CASCADE,
  id       text NOT NULL,
  service  text NOT NULL,
  metric   text NOT NULL,
  ts       timestamptz NOT NULL,
  value    double precision NOT NULL,
  PRIMARY KEY (scenario, id)
);
CREATE INDEX telemetry_metrics_lookup ON telemetry_metrics (scenario, service, metric, ts);

CREATE TABLE telemetry_spans (
  scenario    text NOT NULL REFERENCES scenarios(slug) ON DELETE CASCADE,
  id          text NOT NULL,
  trace_id    text NOT NULL,
  service     text NOT NULL,
  name        text NOT NULL,
  ts          timestamptz NOT NULL,
  duration_ms double precision NOT NULL,
  status      text NOT NULL CHECK (status IN ('ok','error')),
  parent_id   text,
  PRIMARY KEY (scenario, id)
);
CREATE INDEX telemetry_spans_lookup ON telemetry_spans (scenario, service, ts);

CREATE TABLE deployments (
  scenario   text NOT NULL REFERENCES scenarios(slug) ON DELETE CASCADE,
  id         text NOT NULL,
  service    text NOT NULL,
  ts         timestamptz NOT NULL,
  version    text NOT NULL,
  commit_sha text NOT NULL,
  kind       text NOT NULL CHECK (kind IN ('code','config')),
  PRIMARY KEY (scenario, id)
);

CREATE TABLE commits (
  scenario text NOT NULL REFERENCES scenarios(slug) ON DELETE CASCADE,
  sha      text NOT NULL,
  service  text NOT NULL,
  ts       timestamptz NOT NULL,
  author   text NOT NULL,
  message  text NOT NULL,
  files    text[] NOT NULL DEFAULT '{}',
  PRIMARY KEY (scenario, sha)
);

-- Where telemetry was actually collected. Silence outside this is not "no events".
CREATE TABLE coverage (
  scenario text NOT NULL REFERENCES scenarios(slug) ON DELETE CASCADE,
  service  text NOT NULL,
  source   text NOT NULL CHECK (source IN ('logs','metrics','traces','deployments','commits')),
  start_ts timestamptz NOT NULL,
  end_ts   timestamptz NOT NULL,
  PRIMARY KEY (scenario, service, source, start_ts)
);

-- Investigation state (used from Phase 3).
CREATE TABLE investigations (
  id          text PRIMARY KEY,
  incident_id text NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
  thread_id   text NOT NULL UNIQUE,
  status      text NOT NULL,
  models      jsonb NOT NULL DEFAULT '{}',
  call_count  int  NOT NULL DEFAULT 0,
  started_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE evidence (
  id               text PRIMARY KEY,
  investigation_id text NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
  source_type      text NOT NULL,
  source_id        text NOT NULL,
  ts               timestamptz,
  content          jsonb NOT NULL,
  UNIQUE (investigation_id, source_type, source_id)
);

CREATE TABLE hypotheses (
  id               text PRIMARY KEY,
  investigation_id text NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
  claim            text NOT NULL,
  confidence       text NOT NULL CHECK (confidence IN ('low','medium','high')),
  confidence_reason text NOT NULL,
  status           text NOT NULL CHECK (status IN ('open','supported','refuted','inconclusive'))
);

CREATE TABLE hypothesis_evidence (
  hypothesis_id text NOT NULL REFERENCES hypotheses(id) ON DELETE CASCADE,
  evidence_id   text NOT NULL REFERENCES evidence(id) ON DELETE CASCADE,
  relation      text NOT NULL CHECK (relation IN ('supports','contradicts')),
  PRIMARY KEY (hypothesis_id, evidence_id)
);

-- Runbook and postmortem retrieval (Phase 4).
CREATE TABLE documents (
  id         text PRIMARY KEY,
  service    text,
  title      text NOT NULL,
  kind       text NOT NULL CHECK (kind IN ('runbook','postmortem','architecture'))
);

CREATE TABLE chunks (
  id          text PRIMARY KEY,
  document_id text NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  service     text,
  heading     text NOT NULL,
  text        text NOT NULL,
  embedding   vector(768)
);

-- Approvals and audit (Phase 4). Writes never happen without an approval row.
CREATE TABLE approvals (
  id               text PRIMARY KEY,
  investigation_id text NOT NULL REFERENCES investigations(id) ON DELETE CASCADE,
  proposal         jsonb NOT NULL,
  decision         text NOT NULL DEFAULT 'pending' CHECK (decision IN ('pending','approved','rejected')),
  actor            text,
  reason           text,
  decided_at       timestamptz
);

CREATE TABLE audit_events (
  id         bigserial PRIMARY KEY,
  ts         timestamptz NOT NULL DEFAULT now(),
  actor      text NOT NULL,
  event_type text NOT NULL,
  detail     jsonb NOT NULL
);

CREATE TABLE llm_cache (
  hash       text PRIMARY KEY,
  model      text NOT NULL,
  response   jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE eval_runs (
  id         bigserial PRIMARY KEY,
  scenario   text NOT NULL,
  run_label  text NOT NULL,
  scores     jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
