"use client";

import { keepPreviousData, skipToken, useQuery } from "@tanstack/react-query";

import { apiGet } from "@/lib/api/client";
import type {
  Alert,
  GaugeOffReport,
  NodeSeries,
  NodeState,
  ReachRisk,
  ReachWater,
  RiverNetwork,
  Timeline,
} from "@/lib/api/types";

export function useNetwork() {
  return useQuery({
    queryKey: ["network"],
    queryFn: () => apiGet<RiverNetwork>("/network"),
    staleTime: Infinity, // the river graph rarely changes
  });
}

export function useTimeline() {
  return useQuery({ queryKey: ["timeline"], queryFn: () => apiGet<Timeline>("/timeline") });
}

/**
 * Data for one day. Waits until the day is known, and keeps showing the previous day while the next one
 * loads, so the map doesn't flash when the slider moves.
 */
function useDayQuery<T>(path: string, day: string | null) {
  const separator = path.includes("?") ? "&" : "?";
  return useQuery({
    queryKey: [path, day],
    queryFn: day ? () => apiGet<T>(`${path}${separator}day=${day}`) : skipToken,
    placeholderData: keepPreviousData,
    staleTime: Infinity, // the replay's past days never change, so each is fetched once
  });
}

/** The same path, as it looks with one gauge switched off (ADR-056). */
function withGaugeOff(path: string, gaugeOff: string | null): string {
  if (!gaugeOff) return path;
  return `${path}${path.includes("?") ? "&" : "?"}gauge_off=${gaugeOff}`;
}

export function useNodeStates(day: string | null, gaugeOff: string | null) {
  return useDayQuery<NodeState[]>(withGaugeOff("/state", gaugeOff), day);
}

export function useReachRisks(day: string | null, gaugeOff: string | null) {
  return useDayQuery<ReachRisk[]>(withGaugeOff("/risk", gaugeOff), day);
}

export function useActiveAlerts(day: string | null, gaugeOff: string | null) {
  return useDayQuery<Alert[]>(withGaugeOff("/alerts?status=active", gaugeOff), day);
}

/** The gauges that can be switched off in a simulation. */
export function useSimulatedGauges() {
  return useQuery({ queryKey: ["gauge-off"], queryFn: () => apiGet<string[]>("/gauge-off") });
}

/** How the switched-off gauge is estimated on one day, and which forecasts that changes. */
export function useGaugeOffReport(gaugeOff: string | null, day: string | null) {
  return useDayQuery<GaugeOffReport>(`/gauge-off/${gaugeOff}`, gaugeOff ? day : null);
}

/** The latest satellite pass over every reach. */
export function useLatestWater(day: string | null) {
  return useDayQuery<ReachWater[]>("/water", day);
}

/** Every satellite pass over one reach, oldest first. */
export function useReachWater(reachId: string, day: string) {
  return useDayQuery<ReachWater[]>(`/reaches/${reachId}/water`, day);
}

export function useNodeSeries(nodeId: string, day: string, gaugeOff: string | null) {
  return useDayQuery<NodeSeries>(withGaugeOff(`/nodes/${nodeId}/series`, gaugeOff), day);
}
