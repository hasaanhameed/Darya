"use client";

import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipContentProps,
} from "recharts";

import { ChartTooltipBox } from "@/components/charts/ChartTooltipBox";
import type { NodeSeries, ReadingKind } from "@/lib/api/types";
import { formatDay } from "@/lib/format/time";
import { formatCfs } from "@/lib/format/units";

const FLOW_LABEL: Record<ReadingKind, string> = {
  measured: "Measured",
  modelled: "Modelled",
  estimated: "Darya's estimate",
};

interface ChartRow {
  date: string;
  observed?: number;
  forecast?: number;
  band?: [number, number];
  outcome?: number;
}

const AXIS_TICK = { fontSize: 12, fill: "var(--color-ink-3)" };

/** Flow up to the selected day, the forecast with its range, and what the flow turned out to be. */
export function TimeSeriesWithBand({ series }: { series: NodeSeries }) {
  const lastObserved = series.observed[series.observed.length - 1];
  const rows: ChartRow[] = series.observed.map((point) => ({ date: point.date, observed: point.flow_cfs / 1000 }));
  // The forecast and outcome lines start at the last observed value so the lines connect.
  if (lastObserved) {
    const lastRow = rows[rows.length - 1];
    lastRow.forecast = lastObserved.flow_cfs / 1000;
    if (series.outcome.length > 0) lastRow.outcome = lastObserved.flow_cfs / 1000;
  }
  const outcomeByDate = new Map(series.outcome.map((point) => [point.date, point.flow_cfs]));
  for (const point of series.forecast) {
    const outcomeCfs = outcomeByDate.get(point.date);
    rows.push({
      date: point.date,
      forecast: point.flow_cfs / 1000,
      band: [point.low_cfs / 1000, point.high_cfs / 1000],
      outcome: outcomeCfs === undefined ? undefined : outcomeCfs / 1000,
    });
  }

  return (
    <figure className="flex flex-col gap-2">
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-meta text-ink-2">
        <LineKey label={FLOW_LABEL[series.kind]} stroke="var(--color-channel)" />
        <LineKey label="Forecast, likely range shaded" stroke="var(--color-channel)" dash="5 4" />
        {series.outcome.length > 0 && <LineKey label="What happened" stroke="var(--color-ink)" />}
      </ul>
      <div className="h-48">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
            <CartesianGrid vertical={false} stroke="var(--color-rule)" />
            <XAxis
              dataKey="date"
              tickFormatter={formatDay}
              tick={AXIS_TICK}
              tickLine={false}
              axisLine={{ stroke: "var(--color-rule-strong)" }}
              interval="preserveStartEnd"
              minTickGap={24}
            />
            <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={44} />
            <Tooltip content={FlowTooltip} cursor={{ stroke: "var(--color-ink-3)", strokeWidth: 1 }} />
            {lastObserved && <ReferenceLine x={lastObserved.date} stroke="var(--color-ink-3)" />}
            <Area dataKey="band" stroke="none" fill="var(--color-channel)" fillOpacity={0.16} isAnimationActive={false} />
            <Line dataKey="observed" stroke="var(--color-channel)" strokeWidth={2} dot={false} isAnimationActive={false} />
            <Line dataKey="outcome" stroke="var(--color-ink)" strokeWidth={2} dot={false} isAnimationActive={false} />
            <Line
              dataKey="forecast"
              stroke="var(--color-channel)"
              strokeWidth={2}
              strokeDasharray="5 4"
              dot={false}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="text-meta text-ink-2">
        Thousand cusecs. The upright line is the day shown. Model: {series.model}.
      </figcaption>
    </figure>
  );
}

function LineKey({ label, stroke, dash }: { label: string; stroke: string; dash?: string }) {
  return (
    <li className="flex items-center gap-1.5">
      <svg width="20" height="4" aria-hidden>
        <line x1="0" x2="20" y1="2" y2="2" stroke={stroke} strokeWidth="2" strokeDasharray={dash} />
      </svg>
      {label}
    </li>
  );
}

function FlowTooltip({ active, payload }: TooltipContentProps) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload as ChartRow;
  return (
    <ChartTooltipBox title={formatDay(row.date)}>
      {row.observed !== undefined && <div>Flow {formatCfs(row.observed * 1000)} cusecs</div>}
      {row.band && (
        <>
          <div>Forecast {formatCfs((row.forecast ?? 0) * 1000)} cusecs</div>
          <div className="text-ink-2">
            Range {formatCfs(row.band[0] * 1000)} to {formatCfs(row.band[1] * 1000)} cusecs
          </div>
          {row.outcome !== undefined && <div>What happened {formatCfs(row.outcome * 1000)} cusecs</div>}
        </>
      )}
    </ChartTooltipBox>
  );
}
