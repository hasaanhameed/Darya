"use client";

import { keepPreviousData, skipToken, useQuery } from "@tanstack/react-query";

import { apiGet } from "@/lib/api/client";
import type {
  Alert,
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
  });
}

export function useNodeStates(day: string | null) {
  return useDayQuery<NodeState[]>("/state", day);
}

export function useReachRisks(day: string | null) {
  return useDayQuery<ReachRisk[]>("/risk", day);
}

export function useActiveAlerts(day: string | null) {
  return useDayQuery<Alert[]>("/alerts?status=active", day);
}

/** The latest satellite pass over every reach. */
export function useLatestWater(day: string | null) {
  return useDayQuery<ReachWater[]>("/water", day);
}

/** Every satellite pass over one reach, oldest first. */
export function useReachWater(reachId: string, day: string) {
  return useDayQuery<ReachWater[]>(`/reaches/${reachId}/water`, day);
}

export function useNodeSeries(nodeId: string, day: string) {
  return useDayQuery<NodeSeries>(`/nodes/${nodeId}/series`, day);
}
