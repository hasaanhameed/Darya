"use client";

import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipContentProps,
} from "recharts";

import { ChartTooltipBox } from "@/components/charts/ChartTooltipBox";
import { LineKey } from "@/components/charts/LineKey";
import { formatDay } from "@/lib/format/time";
import { formatCfs } from "@/lib/format/units";
import type { ComparisonDay } from "@/lib/gauge-off/comparison";

const AXIS_TICK = { fontSize: 12, fill: "var(--color-ink-3)" };
const DOT = { r: 2.5, strokeWidth: 0 };

/** Darya's estimate and the real readings as two lines. A day without a real reading leaves a gap in its line. */
export function EstimateComparisonChart({ days }: { days: ComparisonDay[] }) {
  return (
    <figure className="flex flex-col gap-2">
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-meta text-ink-2">
        <LineKey label="Darya's estimate" stroke="var(--color-channel)" dash="5 4" />
        <LineKey label="Real reading" stroke="var(--color-ink)" />
      </ul>
      <div className="h-48">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={days} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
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
            <YAxis
              tickFormatter={(flow_cfs: number) => formatCfs(flow_cfs / 1000)}
              tick={AXIS_TICK}
              tickLine={false}
              axisLine={false}
              width={44}
            />
            <Tooltip content={ComparisonTooltip} cursor={{ stroke: "var(--color-ink-3)", strokeWidth: 1 }} />
            <Line
              dataKey="measured_cfs"
              stroke="var(--color-ink)"
              strokeWidth={2}
              dot={{ ...DOT, fill: "var(--color-ink)" }}
              isAnimationActive={false}
            />
            <Line
              dataKey="estimated_cfs"
              stroke="var(--color-channel)"
              strokeWidth={2}
              strokeDasharray="5 4"
              dot={false}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="text-meta text-ink-2">Thousand cusecs.</figcaption>
    </figure>
  );
}

function ComparisonTooltip({ active, payload }: TooltipContentProps) {
  if (!active || !payload?.length) return null;
  const day = payload[0].payload as ComparisonDay;
  return (
    <ChartTooltipBox title={formatDay(day.date)}>
      <div>Estimate {formatCfs(day.estimated_cfs)} cusecs</div>
      <div>{day.measured_cfs === null ? "No real reading" : `Real reading ${formatCfs(day.measured_cfs)} cusecs`}</div>
    </ChartTooltipBox>
  );
}
