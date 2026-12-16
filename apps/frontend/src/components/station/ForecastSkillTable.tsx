import type { ForecastSkill } from "@/lib/api/types";

interface ForecastSkillTableProps {
  skill: ForecastSkill[];
}

function formatSkill(pnse: number): string {
  return `${pnse >= 0 ? "+" : "−"}${Math.abs(pnse).toFixed(2)}`;
}

function formatShare(share: number | null): string {
  return share === null ? "–" : `${Math.round(share * 100)}%`;
}

/** How the forecast at a station scored on past flood seasons it was not trained on. */
export function ForecastSkillTable({ skill }: ForecastSkillTableProps) {
  if (skill.length === 0) return null;
  const seasons = skill[0].seasons;
  return (
    <section>
      <h3 className="font-semibold">How good is this forecast?</h3>
      <p className="text-meta text-ink-2">
        Measured on {seasons} past flood seasons, each forecast by a model that never saw that season. Skill compares the
        forecast with assuming no change from the last reading: 0 is as good, 1 is perfect, below 0 is worse.
      </p>
      <table className="mt-1 w-full tabular-nums">
        <thead>
          <tr className="text-meta text-ink-2">
            <th className="py-1 text-left font-medium">Days ahead</th>
            <th className="py-1 text-right font-medium">Skill</th>
            <th className="py-1 text-right font-medium">In 80% range</th>
            <th className="py-1 text-right font-medium">On flood days</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-rule">
          {skill.map((row) => (
            <tr key={row.lead_days}>
              <td className="py-1.5">{row.lead_days}</td>
              <td className={`py-1.5 text-right font-semibold ${row.pnse <= 0 ? "text-ink-3" : ""}`}>
                {formatSkill(row.pnse)}
              </td>
              <td className="py-1.5 text-right">{formatShare(row.range_coverage)}</td>
              <td className="py-1.5 text-right">{formatShare(row.flood_range_coverage)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
