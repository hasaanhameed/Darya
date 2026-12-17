// SAMPLE DATA FOR LOCAL DEVELOPMENT ONLY.
// Used when NEXT_PUBLIC_USE_SAMPLE_DATA=true, while the backend has no endpoints. The UI shows a
// "Sample data, not live" banner whenever it is on.
// - Node list, coordinates and FFD flood limits come from docs/DATA.md.
// - The river graph comes from docs/ARCHITECTURE.md.
// - River shapes are real: the `reaches` table (HydroRIVERS, ADR-025), simplified to about 500 m.
// - Every flow, level, forecast, rainfall, flood area, reason and alert below is MADE UP: an invented flood
//   that moves down the rivers over the 30 days ending today. It does not copy any real flood.

import type {
  Alert,
  FloodLimits,
  NodeSeries,
  NodeState,
  NodeType,
  Reach,
  ReachRisk,
  ReachWater,
  ReadingKind,
  RiverNetwork,
  RiverNode,
  Timeline,
} from "@/lib/api/types";
import sampleReachPaths from "@/lib/api/sampleReachPaths.json";
import { addDays, daysBetween, formatDay } from "@/lib/format/time";
import { categoryForFlow, riskRank, RISK_LABEL } from "@/lib/risk/categories";

function limits(
  low: number,
  medium: number,
  high: number,
  very_high: number,
  exceptional: number | null,
): FloodLimits {
  return { low_kcfs: low, medium_kcfs: medium, high_kcfs: high, very_high_kcfs: very_high, exceptional_kcfs: exceptional };
}

const UPPER_INDUS = limits(250, 375, 500, 650, 800);
const GUDDU_SUKKUR = limits(200, 350, 500, 700, 900);
const CHENAB_HEADWORKS = limits(100, 150, 200, 400, 600);
const MANGLA_RASUL = limits(75, 110, 150, 225, 300);
const SUTLEJ = limits(50, 80, 120, 175, 225);

function node(
  id: string,
  name: string,
  river: string,
  type: NodeType,
  lat: number,
  lon: number,
  flood_limits: FloodLimits | null,
  flow_note: string | null = null,
): RiverNode {
  return { id, name, river, type, lat, lon, flood_limits, flow_note };
}

const NODES: RiverNode[] = [
  node("tarbela", "Tarbela", "Indus", "dam", 34.09, 72.69, UPPER_INDUS),
  node("ghazi_barotha", "Ghazi Barotha", "Indus", "barrage", 33.98, 72.65, null, "This is the power channel only, not the whole river."),
  node("jinnah", "Jinnah", "Indus", "barrage", 32.92, 71.52, UPPER_INDUS),
  node("chashma", "Chashma", "Indus", "barrage", 32.43, 71.38, UPPER_INDUS),
  node("taunsa", "Taunsa", "Indus", "barrage", 30.51, 70.85, UPPER_INDUS),
  node("guddu", "Guddu", "Indus", "barrage", 28.42, 69.71, GUDDU_SUKKUR),
  node("sukkur", "Sukkur", "Indus", "barrage", 27.68, 68.85, GUDDU_SUKKUR),
  node("kotri", "Kotri", "Indus", "barrage", 25.44, 68.32, limits(200, 300, 450, 650, 800)),
  node("warsak", "Warsak", "Kabul", "dam", 34.17, 71.36, limits(40, 60, 100, 150, null)),
  node("nowshera", "Nowshera", "Kabul", "gauge", 34.01, 71.98, limits(60, 90, 140, 200, null)),
  node("mangla", "Mangla", "Jhelum", "dam", 33.14, 73.64, MANGLA_RASUL),
  node("rasul", "Rasul", "Jhelum", "barrage", 32.68, 73.52, MANGLA_RASUL),
  node("marala", "Marala", "Chenab", "headworks", 32.67, 74.46, CHENAB_HEADWORKS),
  node("khanki", "Khanki", "Chenab", "headworks", 32.41, 73.97, CHENAB_HEADWORKS),
  node("qadirabad", "Qadirabad", "Chenab", "headworks", 32.32, 73.69, CHENAB_HEADWORKS),
  node("trimmu", "Trimmu", "Chenab", "headworks", 31.14, 72.15, limits(150, 200, 300, 450, 600)),
  node("balloki", "Balloki", "Ravi", "headworks", 31.22, 73.86, limits(40, 65, 90, 135, 180)),
  node("sidhnai", "Sidhnai", "Ravi", "headworks", 30.6, 72.1, limits(30, 46, 60, 90, 130)),
  node("sulemanki", "Sulemanki", "Sutlej", "headworks", 30.38, 73.87, SUTLEJ),
  node("islam", "Islam", "Sutlej", "headworks", 29.83, 72.55, SUTLEJ),
  node("panjnad", "Panjnad", "Panjnad", "headworks", 29.35, 71.02, limits(150, 250, 400, 550, 700)),
];

