"use client";

import { NodeShape } from "@/components/map/NodeMarker";
import { Collapsible } from "@/components/ui/Collapsible";
import type { NodeState, ReachRisk, ReadingKind, RiverNetwork, RiverNode } from "@/lib/api/types";
import { formatObservedAt } from "@/lib/format/time";
import { formatCfs } from "@/lib/format/units";
import { nodeById, reachesByRiver, reachName } from "@/lib/network";
import { NOT_ASSESSED_COLOR, NOT_ASSESSED_LABEL, RISK_COLOR, RISK_LABEL, riskRank } from "@/lib/risk/categories";

const FLOW_LABEL: Record<ReadingKind, string> = {
  measured: "Flow in",
  modelled: "Modelled flow",
  estimated: "Estimated flow",
};

interface RiverSchematicProps {
  network: RiverNetwork;
  risks: ReachRisk[];
  states: NodeState[];
  selectedReachId: string | null;
  selectedNodeId: string | null;
  onSelectReach: (reachId: string) => void;
  onSelectNode: (nodeId: string) => void;
}

/** The river system as a line diagram, upstream at the top. Reaches (colored segments) and stations can be selected. */
export function RiverSchematic({
  network,
  risks,
  states,
  selectedReachId,
  selectedNodeId,
  onSelectReach,
  onSelectNode,
}: RiverSchematicProps) {
  const nodes = nodeById(network);
  const riskByReach = new Map(risks.map((r) => [r.reach_id, r]));
  const stateByNode = new Map(states.map((s) => [s.node_id, s]));

  return (
    <div className="flex flex-col py-1">
      {reachesByRiver(network).map(({ river, reaches }) => {
        const lastNode = nodes.get(reaches[reaches.length - 1].to_node_id);
        const assessed = reaches.flatMap((r) => riskByReach.get(r.id)?.category ?? []);
        const worst = assessed.sort((a, b) => riskRank(b) - riskRank(a)).at(0);
        const worstLabel = worst ? `${RISK_LABEL[worst]} risk` : NOT_ASSESSED_LABEL;
        return (
          <Collapsible
            key={river}
            level="group"
            title={river}
            aside={
              <span className="flex items-center gap-1.5 text-meta font-normal text-ink-3">
                Highest
                <span
                  className="size-2.5 rounded-[2px]"
                  style={{ backgroundColor: worst ? RISK_COLOR[worst] : NOT_ASSESSED_COLOR }}
                  title={worstLabel}
                />
                <span className="sr-only">{worstLabel}</span>
              </span>
            }
          >
            <ol className="pb-2">
              {reaches.map((reach) => {
                const category = riskByReach.get(reach.id)?.category;
                const color = category ? RISK_COLOR[category] : NOT_ASSESSED_COLOR;
                const riskLabel = category ? `${RISK_LABEL[category]} risk` : NOT_ASSESSED_LABEL;
                const inflow = stateByNode.get(reach.from_node_id)?.inflow_cfs;
                const fromName = nodes.get(reach.from_node_id)?.name;
                const selected = reach.id === selectedReachId;
                return (
                  <li key={reach.id}>
                    <StationRow
                      node={nodes.get(reach.from_node_id)}
                      river={river}
                      selectedNodeId={selectedNodeId}
                      onSelectNode={onSelectNode}
                    />
                    <button
                      type="button"
                      onClick={() => onSelectReach(reach.id)}
                      aria-pressed={selected}
                      aria-label={`${reachName(reach, nodes)}, ${riskLabel}`}
                      title={`${reachName(reach, nodes)}: ${riskLabel}`}
                      className={`flex w-full items-stretch gap-3 px-4 text-left ${selected ? "bg-sheet" : "hover:bg-shallows-2"}`}
                    >
                      <span className="flex w-3 shrink-0 justify-center">
                        <span className={selected ? "w-1.5" : "w-1"} style={{ backgroundColor: color }} />
                      </span>
                      {inflow ? (
                        <span
                          className="flex flex-1 items-baseline justify-between gap-2 py-2 tabular-nums"
                          title={`Water flowing into ${fromName}, ${formatObservedAt(inflow.observed_at)}`}
                        >
                          <span className="text-meta text-ink-3">{FLOW_LABEL[inflow.kind]}</span>
                          <span>
                            <span className="font-semibold">{formatCfs(inflow.value)}</span>{" "}
                            <span className="text-meta text-ink-2">cusecs</span>
                          </span>
                        </span>
                      ) : (
                        <span className="flex-1 py-2 text-meta text-ink-3">No flow reading</span>
                      )}
                    </button>
                  </li>
                );
              })}
              <li>
                <StationRow node={lastNode} river={river} selectedNodeId={selectedNodeId} onSelectNode={onSelectNode} />
              </li>
            </ol>
          </Collapsible>
        );
      })}
    </div>
  );
}

interface StationRowProps {
  node: RiverNode | undefined;
  river: string;
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
}

function StationRow({ node, river, selectedNodeId, onSelectNode }: StationRowProps) {
  if (!node) return null;
  const selected = node.id === selectedNodeId;
  return (
    <button
      type="button"
      onClick={() => onSelectNode(node.id)}
      aria-pressed={selected}
      className={`flex w-full items-center gap-3 px-4 text-left ${selected ? "bg-sheet" : "hover:bg-shallows-2"}`}
    >
      <span className="flex w-3 shrink-0 justify-center">
        <NodeShape type={node.type} size={10} />
      </span>
      <span className="font-medium">{node.name}</span>
      {node.river !== river && <span className="text-meta text-ink-3">on the {node.river}</span>}
    </button>
  );
}
