interface GaugeOffSwitchProps {
  stationName: string;
  isOff: boolean;
  onChange: (isOff: boolean) => void;
}

/** Switches one gauge off in a simulation, for the whole page. */
export function GaugeOffSwitch({ stationName, isOff, onChange }: GaugeOffSwitchProps) {
  return (
    <label className="flex cursor-pointer items-start gap-3 rounded-panel border border-rule-strong px-3 py-2">
      <input
        type="checkbox"
        role="switch"
        checked={isOff}
        onChange={(event) => onChange(event.target.checked)}
        className="mt-1 accent-channel"
      />
      <span>
        <span className="font-semibold">Simulate gauge off</span>
        <span className="block text-meta text-ink-2">See what Darya does if {stationName} stops reporting.</span>
      </span>
    </label>
  );
}
