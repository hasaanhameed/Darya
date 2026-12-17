import type { AffectedStation } from "@/lib/api/types";
import { formatDay } from "@/lib/format/time";

const thousands = (flow_cfs: number | null) => (flow_cfs === null ? "–" : Math.round(flow_cfs / 1000));

/** One station's 3-day forecast with the gauge on and off, beside what happened. */
export function AffectedForecastTable({ station }: { station: AffectedStation }) {
  if (station.forecast.length === 0) {
    return <p className="text-ink-2">No forecast for {station.name} on this day, with the gauge on or off.</p>;
  }
  return (
    <>
      <table className="w-full tabular-nums">
        <thead>
          <tr className="text-meta text-ink-2">
            <th className="py-1 text-left font-medium">Forecast for</th>
            <th className="py-1 text-right font-medium">Gauge on</th>
            <th className="py-1 text-right font-medium">Gauge off</th>
            <th className="py-1 text-right font-medium">Actual</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-rule">
          {station.forecast.map((row) => (
            <tr key={row.lead_days}>
              <td className="py-1.5">{formatDay(row.date)}</td>
              <td className="py-1.5 text-right">{thousands(row.gauge_on_cfs)}</td>
              <td className="py-1.5 text-right font-semibold">{thousands(row.estimated_cfs)}</td>
              <td className="py-1.5 text-right">{thousands(row.outcome_cfs)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-1 text-meta text-ink-2">Thousand cusecs.</p>
    </>
  );
}
