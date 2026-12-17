interface SimulationBarProps {
  stationName: string;
  affectedNames: string[];
  onReset: () => void;
}

/** Shown over the map while a gauge is switched off, so a simulation is never mistaken for the real readings. */
export function SimulationBar({ stationName, affectedNames, onReset }: SimulationBarProps) {
  return (
    <div role="status" className="flex shrink-0 items-center gap-4 border-b border-rule bg-shallows-2 px-4 py-2">
      <p className="flex-1">
        <span className="font-semibold">Simulation: {stationName} gauge is off.</span> Its flow is Darya&apos;s estimate.
        {affectedNames.length > 0 && <> Forecast affected: {affectedNames.join(", ")}.</>}
      </p>
      <button
        type="button"
        onClick={onReset}
        className="rounded-control border border-rule-strong bg-sheet px-3 py-1 font-medium hover:bg-shallows"
      >
        Turn gauge back on
      </button>
    </div>
  );
}
