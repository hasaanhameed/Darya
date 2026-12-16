"use client";

import { RiskBadge } from "@/components/reach/RiskBadge";
import { StationReadings } from "@/components/station/StationReadings";
import { DetailPanel } from "@/components/ui/DetailPanel";
import type { NodeState, NodeType, RiverNode } from "@/lib/api/types";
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
  onClose: () => void;
}

export function StationPanel({ node, state, day, onClose }: StationPanelProps) {
  const inflow = state?.inflow_cfs;
  const category = inflow && node.flood_limits ? categoryForFlow(inflow.value / 1000, node.flood_limits) : null;
  return (
    <DetailPanel title={node.name} subtitle={`${TYPE_LABEL[node.type]}, ${node.river} river`} onClose={onClose}>
      <section className="flex flex-col gap-1">
        <RiskBadge category={category} />
        <p className="text-ink-2">
          {category
            ? "The flow on this day, compared with the FFC flood limits."
            : node.flood_limits
              ? "There is no flow reading on this day."
              : `FFC publishes no flood limits for ${node.name}.`}
        </p>
      </section>
      <StationReadings node={node} state={state} day={day} />
    </DetailPanel>
  );
}
