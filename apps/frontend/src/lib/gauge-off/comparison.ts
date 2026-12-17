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

/**
 * The middle (median) daily gap, ignoring whether it is above or below. This is the same measure as the API's
 * typical_error_pct, so the two can be compared. Null when no day can be compared.
 */
export function typicalGapPct(days: ComparisonDay[]): number | null {
  const gaps = days.flatMap((day) => (day.gap_pct === null ? [] : [Math.abs(day.gap_pct)])).sort((a, b) => a - b);
  if (gaps.length === 0) return null;
  const middle = Math.floor(gaps.length / 2);
  return gaps.length % 2 === 1 ? gaps[middle] : (gaps[middle - 1] + gaps[middle]) / 2;
}
