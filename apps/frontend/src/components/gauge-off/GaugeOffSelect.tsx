import type { RiverNode } from "@/lib/api/types";

interface GaugeOffSelectProps {
  gauges: RiverNode[];
  gaugeOff: string | null;
  onChange: (gaugeOff: string | null) => void;
}

/** Picks the one gauge that is switched off in the simulation, or none. */
export function GaugeOffSelect({ gauges, gaugeOff, onChange }: GaugeOffSelectProps) {
  const rivers = [...new Set(gauges.map((gauge) => gauge.river))];
  return (
    <label className="flex flex-col gap-1 px-4 py-2">
      Turn a gauge off
      <select
        value={gaugeOff ?? ""}
        onChange={(event) => onChange(event.target.value || null)}
        className="w-full cursor-pointer rounded-control border border-rule-strong bg-sheet px-2 py-1 font-medium"
      >
        <option value="">None</option>
        {rivers.map((river) => (
          <optgroup key={river} label={river}>
            {gauges
              .filter((gauge) => gauge.river === river)
              .map((gauge) => (
                <option key={gauge.id} value={gauge.id}>
                  {gauge.name}
                </option>
              ))}
          </optgroup>
        ))}
      </select>
    </label>
  );
}
