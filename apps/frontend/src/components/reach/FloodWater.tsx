"use client";

import { DailyBars } from "@/components/charts/DailyBars";
import { Skeleton } from "@/components/ui/Skeleton";
import { useReachWater } from "@/lib/api/hooks";
import { formatObservedAt } from "@/lib/format/time";
import { formatKm2 } from "@/lib/format/units";

/** How much land is under flood water along a reach, from satellite radar. */
export function FloodWater({ reachId, day }: { reachId: string; day: string }) {
  const passes = useReachWater(reachId, day);
  const latest = passes.data?.[passes.data.length - 1];

  return (
    <section>
      <h3 className="font-semibold">Flood water seen by satellite</h3>
      {passes.isPending && <Skeleton className="mt-1 h-28 w-full" />}
      {passes.isError && <p className="text-ink-2">{passes.error.message}</p>}
      {passes.data && !latest && <p className="mt-1 text-ink-2">No satellite pass over this reach yet.</p>}
      {passes.data && latest && (
        <>
          <p className="mt-1">
            <span className="font-semibold">{formatKm2(latest.flood_area_km2)}</span>{" "}
            <span className="text-meta text-ink-2">km²</span> flooded, on top of {formatKm2(latest.normal_water_km2)} km² of
            normal river.
          </p>
          <p className="text-meta text-ink-3">
            Last pass {formatObservedAt(latest.acquired_at)}, covering {Math.round(latest.covered_fraction * 100)}% of the reach.
          </p>
          <DailyBars
            bars={passes.data.map((pass) => ({ date: pass.acquired_at, value: pass.flood_area_km2 }))}
            formatValue={(km2) => `${formatKm2(km2)} km² flooded`}
          />
          <p className="text-meta text-ink-2">
            Flooded km² on each pass. Wet rice fields can look like flood water. Source: {latest.source}.
          </p>
        </>
      )}
    </section>
  );
}
