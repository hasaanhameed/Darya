import type { Metadata } from "next";

import { TextPage, TextSection } from "@/components/layout/TextPage";

export const metadata: Metadata = { title: "Model performance | Darya" };

// Real results from the team's experiments (branch `experiments`, apps/backend/experiments/reports).
// Scores: LEADERBOARD.md, "main stem, 2025", column pnse_lead2. Rows, top to bottom: E1 ridge,
// E2 hybrid_ridge_plus_residual, E1 lightgbm, E8 routing_learned_operator, E3 pure_directed_d3,
// E2 e2a_upstream_hidden_concat, E10 chronos_small_ctx64, E1 persistence.
// One E8 variant without error correction scored 0.45 in 2025 but -0.66 in 2022, so it is not shown.
const MODEL_SCORES = [
  { model: "Linear regression (ridge)", score: 0.44 },
  { model: "Linear regression plus a neural network", score: 0.43 },
  { model: "Decision trees (LightGBM)", score: 0.33 },
  { model: "Physics-based river routing", score: 0.32 },
  { model: "Graph neural network on its own", score: 0.16 },
  { model: "Recurrent neural network (GRU) on its own", score: 0.15 },
  { model: "Pretrained forecasting model (Chronos)", score: 0.03 },
  { model: "Repeat the last known flow", score: 0 },
];
// Bar length per point of score, so the best model fills most of the column.
const BAR_PERCENT_PER_SCORE = 180;

// The dashboard's own forecast: forecast_skill table, written by apps/backend/scripts/build_forecasts.py (ADR-053).
// Median over the 19 FFC stations of the served forecast's skill, tested one flood season at a time.
const DASHBOARD_SKILL = [
  { lead: 1, median: "0.14", beats: "13 of 19", rangeAll: "79%", rangeFlood: "62%" },
  { lead: 2, median: "0.19", beats: "14 of 19", rangeAll: "80%", rangeFlood: "62%" },
  { lead: 3, median: "0.22", beats: "15 of 19", rangeAll: "80%", rangeFlood: "65%" },
];

// The gauge-off simulation (ADR-056), from data/derived/gauge_off/forecast_errors.csv, lead 3: median error of the
// forecast at the next station down, over the 9 flood seasons.
const GAUGE_OFF_ERRORS = [
  { gauge: "Taunsa", below: "Guddu", gaugeOn: "6%", estimate: "8%", average: "13%" },
  { gauge: "Guddu", below: "Sukkur", gaugeOn: "7%", estimate: "8%", average: "22%" },
  { gauge: "Sukkur", below: "Kotri", gaugeOn: "10%", estimate: "13%", average: "29%" },
];

// N6/coverage.csv, model "system", 80% interval.
const RANGE_COVERAGE = [
  { days: "All monsoon days", in2025: "79%", in2026: "74%" },
  { days: "Days at Low flood level or above", in2025: "62%", in2026: "55%" },
];

