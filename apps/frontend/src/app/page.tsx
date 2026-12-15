import { Suspense } from "react";

import { Dashboard, DashboardSkeleton } from "@/components/dashboard/Dashboard";
import { SampleDataBanner } from "@/components/layout/SampleDataBanner";

export default function MapPage() {
  // The dashboard reads the selected reach from the URL, which needs a Suspense boundary (useSearchParams).
  return (
    <>
      <SampleDataBanner />
      <Suspense fallback={<DashboardSkeleton />}>
        <Dashboard />
      </Suspense>
    </>
  );
}
