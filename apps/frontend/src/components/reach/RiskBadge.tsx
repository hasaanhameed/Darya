import type { RiskCategory } from "@/lib/api/types";
import { NOT_ASSESSED_LABEL, RISK_LABEL } from "@/lib/risk/categories";

// Static class names so Tailwind can find them.
const SWATCH_CLASS: Record<RiskCategory, string> = {
  normal: "bg-risk-normal",
  low: "bg-risk-low",
  medium: "bg-risk-medium",
  high: "bg-risk-high",
  very_high: "bg-risk-very-high",
  exceptional: "bg-risk-exceptional",
};

/** A panel's headline risk: a color square plus its name. `null` means not assessed. */
export function RiskBadge({ category }: { category: RiskCategory | null }) {
  return (
    <span className="inline-flex items-center gap-2 text-focal font-semibold">
      <span aria-hidden className={`size-4 shrink-0 rounded-[2px] ${category ? SWATCH_CLASS[category] : "bg-not-assessed"}`} />
      {category ? RISK_LABEL[category] : NOT_ASSESSED_LABEL}
    </span>
  );
}
