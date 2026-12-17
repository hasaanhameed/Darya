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

// The gauge-off simulation (ADR-056, ADR-058), from estimate_errors.csv and forecast_errors.csv (lead 3) in
// data/derived/gauge_off. Khanki's readings are too patchy to feed another station's forecast; Kotri is the last station.
const GAUGE_OFF_RESULTS = [
  { gauge: "Tarbela", river: "Indus", estimateError: "10%", in2022: "11%", highFlows: "−11%", below: "Jinnah", gaugeOn: "10%", gaugeOff: "10%" },
  { gauge: "Jinnah", river: "Indus", estimateError: "10%", in2022: "27%", highFlows: "−10%", below: "Chashma", gaugeOn: "9%", gaugeOff: "9%" },
  { gauge: "Chashma", river: "Indus", estimateError: "7%", in2022: "12%", highFlows: "−3%", below: "Taunsa", gaugeOn: "7%", gaugeOff: "8%" },
  { gauge: "Taunsa", river: "Indus", estimateError: "6%", in2022: "9%", highFlows: "−6%", below: "Guddu", gaugeOn: "6%", gaugeOff: "8%" },
  { gauge: "Guddu", river: "Indus", estimateError: "6%", in2022: "11%", highFlows: "−5%", below: "Sukkur", gaugeOn: "7%", gaugeOff: "8%" },
  { gauge: "Sukkur", river: "Indus", estimateError: "6%", in2022: "9%", highFlows: "−5%", below: "Kotri", gaugeOn: "10%", gaugeOff: "11%" },
  { gauge: "Kotri", river: "Indus", estimateError: "16%", in2022: "42%", highFlows: "−20%", below: "–", gaugeOn: "–", gaugeOff: "–" },
  { gauge: "Nowshera", river: "Kabul", estimateError: "22%", in2022: "29%", highFlows: "−21%", below: "Jinnah", gaugeOn: "10%", gaugeOff: "9%" },
  { gauge: "Mangla", river: "Jhelum", estimateError: "16%", in2022: "20%", highFlows: "−25%", below: "Rasul", gaugeOn: "21%", gaugeOff: "23%" },
  { gauge: "Rasul", river: "Jhelum", estimateError: "19%", in2022: "14%", highFlows: "−14%", below: "Trimmu", gaugeOn: "21%", gaugeOff: "18%" },
  { gauge: "Marala", river: "Chenab", estimateError: "10%", in2022: "10%", highFlows: "−14%", below: "Khanki", gaugeOn: "22%", gaugeOff: "24%" },
  { gauge: "Khanki", river: "Chenab", estimateError: "13%", in2022: "13%", highFlows: "−6%", below: "–", gaugeOn: "–", gaugeOff: "–" },
  { gauge: "Qadirabad", river: "Chenab", estimateError: "16%", in2022: "19%", highFlows: "−28%", below: "Trimmu", gaugeOn: "21%", gaugeOff: "18%" },
  { gauge: "Trimmu", river: "Chenab", estimateError: "25%", in2022: "39%", highFlows: "−21%", below: "Panjnad", gaugeOn: "17%", gaugeOff: "18%" },
  { gauge: "Panjnad", river: "Panjnad", estimateError: "25%", in2022: "32%", highFlows: "−14%", below: "Guddu", gaugeOn: "6%", gaugeOff: "6%" },
  { gauge: "Balloki", river: "Ravi", estimateError: "10%", in2022: "8%", highFlows: "−12%", below: "Sidhnai", gaugeOn: "13%", gaugeOff: "13%" },
  { gauge: "Sidhnai", river: "Ravi", estimateError: "18%", in2022: "24%", highFlows: "−23%", below: "Panjnad", gaugeOn: "17%", gaugeOff: "17%" },
  { gauge: "Sulemanki", river: "Sutlej", estimateError: "20%", in2022: "35%", highFlows: "−63%", below: "Islam", gaugeOn: "36%", gaugeOff: "38%" },
  { gauge: "Islam", river: "Sutlej", estimateError: "41%", in2022: "45%", highFlows: "−42%", below: "Panjnad", gaugeOn: "17%", gaugeOff: "16%" },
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
          badly at Taunsa 2 and 3 days ahead.
        </p>
      </TextSection>

      <TextSection title="What happens when one gauge is lost">
        <p className="max-w-2xl">
          We masked each of the 19 FFC gauges in turn and estimated its flow from the others and from the water
          released just upstream, with a model trained on other flood seasons. Then we ran the forecast for the next station down using that estimate.
        </p>
        <table className="w-full max-w-4xl tabular-nums">
          <caption className="pb-2 text-left text-meta text-ink-2">
            The error on a typical (median) day, as a share of the actual flow, over 9 flood seasons (5 at Khanki). Lower is better. A minus on the highest flows means the
            estimate was too low.
          </caption>
          <thead className="border-b border-rule-strong text-left text-ink-2">
            <tr>
              <th className="py-2 font-medium">Gauge off</th>
              <th className="py-2 font-medium">River</th>
              <th className="py-2 text-right font-medium">Estimate is off by</th>
              <th className="py-2 text-right font-medium">In 2022</th>
              <th className="py-2 text-right font-medium">On highest flows</th>
              <th className="py-2 pl-8 font-medium">Next station</th>
              <th className="py-2 text-right font-medium">Its 3-day forecast, gauge on</th>
              <th className="py-2 text-right font-medium">Gauge off</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule">
            {GAUGE_OFF_RESULTS.map((row) => (
              <tr key={row.gauge}>
                <th scope="row" className="py-2 text-left font-medium">
                  {row.gauge}
                </th>
                <td className="py-2">{row.river}</td>
                <td className="py-2 text-right">{row.estimateError}</td>
                <td className="py-2 text-right">{row.in2022}</td>
                <td className="py-2 text-right">{row.highFlows}</td>
                <td className="py-2 pl-8">{row.below}</td>
                <td className="py-2 text-right">{row.gaugeOn}</td>
                <td className="py-2 text-right">{row.gaugeOff}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="max-w-2xl text-ink-2">
          The estimate works well on the main Indus from Tarbela to Sukkur. It is weakest where the flow is very small (Islam)
          or where no gauge upstream sees the flood coming (Sulemanki).
          Most were further off in the 2022 flood, and most are too low on the highest flows, so a lost gauge still needs repair. The next station&apos;s
          forecast gets at most about 3 points worse, partly because it also reads its own gauge.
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
