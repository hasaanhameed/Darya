import type { NodeType } from "@/lib/api/types";

/** Small shapes by node type (DESIGN.md): dam square, barrage/headworks diamond, gauge circle, confluence dot. Switched off: a dark disc with a white cross. */
export function NodeShape({ type, size = 12, isOff = false }: { type: NodeType; size?: number; isOff?: boolean }) {
  if (isOff) {
    return (
      <svg width={size} height={size} viewBox="0 0 12 12" aria-hidden>
        <circle cx="6" cy="6" r="5.25" fill="var(--color-ink)" stroke="var(--color-sheet)" strokeWidth="1" />
        <path d="M4 4 L8 8 M8 4 L4 8" stroke="var(--color-sheet)" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    );
  }
  const common = {
    fill: "var(--color-sheet)",
    stroke: "var(--color-ink)",
    strokeWidth: 1.5,
  };
  return (
    <svg width={size} height={size} viewBox="0 0 12 12" aria-hidden>
      {type === "dam" && <rect x="1.5" y="1.5" width="9" height="9" {...common} />}
      {(type === "barrage" || type === "headworks") && <path d="M6 1 L11 6 L6 11 L1 6 Z" {...common} />}
      {type === "gauge" && <circle cx="6" cy="6" r="4.5" {...common} />}
      {type === "confluence" && <circle cx="6" cy="6" r="2.5" fill="var(--color-ink)" />}
    </svg>
  );
}
