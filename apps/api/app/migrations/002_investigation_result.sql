-- The finished run, stored whole so a restart or a replay can serve it back unchanged.
ALTER TABLE investigations ADD COLUMN result jsonb;
ALTER TABLE investigations ADD COLUMN mode text NOT NULL DEFAULT 'offline';
