import type { Metadata } from "next";

import { TextPage, TextSection } from "@/components/layout/TextPage";

export const metadata: Metadata = { title: "Forecast results | Darya" };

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

// N6/coverage.csv, model "system", 80% interval.
const RANGE_COVERAGE = [
  { days: "All monsoon days", in2025: "79%", in2026: "74%" },
  { days: "Days at Low flood level or above", in2025: "62%", in2026: "55%" },
];

export default function ResultsPage() {
  return (
    <TextPage
      title="Forecast results"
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
            These tests used measured flow from only 6 of our 21 stations, and only from July 2022. We have since added
            flood-season flow for 15 more stations, back to 2014, but the models have not been tested on it yet.
          </li>
          <li>Only 5 days in the tested record reached the High flood level, so we can&apos;t yet test forecasts of the worst floods.</li>
          <li>Dam releases are decided by people, which makes the flow just below a dam hard to predict.</li>
          <li>More measured flow, at more stations, is the improvement most likely to help.</li>
        </ul>
      </TextSection>
    </TextPage>
  );
}
