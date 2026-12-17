"use client";

import { DailyBars } from "@/components/charts/DailyBars";
import { TimeSeriesWithBand } from "@/components/charts/TimeSeriesWithBand";
import { ForecastTable } from "@/components/station/ForecastTable";
import { ThresholdStaff } from "@/components/station/ThresholdStaff";
import { Skeleton } from "@/components/ui/Skeleton";
import { useNodeSeries } from "@/lib/api/hooks";
import type { NodeSeries, NodeState, Reading, RiverNode } from "@/lib/api/types";
import { formatDay, formatObservedAt } from "@/lib/format/time";
import { formatCfs, formatFt } from "@/lib/format/units";

interface StationReadingsProps {
  node: RiverNode;
  state: NodeState | undefined;
  day: string;
  gaugeOff: string | null;
  /** False when the panel already shows this forecast in the gauge-off comparison. */
  showForecastTable?: boolean;
}

/** Everything known about the water at one station: readings, flood limits, flow chart and rain. */
export function StationReadings({ node, state, day, gaugeOff, showForecastTable = true }: StationReadingsProps) {
  const series = useNodeSeries(node.id, day, gaugeOff);
  const inflow = state?.inflow_cfs;
  const forecast = series.data?.forecast ?? [];
  const peakCfs = forecast.length > 0 ? Math.max(...forecast.map((point) => point.flow_cfs)) : null;
  const readings = [inflow, state?.outflow_cfs, state?.level_ft].filter((r): r is Reading => Boolean(r));
  const sources = new Set(readings.map((reading) => reading.source));
  if (series.data) sources.add(series.data.rainfall_source);

  return (
    <>
      <section>
        <h3 className="font-semibold">
          At {node.name} on {formatDay(day)}
        </h3>
        {readings.length > 0 ? (
          <table className="mt-1 w-full tabular-nums">
            <thead className="sr-only">
              <tr>
                <th>Measure</th>
                <th>Value</th>
                <th>Updated</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              <ValueRow label="Flow in" reading={inflow} unit="cusecs" format={formatCfs} />
              <ValueRow label="Flow out" reading={state?.outflow_cfs} unit="cusecs" format={formatCfs} />
              <ValueRow label="Water level" reading={state?.level_ft} unit="ft" format={formatFt} />
            </tbody>
          </table>
        ) : (
          <p className="mt-1 text-ink-2">No readings for {node.name} on this day.</p>
        )}
        {inflow?.kind === "modelled" && (
          <p className="mt-2 text-ink-2">
            No gauge data here. This flow is a computer model&apos;s estimate, and it can miss flood peaks.
          </p>
        )}
        {inflow?.kind === "estimated" && (
          <p className="mt-2 text-ink-2">This gauge is off in the simulation. The flow is Darya&apos;s estimate.</p>
        )}
        {node.flow_note && <p className="mt-2 text-ink-2">{node.flow_note}</p>}
      </section>

      {inflow && node.flood_limits && (
        <section>
          <h3 className="mb-2 font-semibold">Flood limits</h3>
          <ThresholdStaff
            limits={node.flood_limits}
            flow_kcfs={inflow.value / 1000}
            peak_kcfs={peakCfs !== null ? peakCfs / 1000 : null}
          />
        </section>
      )}

      {series.isPending && <Skeleton className="h-48 w-full" />}
      {series.isError && <p className="text-ink-2">{series.error.message}</p>}
      {series.data && showForecastTable && (
        <section>
          <h3 className="font-semibold">Next 3 days, cusecs</h3>
          {series.data.forecast.length > 0 ? (
            <ForecastTable series={series.data} />
          ) : (
            <p className="mt-1 text-ink-2">{noForecastReason(series.data, day)}</p>
          )}
        </section>
      )}
      {series.data && series.data.observed.length > 0 && (
        <section>
          <h3 className="mb-2 font-semibold">
            {series.data.forecast.length > 0 ? "Flow, past 2 weeks and 3-day forecast" : "Flow, past 2 weeks"}
          </h3>
          <TimeSeriesWithBand series={series.data} />
        </section>
      )}
      {series.data && series.data.rainfall.length > 0 && (
        <section>
          <h3 className="font-semibold">Rain upstream, mm per day</h3>
          <p className="text-meta text-ink-2">Satellite estimate, averaged over the land just upstream of {node.name}.</p>
          <DailyBars
            bars={series.data.rainfall.map((r) => ({ date: r.date, value: r.rainfall_mm }))}
            formatValue={(mm) => `${mm.toFixed(1)} mm`}
          />
        </section>
      )}
      {sources.size > 0 && <p className="text-meta text-ink-3">Station sources: {[...sources].join(", ")}.</p>}
    </>
  );
}

/** Forecasts need FFC flows, a full week of readings here and just upstream, and a target day in July to October. */
function noForecastReason(series: NodeSeries, day: string): string {
  if (series.skill.length === 0) return "No forecast here: FFC publishes no daily flows for this site.";
  if (day.endsWith("-10-31")) return "No forecast on this day: forecasts only cover July to October.";
  return "No forecast on this day: some readings from the past week are missing.";
}

interface ValueRowProps {
  label: string;
  reading: Reading | null | undefined;
  unit: string;
  format: (value: number) => string;
}

function ValueRow({ label, reading, unit, format }: ValueRowProps) {
  if (!reading) return null;
  return (
    <tr>
      <td className="py-1.5 font-medium text-ink-2">{label}</td>
      <td className="py-1.5 text-right">
        <span className="font-semibold">{format(reading.value)}</span> <span className="text-meta text-ink-2">{unit}</span>
      </td>
      <td className="py-1.5 text-right text-meta text-ink-3">
        {formatObservedAt(reading.observed_at)}, {reading.kind}
      </td>
    </tr>
  );
}
