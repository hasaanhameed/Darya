import type { ReactNode } from "react";

/** The shared frame for chart tooltips: the day, then its values. */
export function ChartTooltipBox({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="rounded-control border border-rule bg-sheet px-2 py-1 text-meta tabular-nums">
      <div className="font-medium">{title}</div>
      {children}
    </div>
  );
}
