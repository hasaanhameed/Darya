"use client";

import dynamic from "next/dynamic";
import { usePathname, useSearchParams } from "next/navigation";
import { useCallback, useState } from "react";

import { AlertList } from "@/components/alerts/AlertList";
import { RAIL_WIDTH, RailResizeHandle, useRailWidth } from "@/components/dashboard/RailResizeHandle";
import { MapGaugeSwitches } from "@/components/gauge-off/MapGaugeSwitches";
import { SimulationBar } from "@/components/gauge-off/SimulationBar";
import { MapKey } from "@/components/legend/MapKey";
import { ReachPanel } from "@/components/reach/ReachPanel";
import { RiverSchematic } from "@/components/schematic/RiverSchematic";
import { StationPanel } from "@/components/station/StationPanel";
import { TimeSlider } from "@/components/timeline/TimeSlider";
import { Collapsible } from "@/components/ui/Collapsible";
import { Skeleton } from "@/components/ui/Skeleton";
import {
  useActiveAlerts,
  useGaugeOffReport,
  useLatestWater,
  useNetwork,
  useNodeStates,
  useReachRisks,
  useSimulatedGauges,
  useTimeline,
} from "@/lib/api/hooks";
import type { Timeline } from "@/lib/api/types";
import { nodeById, reachName } from "@/lib/network";

// MapLibre needs the browser, so the map is never rendered on the server (ADR-002, ADR-010).
const RiverMap = dynamic(() => import("@/components/map/RiverMap"), {
  ssr: false,
  loading: () => <Skeleton className="size-full rounded-none" />,
});

// The peak of the 2022 flood. The last day of the replay is after the flood, so it shows little.
const OPENING_DAY = "2022-08-24";

