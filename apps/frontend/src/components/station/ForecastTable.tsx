import type { NodeSeries } from "@/lib/api/types";
import { formatDay } from "@/lib/format/time";
import { formatCfs } from "@/lib/format/units";

/** The next 3 days in numbers: the forecast, what the flow turned out to be, and how far off the forecast was. */
export function ForecastTable({ series }: { series: NodeSeries }) {
  const actualByDate = new Map(series.outcome.map((point) => [point.date, point.flow_cfs]));
  return (
    <table className="w-full tabular-nums">
      <thead>
        <tr className="text-meta text-ink-2">
          <th className="py-1 text-left font-medium">Day</th>
          <th className="py-1 text-right font-medium">Forecast</th>
          <th className="py-1 text-right font-medium">Actual</th>
          <th className="py-1 text-right font-medium">Difference</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-rule">
        {series.forecast.map(({ date, flow_cfs }) => {
          const actual_cfs = actualByDate.get(date);
          return (
            <tr key={date}>
              <td className="py-1.5">{formatDay(date)}</td>
              <td className="py-1.5 text-right font-semibold">{formatCfs(flow_cfs)}</td>
              <td className="py-1.5 text-right">{actual_cfs === undefined ? "No reading" : formatCfs(actual_cfs)}</td>
              <td className="py-1.5 text-right">{actual_cfs ? formatDifference(flow_cfs / actual_cfs - 1) : "–"}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

/** The forecast compared with the actual flow, e.g. "+4%" when the forecast was too high. */
function formatDifference(difference: number): string {
  const percent = Math.round(difference * 100);
  return `${percent > 0 ? "+" : ""}${percent}%`;
}
