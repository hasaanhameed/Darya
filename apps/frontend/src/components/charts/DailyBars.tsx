"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { ChartTooltipBox } from "@/components/charts/ChartTooltipBox";
import { formatDay } from "@/lib/format/time";

interface DailyBar {
  date: string; // a date or a UTC timestamp
  value: number;
}

const AXIS_TICK = { fontSize: 12, fill: "var(--color-ink-3)" };

/** A small bar chart of one water quantity over time, e.g. rain per day or flood area per satellite pass. */
export function DailyBars({ bars, formatValue }: { bars: DailyBar[]; formatValue: (value: number) => string }) {
  return (
    <div className="h-28">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={bars} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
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
          <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} width={44} tickCount={3} />
          <Tooltip
            cursor={{ fill: "var(--color-wash)" }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const bar = payload[0].payload as DailyBar;
              return <ChartTooltipBox title={formatDay(bar.date)}>{formatValue(bar.value)}</ChartTooltipBox>;
            }}
          />
          <Bar dataKey="value" fill="var(--color-channel)" maxBarSize={14} radius={[4, 4, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
