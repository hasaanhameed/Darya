"use client";

import { EstimateComparisonChart } from "@/components/charts/EstimateComparisonChart";
import { Disclosure } from "@/components/ui/Disclosure";
import { Skeleton } from "@/components/ui/Skeleton";
import { useNodeSeries } from "@/lib/api/hooks";
import { formatDay } from "@/lib/format/time";
import { formatCfs } from "@/lib/format/units";
import { averageGapPct, compareWithMeasured, type ComparisonDay } from "@/lib/gauge-off/comparison";

/** The estimate against the switched-off gauge's real readings, for the two weeks up to the selected day. */
export function EstimateComparison({ gaugeId, day }: { gaugeId: string; day: string }) {
  const estimated = useNodeSeries(gaugeId, day, gaugeId);
  const measured = useNodeSeries(gaugeId, day, null);
  const error = estimated.error ?? measured.error;
  if (error) return <p className="text-ink-2">{error.message}</p>;
  if (!estimated.data || !measured.data) return <Skeleton className="h-64 w-full" />;

  const days = compareWithMeasured(estimated.data.observed, measured.data.observed);
  const averageGap = averageGapPct(days);
  return (
    <section>
      <h3 className="font-semibold">Estimate and real readings</h3>
      <p className="mb-2 text-ink-2">
        {averageGap === null
          ? "There are no real readings in these two weeks to compare with."
          : `Over the past 2 weeks the estimate was ${Math.round(averageGap)}% off on average.`}
      </p>
      <ComparisonTable days={days.slice(-1)} />
      <div className="mt-3 mb-2">
        <EstimateComparisonChart days={days} />
      </div>
      <Disclosure summary="Show daily values">
        <ComparisonTable days={days.toReversed()} />
      </Disclosure>
    </section>
  );
}

function ComparisonTable({ days }: { days: ComparisonDay[] }) {
  return (
    <table className="w-full tabular-nums">
      <thead>
        <tr className="align-bottom text-meta text-ink-2">
          <th className="py-1 text-left font-medium">Day</th>
          <th className="py-1 text-right font-medium">Estimate, cusecs</th>
          <th className="py-1 text-right font-medium">Real, cusecs</th>
          <th className="py-1 text-right font-medium">Difference</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-rule">
        {days.map((row) => (
          <tr key={row.date}>
            <td className="py-1">{formatDay(row.date)}</td>
            <td className="py-1 text-right font-semibold">{formatCfs(row.estimated_cfs)}</td>
            <td className="py-1 text-right">{row.measured_cfs === null ? "No reading" : formatCfs(row.measured_cfs)}</td>
            <td className="py-1 text-right">{row.gap_pct === null ? "–" : formatGap(row.gap_pct)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function formatGap(gap_pct: number): string {
  const gap = Math.round(gap_pct);
  if (gap === 0) return "0%";
  return `${gap > 0 ? "+" : "−"}${Math.abs(gap)}%`;
}
