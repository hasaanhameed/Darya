import { AffectedForecastTable } from "@/components/gauge-off/AffectedForecastTable";
import { EstimateExplanation } from "@/components/gauge-off/EstimateExplanation";
import type { GaugeOffReport } from "@/lib/api/types";

interface GaugeOffDetailsProps {
  report: GaugeOffReport;
  gaugeName: string;
  day: string;
  onSelectNode: (nodeId: string) => void;
}

/** Everything the simulation changes, in the switched-off station's panel. */
export function GaugeOffDetails({ report, gaugeName, day, onSelectNode }: GaugeOffDetailsProps) {
  const below = report.affected.filter((station) => station.node_id !== report.gauge_id);
  const itself = report.affected.find((station) => station.node_id === report.gauge_id);
  return (
    <>
      {report.estimate ? (
        <EstimateExplanation stationId={report.gauge_id} stationName={gaugeName} estimate={report.estimate} day={day} />
      ) : (
        <p className="text-ink-2">There is no estimate for {gaugeName} on this day.</p>
      )}

      <section className="flex flex-col gap-4">
        <div>
          <h3 className="font-semibold">What else this affects</h3>
          <p className="text-ink-2">
            No other gauge&apos;s reading changes. The forecasts below change because they use {gaugeName}&apos;s flow as an
            input. &ldquo;No estimate&rdquo; means filling the gap with {gaugeName}&apos;s long-term average.
          </p>
        </div>
        {below.map((station) => (
          <div key={station.node_id}>
            <h4 className="font-medium">
              <button type="button" onClick={() => onSelectNode(station.node_id)} className="text-channel underline">
                {station.name}
              </button>
              , next station downstream
            </h4>
            <AffectedForecastTable station={station} />
          </div>
        ))}
        {itself && (
          <div>
            <h4 className="font-medium">{gaugeName}&apos;s own forecast</h4>
            <AffectedForecastTable station={itself} />
          </div>
        )}
        <p className="text-ink-2">
          Stations further down are not affected. Their forecasts read the next gauge on the river, which is still on and
          has already measured the water that passed {gaugeName}.
        </p>
      </section>
    </>
  );
}