const REACH_PATHS = sampleReachPaths as unknown as Record<string, [number, number][]>;

function reach(river: string, from: string, to: string): Reach {
  const id = `${from}_${to}`;
  return { id, river, from_node_id: from, to_node_id: to, path: REACH_PATHS[id] };
}

const REACHES: Reach[] = [
  reach("Indus", "tarbela", "ghazi_barotha"),
  reach("Indus", "ghazi_barotha", "jinnah"),
  reach("Indus", "jinnah", "chashma"),
  reach("Indus", "chashma", "taunsa"),
  reach("Indus", "taunsa", "guddu"),
  reach("Indus", "guddu", "sukkur"),
  reach("Indus", "sukkur", "kotri"),
  reach("Kabul", "warsak", "nowshera"),
  reach("Kabul", "nowshera", "jinnah"),
  reach("Jhelum", "mangla", "rasul"),
  reach("Jhelum", "rasul", "trimmu"),
  reach("Chenab", "marala", "khanki"),
  reach("Chenab", "khanki", "qadirabad"),
  reach("Chenab", "qadirabad", "trimmu"),
  reach("Chenab", "trimmu", "panjnad"),
  reach("Ravi", "balloki", "sidhnai"),
  reach("Ravi", "sidhnai", "panjnad"),
  reach("Sutlej", "sulemanki", "islam"),
  reach("Sutlej", "islam", "panjnad"),
  reach("Panjnad", "panjnad", "guddu"),
];

const LAST_DAY_INDEX = 29;

/** A made-up flood wave at one node: flow rises from `base` to `peak` (thousand cusecs) on day `peakDay`. */
interface FloodWave {
  base: number;
  peak: number;
  peakDay: number;
}

// Islam is left out on purpose, so the "no reading" state can be seen.
const WAVES: Record<string, FloodWave> = {
  tarbela: { base: 160, peak: 300, peakDay: 14 },
  ghazi_barotha: { base: 56, peak: 61, peakDay: 14 },
  jinnah: { base: 190, peak: 420, peakDay: 16 },
  chashma: { base: 195, peak: 455, peakDay: 17 },
  taunsa: { base: 190, peak: 540, peakDay: 20 },
  guddu: { base: 170, peak: 690, peakDay: 28 },
  sukkur: { base: 160, peak: 790, peakDay: 32 },
  kotri: { base: 110, peak: 520, peakDay: 35 },
  warsak: { base: 24, peak: 64, peakDay: 13 },
  nowshera: { base: 38, peak: 118, peakDay: 14 },
  mangla: { base: 30, peak: 58, peakDay: 12 },
  rasul: { base: 28, peak: 81, peakDay: 13 },
  marala: { base: 45, peak: 240, peakDay: 15 },
  khanki: { base: 44, peak: 226, peakDay: 16 },
  qadirabad: { base: 42, peak: 218, peakDay: 17 },
  trimmu: { base: 70, peak: 285, peakDay: 20 },
  balloki: { base: 15, peak: 52, peakDay: 17 },
  sidhnai: { base: 11, peak: 34, peakDay: 19 },
  sulemanki: { base: 20, peak: 61, peakDay: 18 },
  panjnad: { base: 90, peak: 390, peakDay: 23 },
};

// The stations WAPDA reports on. The others will use modelled flow until measured data is found (docs/DATA.md).
const WAPDA_NODES = new Set(["tarbela", "ghazi_barotha", "jinnah", "chashma", "warsak", "mangla"]);

// Made-up reservoir levels for the two big dams: level on the first day and rise per day.
const LEVELS_FT: Record<string, { start: number; rise: number }> = {
  tarbela: { start: 1521, rise: 0.9 },
  mangla: { start: 1214, rise: 0.8 },
};

// Made-up flood area at the peak of the wave. Reaches not listed flood much less.
const PEAK_FLOOD_AREA_KM2: Record<string, number> = {
  taunsa_guddu: 780,
  guddu_sukkur: 960,
  sukkur_kotri: 1700,
  panjnad_guddu: 420,
};
const DEFAULT_PEAK_FLOOD_AREA_KM2 = 140;
const DAYS_BETWEEN_PASSES = 6;

