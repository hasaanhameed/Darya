import { describe, expect, it } from "vitest";

import { compareWithMeasured, typicalGapPct } from "./comparison";

const estimated = [
  { date: "2022-08-15", flow_cfs: 110 },
  { date: "2022-08-16", flow_cfs: 300 },
  { date: "2022-08-17", flow_cfs: 160 },
];
const measured = [
  { date: "2022-08-15", flow_cfs: 100 },
  { date: "2022-08-17", flow_cfs: 200 },
];

describe("compareWithMeasured", () => {
  it("pairs readings by date and leaves days without a reading empty", () => {
    const days = compareWithMeasured(estimated, measured);
    expect(days.map((day) => day.measured_cfs)).toEqual([100, null, 200]);
    expect(days[0].gap_pct).toBeCloseTo(10);
    expect(days[1].gap_pct).toBeNull();
    expect(days[2].gap_pct).toBeCloseTo(-20);
  });
});

describe("typicalGapPct", () => {
  it("is the middle gap over the days that have a reading, so one extreme day does not move it", () => {
    expect(typicalGapPct(compareWithMeasured(estimated, measured))).toBeCloseTo(15);
    const withExtremeDay = compareWithMeasured(estimated, [...measured, { date: "2022-08-16", flow_cfs: 50 }]);
    expect(typicalGapPct(withExtremeDay)).toBeCloseTo(20);
  });

  it("is null when no day has a reading", () => {
    expect(typicalGapPct(compareWithMeasured(estimated, []))).toBeNull();
  });
});
