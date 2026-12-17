import { AffectedForecastTable } from "@/components/gauge-off/AffectedForecastTable";
import { EstimateComparison } from "@/components/gauge-off/EstimateComparison";
import { EstimateMethod } from "@/components/gauge-off/EstimateMethod";
import { Disclosure } from "@/components/ui/Disclosure";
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
        <div className="flex flex-col gap-2">
          <EstimateComparison gaugeId={report.gauge_id} day={day} />
          <Disclosure summary="How the estimate is made">
            <EstimateMethod stationName={gaugeName} estimate={report.estimate} />
          </Disclosure>
        </div>
      ) : (
        <p className="text-ink-2">There is no estimate for {gaugeName} on this day.</p>
      )}

      {below.map((station) => (
        <section key={station.node_id}>
          <h3 className="font-semibold">
            Effect on{" "}
            <button type="button" onClick={() => onSelectNode(station.node_id)} className="text-channel underline">
              {station.name}
            </button>
            , next downstream
          </h3>
          <p className="text-ink-2">Its forecast uses {gaugeName}&apos;s flow, so it changes.</p>
          <AffectedForecastTable station={station} />
        </section>
      ))}

      <div className="flex flex-col gap-2">
        {itself && (
          <Disclosure summary={`${gaugeName}'s own forecast`}>
            <AffectedForecastTable station={itself} />
          </Disclosure>
        )}
        <Disclosure summary="Why other stations don't change">
          <p className="text-ink-2">
            Their own gauges are still on. Forecasts further down read the next gauge on the river, which has already
            measured the water that passed {gaugeName}.
          </p>
        </Disclosure>
      </div>
    </>
  );
}
