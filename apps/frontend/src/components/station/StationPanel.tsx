"use client";

import { AffectedForecastTable } from "@/components/gauge-off/AffectedForecastTable";
import { GaugeOffDetails } from "@/components/gauge-off/GaugeOffDetails";
import { GaugeOffSwitch } from "@/components/gauge-off/GaugeOffSwitch";
import { RiskBadge } from "@/components/reach/RiskBadge";
import { StationReadings } from "@/components/station/StationReadings";
import { DetailPanel } from "@/components/ui/DetailPanel";
import { Skeleton } from "@/components/ui/Skeleton";
import type { GaugeOffReport, NodeState, NodeType, RiverNode } from "@/lib/api/types";
import { categoryForFlow } from "@/lib/risk/categories";

const TYPE_LABEL: Record<NodeType, string> = {
  dam: "Dam",
  barrage: "Barrage",
  headworks: "Headworks",
  gauge: "Gauge",
  confluence: "Confluence",
};

interface StationPanelProps {
  node: RiverNode;
  state: NodeState | undefined;
  day: string;
  canSwitchOff: boolean;
  /** The station whose gauge is switched off in the simulation, if any. */
  gaugeOff: RiverNode | null;
  gaugeOffReport: GaugeOffReport | undefined;
  gaugeOffError: Error | null;
  onGaugeOffChange: (nodeId: string | null) => void;
  onSelectNode: (nodeId: string) => void;
  onClose: () => void;
}

export function StationPanel({
  node,
  state,
  day,
  canSwitchOff,
  gaugeOff,
  gaugeOffReport,
  gaugeOffError,
  onGaugeOffChange,
  onSelectNode,
  onClose,
}: StationPanelProps) {
  const inflow = state?.inflow_cfs;
  const category = inflow && node.flood_limits ? categoryForFlow(inflow.value / 1000, node.flood_limits) : null;
  const isOff = gaugeOff?.id === node.id;
  const affected = isOff ? undefined : gaugeOffReport?.affected.find((station) => station.node_id === node.id);
  return (
    <DetailPanel title={node.name} subtitle={`${TYPE_LABEL[node.type]}, ${node.river} river`} onClose={onClose}>
      <section className="flex flex-col gap-1">
        <RiskBadge category={category} />
        <p className="text-ink-2">
          {category
            ? `${isOff ? "Darya's estimate of the flow" : "The flow"} on this day, compared with the FFC flood limits.`
            : node.flood_limits
              ? "There is no flow reading on this day."
              : `FFC publishes no flood limits for ${node.name}.`}
        </p>
      </section>
      {canSwitchOff && (
        <GaugeOffSwitch
          stationName={node.name}
          isOff={isOff}
          onChange={(off) => onGaugeOffChange(off ? node.id : null)}
        />
      )}
      {isOff && gaugeOffError && <p className="text-ink-2">{gaugeOffError.message}</p>}
      {isOff && !gaugeOffError && !gaugeOffReport && <Skeleton className="h-48 w-full" />}
      {isOff && gaugeOffReport && (
        <GaugeOffDetails report={gaugeOffReport} gaugeName={node.name} day={day} onSelectNode={onSelectNode} />
      )}
      {affected && gaugeOff && (
        <section>
          <h3 className="font-semibold">Forecast with the {gaugeOff.name} gauge off</h3>
          <p className="text-ink-2">
            {node.name}&apos;s own gauge still works. Its forecast also uses {gaugeOff.name}&apos;s flow, so it now runs on
            Darya&apos;s estimate of that.
          </p>
          <AffectedForecastTable station={affected} />
        </section>
      )}
      <StationReadings node={node} state={state} day={day} gaugeOff={gaugeOff?.id ?? null} />
    </DetailPanel>
  );
}
