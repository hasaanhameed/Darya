"use client";

import { EstimateComparisonChart } from "@/components/charts/EstimateComparisonChart";
import { Skeleton } from "@/components/ui/Skeleton";
import { useNodeSeries } from "@/lib/api/hooks";
import { formatDay } from "@/lib/format/time";
import { formatCfs } from "@/lib/format/units";
import { averageGapPct, compareWithMeasured } from "@/lib/gauge-off/comparison";

interface EstimateComparisonProps {
  gaugeId: string;
  gaugeName: string;
  day: string;
}

/** The estimate against the gauge's real readings for the two weeks up to the selected day. */
export function EstimateComparison({ gaugeId, gaugeName, day }: EstimateComparisonProps) {
  const estimated = useNodeSeries(gaugeId, day, gaugeId);
  const measured = useNodeSeries(gaugeId, day, null);
  const error = estimated.error ?? measured.error;
  if (error) return <p className="text-ink-2">{error.message}</p>;
  if (!estimated.data || !measured.data) return <Skeleton className="h-48 w-full" />;

  const days = compareWithMeasured(estimated.data.observed, measured.data.observed);
  const averageGap = averageGapPct(days);
  return (
    <section>
      <h3 className="font-semibold">Estimate and real readings compared</h3>
      <p className="mb-2 text-ink-2">
        {averageGap === null
          ? `${gaugeName} has no real readings in these two weeks to compare with.`
          : `Over the past 2 weeks the estimate was ${Math.round(averageGap)}% off on average. Darya never sees the real readings while the gauge is off.`}
      </p>
      <EstimateComparisonChart days={days} />
      <table className="mt-3 w-full tabular-nums">
        <thead>
          <tr className="align-bottom text-meta text-ink-2">
            <th className="py-1 text-left font-medium">Day</th>
            <th className="py-1 text-right font-medium">Estimate, cusecs</th>
            <th className="py-1 text-right font-medium">Real, cusecs</th>
            <th className="py-1 text-right font-medium">Difference</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-rule">
          {days.toReversed().map((row) => (
            <tr key={row.date}>
              <td className="py-1">{formatDay(row.date)}</td>
              <td className="py-1 text-right font-semibold">{formatCfs(row.estimated_cfs)}</td>
              <td className="py-1 text-right">{row.measured_cfs === null ? "No reading" : formatCfs(row.measured_cfs)}</td>
              <td className="py-1 text-right">{row.gap_pct === null ? "–" : formatGap(row.gap_pct)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function formatGap(gap_pct: number): string {
  const gap = Math.round(gap_pct);
  if (gap === 0) return "0%";
  return `${gap > 0 ? "+" : "−"}${Math.abs(gap)}%`;
}
