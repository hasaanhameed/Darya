import type { GaugeEstimate } from "@/lib/api/types";
import { formatCfs } from "@/lib/format/units";

/** How the estimate for a switched-off gauge is worked out, and how far off it usually is. */
export function EstimateMethod({ stationName, estimate }: { stationName: string; estimate: GaugeEstimate }) {
  const bias = Math.round(estimate.high_flow_bias_pct);
  return (
    <>
      <ol className="flex list-decimal flex-col gap-1 pl-5">
        <li>Every {stationName} reading from this flood season is hidden.</li>
        <li>
          Darya reads the flow at the {estimate.gauges_used} other gauges for this day and the 3 days before, and the time
          of year.
        </li>
        <li>
          A model (ridge regression) that learned from the other flood seasons how {stationName} follows those gauges turns
          them into a flow.
        </li>
      </ol>
      <h4 className="mt-3 font-medium text-ink-2">Nearest gauges it can still read</h4>
      <table className="w-full tabular-nums">
        <tbody className="divide-y divide-rule">
          {estimate.neighbours.map((gauge) => (
            <tr key={gauge.node_id}>
              <td className="py-1.5 font-medium text-ink-2">
                {gauge.name}, {gauge.position}
              </td>
              <td className="py-1.5 text-right">
                {gauge.inflow_cfs === null ? (
                  <span className="text-ink-3">No reading</span>
                ) : (
                  <>
                    <span className="font-semibold">{formatCfs(gauge.inflow_cfs)}</span>{" "}
                    <span className="text-meta text-ink-2">cusecs</span>
                  </>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-meta text-ink-2">
        Likely range on this day: {formatCfs(estimate.low_cfs)} to {formatCfs(estimate.high_cfs)} cusecs. Tested on{" "}
        {estimate.seasons} flood seasons it had not seen, the estimate was typically{" "}
        {Math.round(estimate.typical_error_pct)}% off.
        {bias !== 0 && (
          <>
            {" "}
            On the highest flows it was {Math.abs(bias)}% too {bias < 0 ? "low" : "high"} overall.
          </>
        )}
      </p>
    </>
  );
}
