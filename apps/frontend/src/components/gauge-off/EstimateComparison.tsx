"use client";

import { EstimateComparisonChart } from "@/components/charts/EstimateComparisonChart";
import { Skeleton } from "@/components/ui/Skeleton";
import { useNodeSeries } from "@/lib/api/hooks";
import { formatDay } from "@/lib/format/time";
import { formatCfs } from "@/lib/format/units";
import { compareWithMeasured, typicalGapPct } from "@/lib/gauge-off/comparison";

/** The estimate against the switched-off gauge's actual flow: the selected day, then the two weeks up to it. */
export function EstimateComparison({ gaugeId, day }: { gaugeId: string; day: string }) {
  const estimated = useNodeSeries(gaugeId, day, gaugeId);
  const measured = useNodeSeries(gaugeId, day, null);
  const error = estimated.error ?? measured.error;
  if (error) return <p className="text-ink-2">{error.message}</p>;
  if (!estimated.data || !measured.data) return <Skeleton className="h-64 w-full" />;

  const days = compareWithMeasured(estimated.data.observed, measured.data.observed);
  const today = days.find((row) => row.date === day);
  const typicalGap = typicalGapPct(days);
  return (
    <>
      {today && (
        <section>
          <h3 className="mb-1 font-semibold">Flow on {formatDay(day)}, cusecs</h3>
          <dl className="grid grid-cols-3 gap-2">
            <Figure label="Estimate" value={formatCfs(today.estimated_cfs)} />
            <Figure label="Actual" value={today.measured_cfs === null ? "No reading" : formatCfs(today.measured_cfs)} />
            <Figure label="Difference" value={today.gap_pct === null ? "–" : formatGap(today.gap_pct)} />
          </dl>
          {today.measured_cfs !== null && (
            <p className="mt-1 text-meta text-ink-2">
              {formatCfs(Math.abs(today.estimated_cfs - today.measured_cfs))} cusecs apart. The % is of the actual flow.
            </p>
          )}
        </section>
      )}
      <section>
        <h3 className="font-semibold">Past 2 weeks</h3>
        {typicalGap !== null && (
          <p className="mb-2 text-ink-2">On a typical day the estimate was {Math.round(typicalGap)}% off.</p>
        )}
        <EstimateComparisonChart days={days} />
      </section>
    </>
  );
}

function Figure({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-meta text-ink-2">{label}</dt>
      <dd className="text-title font-semibold tabular-nums">{value}</dd>
    </div>
  );
}

function formatGap(gap_pct: number): string {
  const gap = Math.round(gap_pct);
  if (gap === 0) return "0%";
  return `${gap > 0 ? "+" : "−"}${Math.abs(gap)}%`;
}
