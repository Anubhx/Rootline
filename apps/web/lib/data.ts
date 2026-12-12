import "server-only";
import index from "@/data/replay/index.json";
import { SLUGS as SLUG_LIST } from "@/lib/slugs";
import type { Fixture, IndexEntry } from "@/lib/types";

// Static imports keep every fixture known at build time, so the demo needs no server state.
const loaders: Record<string, () => Promise<{ default: unknown }>> = {
  bad_deploy: () => import("@/data/replay/bad_deploy.json"),
  db_pool_exhaustion: () => import("@/data/replay/db_pool_exhaustion.json"),
  dependency_503: () => import("@/data/replay/dependency_503.json"),
  memory_leak: () => import("@/data/replay/memory_leak.json"),
  queue_backlog: () => import("@/data/replay/queue_backlog.json"),
  bad_timeout_config: () => import("@/data/replay/bad_timeout_config.json"),
  misleading_deploy: () => import("@/data/replay/misleading_deploy.json"),
  missing_telemetry: () => import("@/data/replay/missing_telemetry.json"),
};

export const SLUGS: string[] = [...SLUG_LIST];

export function getIndex(): IndexEntry[] {
  return index as IndexEntry[];
}

export async function getFixture(slug: string): Promise<Fixture | null> {
  const load = loaders[slug];
  if (!load) return null;
  return (await load()).default as Fixture;
}
