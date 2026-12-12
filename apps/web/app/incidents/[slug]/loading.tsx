import { PageContainer } from "@/components/page";
import { Skeleton } from "@/components/ui/skeleton";

export default function Loading() {
  return (
    <PageContainer wide>
      <div role="status" aria-label="Loading incident" aria-busy="true">
        <Skeleton className="h-4 w-28" />
        <Skeleton className="mt-5 h-7 w-2/3 max-w-xl" />
        <Skeleton className="mt-3 h-4 w-1/2 max-w-md" />
        <div className="mt-8 grid gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <Skeleton className="h-96 w-full" />
          <Skeleton className="h-64 w-full" />
        </div>
      </div>
    </PageContainer>
  );
}
