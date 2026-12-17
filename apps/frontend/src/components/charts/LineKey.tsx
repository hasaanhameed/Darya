/** One entry in a line chart's key. */
export function LineKey({ label, stroke, dash }: { label: string; stroke: string; dash?: string }) {
  return (
    <li className="flex items-center gap-1.5">
      <svg width="20" height="4" aria-hidden>
        <line x1="0" x2="20" y1="2" y2="2" stroke={stroke} strokeWidth="2" strokeDasharray={dash} />
      </svg>
      {label}
    </li>
  );
}
