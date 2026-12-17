import type { ReactNode } from "react";

/** Extra detail inside a panel, closed until the reader asks for it. */
export function Disclosure({ summary, children }: { summary: string; children: ReactNode }) {
  return (
    <details>
      <summary className="cursor-pointer font-medium text-channel">{summary}</summary>
      <div className="pt-2">{children}</div>
    </details>
  );
}
