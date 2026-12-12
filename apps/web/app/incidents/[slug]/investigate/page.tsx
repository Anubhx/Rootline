import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { InvestigationView } from "@/components/investigation/view";
import { getFixture, SLUGS } from "@/lib/data";

export function generateStaticParams() {
  return SLUGS.map((slug) => ({ slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const f = await getFixture((await params).slug);
  return { title: f ? `Investigation: ${f.title}` : "Investigation" };
}

export default async function InvestigatePage({ params }: { params: Promise<{ slug: string }> }) {
  const f = await getFixture((await params).slug);
  if (!f) notFound();
  return <InvestigationView f={f} />;
}