/** The map dashboard: alerts and river schematic on the left, the map on the right, the day slider under it. */
export function Dashboard() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const selectedReachId = searchParams.get("reach");
  const selectedNodeId = searchParams.get("station");

  const network = useNetwork();
  const timeline = useTimeline();
  const day = timeline.data ? dayWithin(timeline.data, searchParams.get("day")) : null;
  const simulatedGauges = useSimulatedGauges();
  const askedGaugeOff = searchParams.get("gauge_off");
  const gaugeOff = simulatedGauges.data?.find((id) => id === askedGaugeOff) ?? null;
  const gaugeOffReport = useGaugeOffReport(gaugeOff, day);
  const risks = useReachRisks(day, gaugeOff);
  const states = useNodeStates(day, gaugeOff);
  const alerts = useActiveAlerts(day, gaugeOff);
  const water = useLatestWater(day);
  const [railWidth, setRailWidth] = useRailWidth();
  const [showWater, setShowWater] = useState(true);

  // The day, the selected reach or station and the switched-off gauge live in the URL, so a view can be shared by copying the link.
  const setUrlParams = useCallback(
    (changes: Record<string, string | null>) => {
      const params = new URLSearchParams(searchParams.toString());
      for (const [name, value] of Object.entries(changes)) {
        if (value) params.set(name, value);
        else params.delete(name);
      }
      const query = params.toString();
      window.history.replaceState(null, "", query ? `${pathname}?${query}` : pathname);
    },
    [pathname, searchParams],
  );
  const changeDay = useCallback((nextDay: string) => setUrlParams({ day: nextDay }), [setUrlParams]);
  const selectReach = (reachId: string) => setUrlParams({ reach: reachId, station: null });
  const selectNode = (nodeId: string) => setUrlParams({ station: nodeId, reach: null });
  const switchGaugeOff = (nodeId: string | null) => setUrlParams({ gauge_off: nodeId });
  // From the map, switching a gauge off also opens its panel, which explains the estimate and the affected forecasts.
  const switchGaugeOffFromMap = (nodeId: string | null) =>
    setUrlParams(nodeId ? { gauge_off: nodeId, station: nodeId, reach: null } : { gauge_off: null });
  const closePanel = () => setUrlParams({ reach: null, station: null });

  const loadError = network.error ?? timeline.error;
  if (loadError) return <ApiUnavailable message={loadError.message} />;

  const nodes = network.data ? nodeById(network.data) : null;
  const selectedReach = network.data?.reaches.find((r) => r.id === selectedReachId);
  const selectedNode = selectedNodeId ? nodes?.get(selectedNodeId) : undefined;
  const gaugeOffNode = gaugeOff ? nodes?.get(gaugeOff) : undefined;
  // While another gauge's report loads, the previous one is still held, so check whose it is.
  const report = gaugeOffReport.data?.gauge_id === gaugeOff ? gaugeOffReport.data : undefined;
  const affectedBelow = report?.affected.filter((station) => station.node_id !== gaugeOff) ?? [];
  const switchableGauges = network.data?.nodes.filter((node) => simulatedGauges.data?.includes(node.id)) ?? [];
  const stateOf = (nodeId: string) => states.data?.find((s) => s.node_id === nodeId);

  return (
    <div className="grid min-h-0 flex-1" style={{ gridTemplateColumns: `${railWidth}px 1fr` }}>
      <div className="relative min-h-0">
        <aside
          aria-label="Alerts and river system"
          className="relative flex h-full flex-col overflow-y-auto border-r border-rule bg-shallows"
        >
          <Collapsible title="Active alerts" aside={alerts.data && <Count value={alerts.data.length} />}>
            {alerts.isError ? (
              <p className="px-4 py-3 text-ink-2">{alerts.error.message}</p>
            ) : !alerts.data || !network.data ? (
              <div className="flex flex-col gap-2 p-4">
                <Skeleton className="h-12" />
                <Skeleton className="h-12" />
              </div>
            ) : (
              <AlertList alerts={alerts.data} network={network.data} onSelectReach={selectReach} />
            )}
          </Collapsible>

          <Collapsible title="River system" aside={<span className="text-meta font-normal text-ink-2">upstream at top</span>}>
            {network.data && (risks.data || risks.isError) && (states.data || states.isError) ? (
              <RiverSchematic
                network={network.data}
                risks={risks.data ?? []}
                states={states.data ?? []}
                selectedReachId={selectedReachId}
                selectedNodeId={selectedNodeId}
                onSelectReach={selectReach}
                onSelectNode={selectNode}
              />
            ) : (
              <div className="flex flex-col gap-2 p-4">
                {Array.from({ length: 8 }, (_, i) => (
                  <Skeleton key={i} className="h-8" />
                ))}
              </div>
            )}
          </Collapsible>
        </aside>
        <RailResizeHandle width={railWidth} onChange={setRailWidth} />
      </div>

      <div className="flex min-h-0 min-w-0 flex-col">
        {gaugeOffNode && (
          <SimulationBar
            stationName={gaugeOffNode.name}
            affectedNames={affectedBelow.map((station) => station.name)}
            onReset={() => switchGaugeOff(null)}
          />
        )}
        <div className="relative min-h-0 flex-1">
          {network.data && (risks.data || risks.isError) ? (
            <>
              {/* If risk can't be loaded, every reach is drawn as "not assessed" and the message says why. */}
              <RiverMap
                network={network.data}
                risks={risks.data ?? []}
                water={showWater && water.data ? water.data : null}
                selectedReachId={selectedReachId}
                selectedNodeId={selectedNodeId}
                gaugeOff={gaugeOff}
                affectedNodeIds={affectedBelow.map((station) => station.node_id)}
                onSelectReach={selectReach}
                onSelectNode={selectNode}
              />
              <div className="absolute top-3 left-3 z-10 max-h-[calc(100%-4rem)] w-64 overflow-y-auto rounded-panel border border-rule bg-sheet">
                {risks.isError && (
                  <p role="alert" className="border-b border-rule px-4 py-2">
                    Risk levels could not be loaded. {risks.error.message}
                  </p>
                )}
                <label className="flex cursor-pointer items-center gap-2 px-4 py-2">
                  <input
                    type="checkbox"
                    checked={showWater}
                    onChange={(event) => setShowWater(event.target.checked)}
                    className="accent-channel"
                  />
                  Show satellite flood water
                </label>
                {switchableGauges.length > 0 && (
                  <MapGaugeSwitches gauges={switchableGauges} gaugeOff={gaugeOff} onChange={switchGaugeOffFromMap} />
                )}
                <Collapsible title="Key" defaultOpen={false}>
                  <MapKey risks={risks.data ?? []} reachCount={network.data.reaches.length} />
                </Collapsible>
              </div>
            </>
          ) : (
            <Skeleton className="size-full rounded-none" />
          )}

          {selectedReach && nodes && day && (
            <ReachPanel
              key={selectedReach.id}
              reach={selectedReach}
              name={reachName(selectedReach, nodes)}
              fromNode={nodes.get(selectedReach.from_node_id)!}
              risk={risks.data?.find((r) => r.reach_id === selectedReach.id)}
              state={stateOf(selectedReach.from_node_id)}
              day={day}
              gaugeOff={gaugeOff}
              onClose={closePanel}
            />
          )}
          {selectedNode && day && (
            <StationPanel
              key={selectedNode.id}
              node={selectedNode}
              state={stateOf(selectedNode.id)}
              day={day}
              canSwitchOff={simulatedGauges.data?.includes(selectedNode.id) ?? false}
              gaugeOff={gaugeOffNode ?? null}
              gaugeOffReport={report}
              gaugeOffError={gaugeOffReport.error}
              onGaugeOffChange={switchGaugeOff}
              onSelectNode={selectNode}
              onClose={closePanel}
            />
          )}
        </div>
        {timeline.data && day && <TimeSlider timeline={timeline.data} day={day} onChange={changeDay} />}
      </div>
    </div>
  );
}

