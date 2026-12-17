"use client";

import { useState } from "react";

import type { Alert, RiverNetwork } from "@/lib/api/types";
import { nodeById, reachName } from "@/lib/network";
import { ALERT_LEVELS, alertLevel, RISK_COLOR, RISK_LABEL, riskRank, type AlertLevel } from "@/lib/risk/categories";

// Each tab shows its most severe alerts first and keeps room for the river schematic below.
const COLLAPSED_COUNT = 3;

interface AlertListProps {
  alerts: Alert[];
  network: RiverNetwork;
  onSelectReach: (reachId: string) => void;
}

/** Active alerts, with a tab per flood level. */
export function AlertList({ alerts, network, onSelectReach }: AlertListProps) {
  const [expanded, setExpanded] = useState(false);
  const [pickedLevel, setPickedLevel] = useState<AlertLevel | null>(null);
  const nodes = nodeById(network);
  const reaches = new Map(network.reaches.map((r) => [r.id, r]));

  // Until the user picks a tab, show the most severe level that has alerts, or Low when there are none.
  const level = pickedLevel ?? ALERT_LEVELS.findLast((l) => alerts.some((a) => alertLevel(a.category) === l)) ?? "low";
  const sorted = alerts.filter((a) => alertLevel(a.category) === level).sort((a, b) => riskRank(b.category) - riskRank(a.category));
  const visible = expanded ? sorted : sorted.slice(0, COLLAPSED_COUNT);
  const hiddenCount = sorted.length - visible.length;

  return (
    <div>
      <div role="group" aria-label="Alert level" className="flex border-b border-rule px-2">
        {ALERT_LEVELS.map((l) => (
          <button
            key={l}
            type="button"
            aria-pressed={l === level}
            onClick={() => setPickedLevel(l)}
            className={`flex flex-1 items-center justify-center gap-1.5 border-b-2 py-2 text-meta font-medium hover:bg-shallows-2 ${
              l === level ? "border-ink text-ink" : "border-transparent text-ink-2"
            }`}
          >
            <span aria-hidden className="size-2.5 shrink-0 rounded-[2px]" style={{ backgroundColor: RISK_COLOR[l] }} />
            {RISK_LABEL[l]}
            <span className="tabular-nums">{alerts.filter((a) => alertLevel(a.category) === l).length}</span>
          </button>
        ))}
      </div>
      {sorted.length === 0 && <p className="px-4 py-3 text-ink-2">No alerts at this level.</p>}
      <ul className="divide-y divide-rule">
        {visible.map((alert) => {
          const reach = reaches.get(alert.reach_id);
          return (
            <li key={alert.id}>
              <button
                type="button"
                onClick={() => onSelectReach(alert.reach_id)}
                className="flex w-full items-start gap-2.5 px-4 py-2 text-left hover:bg-shallows-2"
              >
                {/* The color square is read with the key above; screen readers get the level as text. */}
                <span
                  className="mt-1.25 size-2.5 shrink-0 rounded-[2px]"
                  style={{ backgroundColor: RISK_COLOR[alert.category] }}
                  title={`${RISK_LABEL[alert.category]} risk`}
                />
                <span className="flex flex-col">
                  <span className="font-medium">{reach ? reachName(reach, nodes) : alert.reach_id}</span>
                  <span className="sr-only">{RISK_LABEL[alert.category]} risk.</span>
                  <span className="text-meta text-ink-2">{alert.message}</span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      {sorted.length > COLLAPSED_COUNT && (
        <button
          type="button"
          onClick={() => setExpanded(!expanded)}
          aria-expanded={expanded}
          className="px-4 py-2 font-medium text-channel hover:underline"
        >
          {expanded ? "Show fewer" : `Show ${hiddenCount} more`}
        </button>
      )}
    </div>
  );
}
