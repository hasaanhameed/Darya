import { AffectedForecastTable } from "@/components/gauge-off/AffectedForecastTable";
import { EstimateComparison } from "@/components/gauge-off/EstimateComparison";
import type { GaugeOffReport } from "@/lib/api/types";

interface GaugeOffDetailsProps {
  report: GaugeOffReport;
  gaugeName: string;
  day: string;
  onSelectNode: (nodeId: string) => void;
}

/** The switched-off station's panel: the estimate against the actual flow, then the forecast it changes downstream. */
export function GaugeOffDetails({ report, gaugeName, day, onSelectNode }: GaugeOffDetailsProps) {
  const below = report.affected.filter((station) => station.node_id !== report.gauge_id);
  return (
    <>
      {report.estimate ? (
        <>
          <p className="text-ink-2">
            On a typical day Darya&apos;s estimate for {gaugeName} is {Math.round(report.estimate.typical_error_pct)}% off,
            tested on {report.estimate.seasons} flood seasons. Half of all days are closer, half are further off.
          </p>
          <EstimateComparison gaugeId={report.gauge_id} day={day} />
        </>
      ) : (
        <p className="text-ink-2">There is no estimate for {gaugeName} on this day.</p>
      )}

      {below.map((station) => (
        <section key={station.node_id}>
          <h3 className="mb-1 font-semibold">
            Effect on the{" "}
            <button type="button" onClick={() => onSelectNode(station.node_id)} className="text-channel underline">
              {station.name}
            </button>{" "}
            forecast, next 3 days
          </h3>
          <AffectedForecastTable station={station} />
        </section>
      ))}
    </>
  );
}
