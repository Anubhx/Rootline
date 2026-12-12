-- Approvals lifecycle, audit scoping, and document freshness for retrieval.
ALTER TABLE approvals ADD COLUMN requested_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE approvals ADD COLUMN role text;
ALTER TABLE approvals ADD COLUMN executed_at timestamptz;
ALTER TABLE approvals ADD COLUMN execution jsonb;

ALTER TABLE audit_events ADD COLUMN investigation_id text;
CREATE INDEX audit_events_investigation ON audit_events (investigation_id, id);

ALTER TABLE documents ADD COLUMN updated_on date NOT NULL DEFAULT current_date;
ALTER TABLE documents ADD COLUMN status text NOT NULL DEFAULT 'current' CHECK (status IN ('current','stale'));
ALTER TABLE documents ADD COLUMN superseded_by text;
ALTER TABLE chunks ADD COLUMN ord int NOT NULL DEFAULT 0;
