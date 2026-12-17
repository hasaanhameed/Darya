import { NodeShape } from "@/components/map/NodeMarker";
import type { NodeType, ReachRisk } from "@/lib/api/types";
import { NOT_ASSESSED_COLOR, NOT_ASSESSED_LABEL, RISK_COLOR, RISK_LABEL, RISK_ORDER } from "@/lib/risk/categories";

const STATION_TYPES: { type: NodeType; label: string }[] = [
  { type: "dam", label: "Dam" },
  { type: "barrage", label: "Barrage" },
  { type: "gauge", label: "Gauge" },
];

/** What the colors, lines, shapes and units on the page mean, with how many reaches are at each level. */
export function MapKey({ risks, reachCount }: { risks: ReachRisk[]; reachCount: number }) {
  const levels = [
    ...RISK_ORDER.map((category) => ({
      label: RISK_LABEL[category],
      color: RISK_COLOR[category],
      count: risks.filter((r) => r.category === category).length,
    })),
    { label: NOT_ASSESSED_LABEL, color: NOT_ASSESSED_COLOR, count: reachCount - risks.length },
  ];

  return (
    <div className="flex flex-col gap-3 px-4 py-3">
      <div>
        <h3 className="font-medium text-ink-2">Flood risk, with reach count</h3>
        <ul className="mt-1 grid grid-cols-2 gap-x-4 gap-y-1">
          {levels.map(({ label, color, count }) => (
            <li key={label} className="flex items-center gap-2">
              <span aria-hidden className="size-2.5 shrink-0 rounded-[2px]" style={{ backgroundColor: color }} />
              <span className="flex-1 whitespace-nowrap">{label}</span>
              <span className="text-meta text-ink-3 tabular-nums" aria-label={`${count} reaches`}>
                {count}
              </span>
            </li>
          ))}
        </ul>
        <p className="mt-1 text-meta text-ink-3">Levels follow the PMD-FFD flood categories.</p>
      </div>

      <div>
        <h3 className="font-medium text-ink-2">Lines</h3>
        <ul className="mt-1 flex flex-col gap-1">
          <LineSample label="Based on a gauge reading" />
          <LineSample label="Based on modelled or estimated flow" dash="9 3" />
          <li className="flex items-center gap-2">
            <span aria-hidden className="h-3 w-8 rounded-control bg-flood" />
            Satellite flood water, wider means more
          </li>
        </ul>
      </div>

      <div>
        <h3 className="font-medium text-ink-2">Stations</h3>
        <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
          {STATION_TYPES.map(({ type, label }) => (
            <li key={type} className="flex items-center gap-1.5">
              <NodeShape type={type} size={10} />
              {label}
            </li>
          ))}
          <li className="flex items-center gap-1.5">
            <NodeShape type="gauge" size={12} isOff />
            Gauge switched off
          </li>
        </ul>
      </div>

      <p className="text-meta text-ink-2">
        Flow is in <span className="font-semibold text-ink">cusecs</span>, cubic feet of water per second. One cusec is
        about 28 litres a second.
      </p>
    </div>
  );
}

function LineSample({ label, dash }: { label: string; dash?: string }) {
  return (
    <li className="flex items-center gap-2">
      <svg width="32" height="4" aria-hidden>
        <line x1="0" x2="32" y1="2" y2="2" stroke="var(--color-ink-2)" strokeWidth="4" strokeDasharray={dash} />
      </svg>
      {label}
    </li>
  );
}
