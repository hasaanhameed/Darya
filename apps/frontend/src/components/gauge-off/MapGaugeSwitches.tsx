import type { RiverNode } from "@/lib/api/types";

interface MapGaugeSwitchesProps {
  gauges: RiverNode[];
  gaugeOff: string | null;
  onChange: (gaugeOff: string | null) => void;
}

/** On-off switches on the map, one for each gauge the simulation covers. Only one gauge can be off at a time. */
export function MapGaugeSwitches({ gauges, gaugeOff, onChange }: MapGaugeSwitchesProps) {
  return (
    <fieldset className="border-t border-rule px-4 py-2">
      <legend className="sr-only">Simulate a gauge going off</legend>
      <p aria-hidden className="font-semibold">
        Simulate a gauge going off
      </p>
      {gauges.map((gauge) => {
        const isOn = gauge.id !== gaugeOff;
        return (
          <label key={gauge.id} className="flex cursor-pointer items-center gap-2 py-1">
            <span className="flex-1">{gauge.name} gauge</span>
            <span className="text-meta text-ink-2">{isOn ? "On" : "Off"}</span>
            <input
              type="checkbox"
              role="switch"
              checked={isOn}
              onChange={(event) => onChange(event.target.checked ? null : gauge.id)}
              className="peer sr-only"
            />
            <span
              aria-hidden
              className="flex h-5 w-9 items-center rounded-full border border-rule-strong bg-sheet px-0.5 peer-checked:justify-end peer-checked:bg-channel peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-channel"
            >
              <span className={`size-3.5 rounded-full ${isOn ? "bg-sheet" : "bg-ink-2"}`} />
            </span>
          </label>
        );
      })}
    </fieldset>
  );
}