export default function ResultsPage() {
  return (
    <TextPage
      title="Model performance"
      intro="How well our models predict river flow 1 to 3 days ahead, tested on past monsoons. These are real results from our experiments, not sample data."
    >
      <TextSection title="The simplest model is the hardest to beat">
        <p className="max-w-2xl">
          We compared each model with the simplest possible forecast: the flow stays the same as the last known value. A
          score of 0 means no better than that, and 1 means a perfect forecast.
        </p>
        <table className="w-full max-w-3xl">
          <caption className="pb-2 text-left text-meta text-ink-2">
            Skill 2 days ahead at Jinnah and Chashma, July to September 2025. Higher is better.
          </caption>
          <thead className="sr-only">
            <tr>
              <th>Model</th>
              <th>Score</th>
            </tr>
          </thead>
          <tbody>
            {MODEL_SCORES.map(({ model, score }) => (
              <tr key={model}>
                <th scope="row" className="w-80 py-1.5 pr-4 text-left font-medium">
                  {model}
                </th>
                <td className="py-1.5">
                  <span className="flex items-center gap-2 tabular-nums">
                    <span
                      aria-hidden
                      className="h-4 rounded-r-control bg-channel"
                      style={{ width: `${score * BAR_PERCENT_PER_SCORE}%` }}
                    />
                    {score.toFixed(2)}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="max-w-2xl text-ink-2">
          These scores are flattering, because the models could also learn from the year after the test. Using only
          earlier years, as in real use, our regression system scored 0.23 in 2025 and 0.25 in 2026.
        </p>
      </TextSection>

      <TextSection title="The forecast on the map, tested on 9 flood seasons">
        <p className="max-w-2xl">
          The map shows a ridge regression for each station, fed the last 7 days of flow at the station and at the
          measured stations just upstream. It was tested on the July to October flood seasons of 2014 to 2018 and 2020 to
          2023, one season at a time, each forecast by a model that never saw that season. Where the regression did not
          beat &ldquo;no change&rdquo; on the other seasons, the map shows &ldquo;no change&rdquo; instead.
        </p>
        <table className="w-full max-w-3xl tabular-nums">
          <thead className="border-b border-rule-strong text-left text-ink-2">
            <tr>
              <th className="py-2 font-medium">Days ahead</th>
              <th className="py-2 text-right font-medium">Median skill</th>
              <th className="py-2 text-right font-medium">Stations above 0</th>
              <th className="py-2 text-right font-medium">In 80% range</th>
              <th className="py-2 text-right font-medium">In range, flood days</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule">
            {DASHBOARD_SKILL.map((row) => (
              <tr key={row.lead}>
                <th scope="row" className="py-2 text-left font-medium">
                  {row.lead}
                </th>
                <td className="py-2 text-right">{row.median}</td>
                <td className="py-2 text-right">{row.beats}</td>
                <td className="py-2 text-right">{row.rangeAll}</td>
                <td className="py-2 text-right">{row.rangeFlood}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="max-w-2xl text-ink-2">
          It works best on the lower Indus, where the flow arriving from upstream gauges sets what comes next: Sukkur
          scores about 0.5 and Guddu up to 0.5. It does worse than &ldquo;no change&rdquo; at Islam, Kotri and Trimmu, and
          badly at Taunsa 2 and 3 days ahead. Each station&apos;s own scores are shown in its panel on the map.
        </p>
      </TextSection>

      <TextSection title="Losing one gauge costs little">
        <p className="max-w-2xl">
          We switched one gauge off and estimated its flow from the other 17. The forecast at the next station down stayed
          close to normal, and much better than filling the gap with the gauge&apos;s long-term average.
        </p>
        <table className="w-full max-w-3xl tabular-nums">
          <caption className="pb-2 text-left text-meta text-ink-2">
            Typical error of the 3-day forecast at the next station down, over 9 flood seasons. Lower is better.
          </caption>
          <thead className="border-b border-rule-strong text-left text-ink-2">
            <tr>
              <th className="py-2 font-medium">Gauge off</th>
              <th className="py-2 font-medium">Forecast for</th>
              <th className="py-2 text-right font-medium">Gauge on</th>
              <th className="py-2 text-right font-medium">Off, with estimate</th>
              <th className="py-2 text-right font-medium">Off, long-term average</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule">
            {GAUGE_OFF_ERRORS.map((row) => (
              <tr key={row.gauge}>
                <th scope="row" className="py-2 text-left font-medium">
                  {row.gauge}
                </th>
                <td className="py-2">{row.below}</td>
                <td className="py-2 text-right">{row.gaugeOn}</td>
                <td className="py-2 text-right">{row.estimate}</td>
                <td className="py-2 text-right">{row.average}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="max-w-2xl text-ink-2">
          The estimate itself is typically 6 to 8% off, but 11 to 14% off in the 2022 flood season, when
          it read too low at Sukkur on most days. It also needs gauges nearby: using only four gauges far upstream did not
          work well enough.
        </p>
      </TextSection>

      <TextSection title="Forecast ranges are too narrow on flood days">
        <p className="max-w-2xl">
          Each forecast comes with a range that should contain the real flow on 80% of days. It comes close overall, but
          not when the river is in flood.
        </p>
        <table className="w-full max-w-2xl tabular-nums">
          <thead className="border-b border-rule-strong text-left text-ink-2">
            <tr>
              <th className="py-2 font-medium">Days the range was right (target: 80%)</th>
              <th className="py-2 text-right font-medium">2025</th>
              <th className="py-2 text-right font-medium">2026</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule">
            {RANGE_COVERAGE.map(({ days, in2025, in2026 }) => (
              <tr key={days}>
                <th scope="row" className="py-2 text-left font-medium">
                  {days}
                </th>
                <td className="py-2 text-right">{in2025}</td>
                <td className="py-2 text-right">{in2026}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </TextSection>

      <TextSection title="What limits these results">
        <ul className="flex max-w-2xl list-disc flex-col gap-1 pl-5">
          <li>
            The model comparison above used measured flow from only 6 of our 21 stations, and only from July 2022. The
            forecast on the map uses flood-season flow at 19 stations back to 2014, but only from July to October.
          </li>
          <li>Only 5 days in the tested record reached the High flood level, so we can&apos;t yet test forecasts of the worst floods.</li>
          <li>Dam releases are decided by people, which makes the flow just below a dam hard to predict.</li>
          <li>More measured flow, at more stations, is the improvement most likely to help.</li>
        </ul>
      </TextSection>
    </TextPage>
  );
}
