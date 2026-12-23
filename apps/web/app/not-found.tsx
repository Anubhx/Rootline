import { SearchX } from "lucide-react";
import Link from "next/link";
import { PageContainer } from "@/components/page";
import { buttonVariants } from "@/components/ui/button";

export default function NotFound() {
  return (
    <PageContainer className="max-w-xl">
      <div className="rounded-lg border bg-card p-8 text-center">
        <SearchX className="mx-auto size-6 text-muted-foreground" aria-hidden="true" />
        <h1 className="mt-3 text-lg font-semibold text-foreground-strong">That page does not exist</h1>
        <p className="mt-1 text-sm text-muted-foreground">The incident may have been renamed, or the link is mistyped.</p>
        <Link href="/incidents" className={buttonVariants({ className: "mt-5" })}>
          Back to incidents
        </Link>
      </div>
    </PageContainer>
  );
}
