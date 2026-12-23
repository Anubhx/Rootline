import type { Metadata } from "next";
import Link from "next/link";
import { IncidentList, type QueueEntry } from "@/components/inbox/incident-list";
import { PageContainer, PageHeader } from "@/components/page";
import { getFixture, getIndex } from "@/lib/data";
import { lastChangeBefore, offsetLabel } from "@/lib/triage";

const link = "rounded-sm text-primary underline underline-offset-2";

export const metadata: Metadata = { title: "Incidents" };

export default async function IncidentsPage() {
  const entries: QueueEntry[] = await Promise.all(
    getIndex().map(async (e) => {
      const f = await getFixture(e.slug);
      const c = f && lastChangeBefore(f.changes, e.started_at);
      return { ...e, lastChange: c ? { label: `${c.service} ${c.version}`, when: offsetLabel(e.started_at, c.ts) } : null };
    }),
  );
  const open = entries.filter((e) => e.result.status === "inconclusive").length;

  return (
    <PageContainer>
      <PageHeader
        title="Incidents"
        description={
          <>
            {entries.length} recorded incidents, {open} left inconclusive. New here? Compare{" "}
            <Link href="/incidents/bad_deploy" className={link}>
              the bad deploy
            </Link>{" "}
            with{" "}
            <Link href="/incidents/misleading_deploy" className={link}>
              a deploy that only looks guilty
            </Link>
            .
          </>
        }
      />
      <IncidentList entries={entries} />
    </PageContainer>
  );
}
