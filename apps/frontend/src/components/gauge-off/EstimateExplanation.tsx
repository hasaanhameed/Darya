import { EstimateComparison } from "@/components/gauge-off/EstimateComparison";
import type { GaugeEstimate } from "@/lib/api/types";
import { formatDay } from "@/lib/format/time";
import { formatCfs } from "@/lib/format/units";

interface EstimateExplanationProps {
  stationId: string;
  stationName: string;
  estimate: GaugeEstimate;
  day: string;
}

/** The estimate for a switched-off gauge, compared with the hidden real readings, and how it is worked out. */
export function EstimateExplanation({ stationId, stationName, estimate, day }: EstimateExplanationProps) {
  const { flow_cfs, low_cfs, high_cfs, measured_cfs, neighbours } = estimate;
  const bias = Math.round(estimate.high_flow_bias_pct);
  return (
    <>
      <section>
        <h3 className="font-semibold">
          Flow at {stationName} on {formatDay(day)}
        </h3>
        <table className="mt-1 w-full tabular-nums">
          <tbody className="divide-y divide-rule">
            <FlowRow label="Darya's estimate" flow_cfs={flow_cfs} />
            <FlowRow label="Real reading (hidden)" flow_cfs={measured_cfs} />
          </tbody>
        </table>
        <p className="mt-1 text-meta text-ink-2">
          Likely range {formatCfs(low_cfs)} to {formatCfs(high_cfs)} cusecs.
          {measured_cfs !== null && measured_cfs > 0 && <> {describeGap(flow_cfs, measured_cfs)}</>}
        </p>
      </section>

      <EstimateComparison gaugeId={stationId} gaugeName={stationName} day={day} />

      <section>
        <h3 className="font-semibold">How the estimate is made</h3>
        <ol className="mt-1 flex list-decimal flex-col gap-1 pl-5">
          <li>Every {stationName} reading from this flood season is hidden.</li>
          <li>
            Darya reads the flow at the {estimate.gauges_used} other gauges for this day and the 3 days before, and the
            time of year.
          </li>
          <li>
            A model (ridge regression) that learned from the other flood seasons how {stationName} follows those gauges
            turns them into a flow.
          </li>
        </ol>
        <h4 className="mt-3 font-medium text-ink-2">Nearest gauges it can still read</h4>
        <table className="w-full tabular-nums">
          <tbody className="divide-y divide-rule">
            {neighbours.map((gauge) => (
              <FlowRow key={gauge.node_id} label={`${gauge.name}, ${gauge.position}`} flow_cfs={gauge.inflow_cfs} />
            ))}
          </tbody>
        </table>
        <p className="mt-2 text-meta text-ink-2">
          Tested on {estimate.seasons} flood seasons it had not seen, the estimate was typically{" "}
          {Math.round(estimate.typical_error_pct)}% off.
          {bias !== 0 && (
            <>
              {" "}
              On the highest flows it was {Math.abs(bias)}% too {bias < 0 ? "low" : "high"} overall.
            </>
          )}
        </p>
      </section>
    </>
  );
}

function describeGap(flow_cfs: number, measured_cfs: number): string {
  const gap = Math.round((flow_cfs / measured_cfs - 1) * 100);
  if (gap === 0) return "The estimate matches the real reading to within 1%.";
  return `The estimate is ${Math.abs(gap)}% ${gap > 0 ? "above" : "below"} the real reading.`;
}

function FlowRow({ label, flow_cfs }: { label: string; flow_cfs: number | null }) {
  return (
    <tr>
      <td className="py-1.5 font-medium text-ink-2">{label}</td>
      <td className="py-1.5 text-right">
        {flow_cfs === null ? (
          <span className="text-ink-3">No reading</span>
        ) : (
          <>
            <span className="font-semibold">{formatCfs(flow_cfs)}</span> <span className="text-meta text-ink-2">cusecs</span>
          </>
        )}
      </td>
    </tr>
  );
}