/** Today's date in Pakistan, as "YYYY-MM-DD". */
function todayInPkt(): string {
  return new Date(Date.now() + 5 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

const FIRST_DAY = addDays(todayInPkt(), -LAST_DAY_INDEX);
const nodesById = new Map(NODES.map((n) => [n.id, n]));

function dateOf(dayIndex: number): string {
  return addDays(FIRST_DAY, dayIndex);
}

/** How far the flood wave has risen at a node: 0 is normal flow, 1 is the peak. It rises faster than it falls. */
function waveHeight(wave: FloodWave, dayIndex: number): number {
  const width = dayIndex < wave.peakDay ? 5 : 8;
  return Math.exp(-(((dayIndex - wave.peakDay) / width) ** 2));
}

function flowCfs(nodeId: string, dayIndex: number): number {
  const wave = WAVES[nodeId];
  const ripple = 1 + 0.015 * Math.sin(dayIndex * 1.7 + wave.peakDay);
  return Math.round((wave.base + (wave.peak - wave.base) * waveHeight(wave, dayIndex)) * ripple * 1000);
}

function kindOf(nodeId: string): ReadingKind {
  return WAPDA_NODES.has(nodeId) ? "measured" : "modelled";
}

function buildForecast(nodeId: string, dayIndex: number): NodeSeries["forecast"] {
  const now = flowCfs(nodeId, dayIndex);
  return [1, 2, 3].map((lead) => {
    // The sample forecast sees only most of the coming change, so it is close but never perfect.
    const flow_cfs = Math.round(now + (flowCfs(nodeId, dayIndex + lead) - now) * 0.75);
    const spread = 0.05 * lead;
    return {
      date: dateOf(dayIndex + lead),
      flow_cfs,
      low_cfs: Math.round(flow_cfs * (1 - spread)),
      high_cfs: Math.round(flow_cfs * (1 + spread)),
    };
  });
}

function buildState(dayIndex: number): NodeState[] {
  const observed_at = dateOf(dayIndex);
  return NODES.map((n) => {
    if (!(n.id in WAVES)) return { node_id: n.id, inflow_cfs: null, outflow_cfs: null, level_ft: null };
    const kind = kindOf(n.id);
    const source = kind === "measured" ? "WAPDA (sample)" : "GloFAS (sample)";
    const inflow = flowCfs(n.id, dayIndex);
    const level = LEVELS_FT[n.id];
    return {
      node_id: n.id,
      inflow_cfs: { value: inflow, observed_at, source, kind },
      // GloFAS gives one flow per site, so only WAPDA stations have an outflow.
      outflow_cfs: kind === "measured" ? { value: Math.round(inflow * 0.96), observed_at, source, kind } : null,
      level_ft: level ? { value: level.start + level.rise * dayIndex, observed_at, source, kind } : null,
    };
  });
}

function buildSeries(nodeId: string, dayIndex: number): NodeSeries {
  const hasFlow = nodeId in WAVES;
  const pastDays = Array.from({ length: 14 }, (_, i) => dayIndex - 13 + i);
  const flowOn = (day: number) => ({ date: dateOf(day), flow_cfs: flowCfs(nodeId, day) });
  // Rain falls about four days before the flood peak.
  const rainDay = (WAVES[nodeId]?.peakDay ?? 16) - 4;
  return {
    node_id: nodeId,
    observed: hasFlow ? pastDays.map(flowOn) : [],
    forecast: hasFlow ? buildForecast(nodeId, dayIndex) : [],
    outcome: hasFlow ? [1, 2, 3].map((lead) => dayIndex + lead).filter((day) => day <= LAST_DAY_INDEX).map(flowOn) : [],
    kind: kindOf(nodeId),
    model: "sample curve",
    issued_at: `${dateOf(dayIndex)}T03:00:00Z`,
    rainfall: pastDays.map((day) => ({
      date: dateOf(day),
      rainfall_mm: 34 * Math.exp(-(((day - rainDay) / 2.2) ** 2)) + 2 * Math.abs(Math.sin(day * 2.3)),
    })),
    rainfall_source: "GPM IMERG (sample)",
    skill: [],
  };
}

function buildRisk(dayIndex: number): ReachRisk[] {
  return REACHES.flatMap((r) => {
    const from = nodesById.get(r.from_node_id)!;
    const lim = from.flood_limits;
    if (!lim || !(from.id in WAVES)) return []; // not assessed

    const now = flowCfs(from.id, dayIndex);
    const peak = buildForecast(from.id, dayIndex).reduce((a, b) => (b.flow_cfs > a.flow_cfs ? b : a));
    const category = categoryForFlow(now / 1000, lim);
    const peak_category = categoryForFlow(peak.flow_cfs / 1000, lim);

    const reasons: string[] = [];
    const change = now / flowCfs(from.id, dayIndex - 3) - 1;
    if (Math.abs(change) >= 0.05) {
      reasons.push(`Flow at ${from.name} ${change > 0 ? "rose" : "fell"} ${Math.round(Math.abs(change) * 100)}% in 3 days.`);
    }
    if (riskRank(peak_category) > riskRank(category)) {
      reasons.push(`The forecast passes the ${RISK_LABEL[peak_category]} limit for ${from.name}.`);
    } else if (category !== "normal") {
      reasons.push(`Flow is above the ${RISK_LABEL[category]} limit for ${from.name}.`);
    }
    return [
      {
        reach_id: r.id,
        category,
        peak_category,
        peak_on: peak.date,
        peak_range_low: categoryForFlow(peak.low_cfs / 1000, lim),
        peak_range_high: categoryForFlow(peak.high_cfs / 1000, lim),
        reasons,
        based_on: kindOf(from.id),
        assessed_at: `${dateOf(dayIndex)}T03:00:00Z`,
      },
    ];
  });
}

function buildAlerts(dayIndex: number): Alert[] {
  return buildRisk(dayIndex)
    .filter((risk) => riskRank(risk.peak_category) > riskRank(risk.category))
    .map((risk) => ({
      id: `sample-${risk.reach_id}`,
      reach_id: risk.reach_id,
      category: risk.peak_category,
      message: `Forecast to reach ${RISK_LABEL[risk.peak_category]} by ${formatDay(risk.peak_on)}.`,
      status: "active",
      issued_at: risk.assessed_at,
    }));
}

/** Every satellite pass over a reach up to the selected day, oldest first. */
function buildPasses(reach: Reach, dayIndex: number): ReachWater[] {
  const wave = WAVES[reach.from_node_id];
  if (!wave) return [];
  const peakArea = PEAK_FLOOD_AREA_KM2[reach.id] ?? DEFAULT_PEAK_FLOOD_AREA_KM2;
  const passes: ReachWater[] = [];
  for (let day = 1; day <= dayIndex; day += DAYS_BETWEEN_PASSES) {
    passes.push({
      reach_id: reach.id,
      acquired_at: `${dateOf(day)}T01:20:00Z`,
      flood_area_km2: Math.round(peakArea * (0.06 + 0.94 * waveHeight(wave, day))),
      normal_water_km2: Math.round(peakArea * 0.18 + 30),
      covered_fraction: 0.96,
      source: "Sentinel-1 (sample)",
    });
  }
  return passes;
}

/** Answers the same paths as the planned API (README.md). `day` picks the day to show, the last one by default. */
export function sampleResponse(pathAndQuery: string): unknown {
  const url = new URL(pathAndQuery, "http://sample");
  const day = url.searchParams.get("day");
  const dayIndex = day ? daysBetween(FIRST_DAY, day) : LAST_DAY_INDEX;

  if (url.pathname === "/timeline") {
    return { first_day: FIRST_DAY, last_day: dateOf(LAST_DAY_INDEX) } satisfies Timeline;
  }
  if (url.pathname === "/network") return { nodes: NODES, reaches: REACHES } satisfies RiverNetwork;
  if (url.pathname === "/state") return buildState(dayIndex);
  if (url.pathname === "/risk") return buildRisk(dayIndex);
  if (url.pathname === "/alerts") return buildAlerts(dayIndex);
  if (url.pathname === "/gauge-off") return []; // the simulation needs real data
  if (url.pathname === "/water") return REACHES.flatMap((r) => buildPasses(r, dayIndex).slice(-1));

  const series = url.pathname.match(/^\/nodes\/([^/]+)\/series$/);
  if (series) return buildSeries(series[1], dayIndex);
  const water = url.pathname.match(/^\/reaches\/([^/]+)\/water$/);
  const reachForWater = REACHES.find((r) => r.id === water?.[1]);
  if (reachForWater) return buildPasses(reachForWater, dayIndex);

  throw new Error(`No sample data for ${pathAndQuery}`);
}
