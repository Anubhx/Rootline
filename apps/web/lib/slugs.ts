/** The eight scenario slugs, in display order. Kept dependency-free so the proxy can import it. */
export const SLUGS = [
  "bad_deploy",
  "db_pool_exhaustion",
  "dependency_503",
  "memory_leak",
  "queue_backlog",
  "bad_timeout_config",
  "misleading_deploy",
  "missing_telemetry",
] as const;