/** The day from the URL if the timeline covers it, otherwise the opening day, otherwise the latest day. */
function dayWithin(timeline: Timeline, dayFromUrl: string | null): string {
  const isCovered = (day: string | null) => day !== null && day >= timeline.first_day && day <= timeline.last_day;
  return [dayFromUrl, OPENING_DAY].find(isCovered) ?? timeline.last_day;
}

function Count({ value }: { value: number }) {
  return (
    <span className="min-w-6 rounded-control bg-deep px-1.5 text-center text-meta font-semibold text-deep-ink tabular-nums">
      {value}
    </span>
  );
}

/** Shown when the backend can't be reached: say what happened and what to do, with no invented data. */
function ApiUnavailable({ message }: { message: string }) {
  return (
    <div className="mx-auto flex max-w-xl flex-col gap-2 px-4 py-16">
      <h2 className="text-page font-semibold">No river data to show</h2>
      <p>{message}</p>
      <p className="text-ink-2">
        Start the Darya API (see <code className="font-medium text-ink">apps/backend/CLAUDE.md</code>). To preview the
        dashboard with made-up values instead, set{" "}
        <code className="font-medium text-ink">NEXT_PUBLIC_USE_SAMPLE_DATA=true</code> in{" "}
        <code className="font-medium text-ink">apps/frontend/.env.local</code> and restart the dev server.
      </p>
    </div>
  );
}

export function DashboardSkeleton() {
  return (
    <div className="grid min-h-0 flex-1" style={{ gridTemplateColumns: `${RAIL_WIDTH.default}px 1fr` }}>
      <div className="flex flex-col gap-2 border-r border-rule bg-shallows p-4">
        <Skeleton className="h-6 w-40" />
        <Skeleton className="h-12" />
        <Skeleton className="h-12" />
      </div>
      <Skeleton className="size-full rounded-none" />
    </div>
  );
}
