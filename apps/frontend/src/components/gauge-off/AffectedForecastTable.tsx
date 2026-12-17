import type { AffectedStation } from "@/lib/api/types";
import { formatDay } from "@/lib/format/time";

const thousands = (flow_cfs: number | null) => (flow_cfs === null ? "–" : Math.round(flow_cfs / 1000));

/** One station's 3-day forecast with the gauge on, with Darya's estimate, and with its long-term average instead. */
export function AffectedForecastTable({ station }: { station: AffectedStation }) {
  if (station.forecast.length === 0) {
    return <p className="text-ink-2">No forecast for {station.name} on this day, with the gauge on or off.</p>;
  }
  const lastDay = station.forecast[station.forecast.length - 1];
  return (
    <>
      <table className="w-full tabular-nums">
        <thead>
          <tr className="align-bottom text-meta text-ink-2">
            <th className="py-1 text-left font-medium">Forecast for</th>
            <th className="py-1 text-right font-medium">Gauge on</th>
            <th className="py-1 text-right font-medium">Off, with estimate</th>
            <th className="py-1 text-right font-medium">Off, long-term average</th>
            <th className="py-1 text-right font-medium">What happened</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-rule">
          {station.forecast.map((row) => (
            <tr key={row.lead_days}>
              <td className="py-1.5">{formatDay(row.date)}</td>
              <td className="py-1.5 text-right">{thousands(row.gauge_on_cfs)}</td>
              <td className="py-1.5 text-right font-semibold">{thousands(row.estimated_cfs)}</td>
              <td className="py-1.5 text-right">{thousands(row.average_fill_cfs)}</td>
              <td className="py-1.5 text-right">{thousands(row.outcome_cfs)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-1 text-meta text-ink-2">
        Thousand cusecs. Typical error {lastDay.lead_days} days ahead over past flood seasons:{" "}
        {Math.round(lastDay.gauge_on_error_pct)}% with the gauge on, {Math.round(lastDay.estimated_error_pct)}% with the
        estimate, {Math.round(lastDay.average_fill_error_pct)}% with the gauge&apos;s long-term average instead.
      </p>
    </>
  );
}
