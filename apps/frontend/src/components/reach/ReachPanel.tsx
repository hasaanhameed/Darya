"use client";

import { FloodWater } from "@/components/reach/FloodWater";
import { RiskBadge } from "@/components/reach/RiskBadge";
import { StationReadings } from "@/components/station/StationReadings";
import { DetailPanel } from "@/components/ui/DetailPanel";
import type { NodeState, Reach, ReachRisk, RiverNode } from "@/lib/api/types";
import { formatDay, formatObservedAt } from "@/lib/format/time";
import { RISK_LABEL } from "@/lib/risk/categories";

interface ReachPanelProps {
  reach: Reach;
  name: string;
  fromNode: RiverNode;
  risk: ReachRisk | undefined;
  state: NodeState | undefined;
  day: string;
  gaugeOff: string | null;
  onClose: () => void;
}

export function ReachPanel({ reach, name, fromNode, risk, state, day, gaugeOff, onClose }: ReachPanelProps) {
  return (
    <DetailPanel title={name} subtitle={`${reach.river} river`} onClose={onClose}>
      <section className="flex flex-col gap-1">
        <RiskBadge category={risk?.category ?? null} />
        {risk ? (
          <RiskForecast risk={risk} />
        ) : (
          <p className="text-ink-2">
            {fromNode.flood_limits
              ? "There is no risk level for this reach on this day."
              : `FFC publishes no flood limits for ${fromNode.name}.`}
          </p>
        )}
      </section>

      {risk && risk.reasons.length > 0 && (
        <section>
          <h3 className="font-semibold">Why</h3>
          <ul className="mt-1 flex list-disc flex-col gap-1 pl-5">
            {risk.reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </section>
      )}

      <FloodWater reachId={reach.id} day={day} />
      <StationReadings node={fromNode} state={state} day={day} gaugeOff={gaugeOff} />
      {risk && <p className="text-meta text-ink-3">Risk assessed {formatObservedAt(risk.assessed_at)}.</p>}
    </DetailPanel>
  );
}

function RiskForecast({ risk }: { risk: ReachRisk }) {
  return (
    <>
      {risk.peak_category !== risk.category ? (
        <p>
          Forecast to reach <span className="font-semibold">{RISK_LABEL[risk.peak_category]}</span> by {formatDay(risk.peak_on)}.
        </p>
      ) : (
        <p>Highest level forecast for the next 3 days: {RISK_LABEL[risk.peak_category]}.</p>
      )}
      <p className="text-ink-2">
        Likely range at the peak:{" "}
        {risk.peak_range_low === risk.peak_range_high
          ? RISK_LABEL[risk.peak_range_low]
          : `${RISK_LABEL[risk.peak_range_low]} to ${RISK_LABEL[risk.peak_range_high]}`}
        .
      </p>
    </>
  );
}
