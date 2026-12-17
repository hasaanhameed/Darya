import type { DailyFlow } from "@/lib/api/types";

export interface ComparisonDay {
  date: string;
  estimated_cfs: number;
  measured_cfs: number | null; // null when the gauge really had no reading that day
  gap_pct: number | null; // estimate compared with the real reading, above it when positive
}

/** Each day's estimate next to the real reading for the same day. */
export function compareWithMeasured(estimated: DailyFlow[], measured: DailyFlow[]): ComparisonDay[] {
  const measuredByDate = new Map(measured.map((point) => [point.date, point.flow_cfs]));
  return estimated.map(({ date, flow_cfs }) => {
    const measured_cfs = measuredByDate.get(date) ?? null;
    const gap_pct = measured_cfs ? (flow_cfs / measured_cfs - 1) * 100 : null;
    return { date, estimated_cfs: flow_cfs, measured_cfs, gap_pct };
  });
}

/** The average size of the daily gaps, ignoring whether they are above or below. Null when no day can be compared. */
export function averageGapPct(days: ComparisonDay[]): number | null {
  const gaps = days.flatMap((day) => (day.gap_pct === null ? [] : [Math.abs(day.gap_pct)]));
  return gaps.length > 0 ? gaps.reduce((sum, gap) => sum + gap, 0) / gaps.length : null;
}
