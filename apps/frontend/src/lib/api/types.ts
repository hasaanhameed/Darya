// Response shapes the dashboard expects from the FastAPI backend.
// Hand-written until the backend publishes /openapi.json (ADR-012); then they are replaced by the generated client.
// Units follow the source and are part of every field name. Timestamps are ISO 8601 in UTC.

export type RiskCategory = "normal" | "low" | "medium" | "high" | "very_high" | "exceptional";

export type NodeType = "dam" | "barrage" | "headworks" | "gauge" | "confluence";

/** PMD-FFD discharge limits for a site, in thousands of cusecs. Some sites have no Exceptional limit. */
export interface FloodLimits {
  low_kcfs: number;
  medium_kcfs: number;
  high_kcfs: number;
  very_high_kcfs: number;
  exceptional_kcfs: number | null;
}

export interface RiverNode {
  id: string; // stable slug, e.g. "tarbela"
  name: string;
  river: string;
  type: NodeType;
  lat: number;
  lon: number;
  flood_limits: FloodLimits | null; // null when FFD publishes no limits for the site
  flow_note: string | null; // what to know before reading this site's flow, e.g. it covers only a power channel
}

/** The stretch of river between two consecutive nodes, running upstream to downstream. */
export interface Reach {
  id: string; // e.g. "taunsa_guddu"
  river: string;
  from_node_id: string;
  to_node_id: string;
  // The river's course as [longitude, latitude] points. A tributary's path ends where it joins the bigger river.
  path: [number, number][];
}

export interface RiverNetwork {
  nodes: RiverNode[];
  reaches: Reach[];
}

/** The first and last day the dashboard can show. */
export interface Timeline {
  first_day: string;
  last_day: string;
}

/** Measured by a gauge, from a river model such as GloFAS, or Darya's estimate for a switched-off gauge. */
export type ReadingKind = "measured" | "modelled" | "estimated";

/** One value with its provenance. */
export interface Reading {
  value: number;
  // A date ("2026-10-17") for daily reports such as WAPDA's, otherwise a UTC timestamp.
  observed_at: string;
  source: string;
  kind: ReadingKind;
}

/** The latest known values at a node on the selected day (twin state). */
export interface NodeState {
  node_id: string;
  inflow_cfs: Reading | null;
  outflow_cfs: Reading | null;
  level_ft: Reading | null;
}

/**
 * Risk for a reach on the selected day, plus the forecast peak over the next 3 days.
 * A reach with no flow reading or no FFD limits is left out of the list: it is "not assessed", never Normal.
 */
export interface ReachRisk {
  reach_id: string;
  category: RiskCategory;
  peak_category: RiskCategory;
  peak_on: string; // date of the forecast peak
  // The uncertainty range of the peak, as categories.
  peak_range_low: RiskCategory;
  peak_range_high: RiskCategory;
  reasons: string[];
  based_on: ReadingKind;
  assessed_at: string;
}

export interface DailyFlow {
  date: string;
  flow_cfs: number;
}

/**
 * How the forecast scored at one lead on past flood seasons it was not trained on.
 * pnse = 1 - SSE(forecast) / SSE(no change from the last reading): 0 is as good as no change, 1 is perfect.
 */
export interface ForecastSkill {
  lead_days: number;
  pnse: number;
  seasons: number;
  days: number;
  range_coverage: number; // share of days whose outcome fell inside the 80% range
  flood_range_coverage: number | null; // the same, on days at or above the site's Low limit
}

/** Flow and rainfall at a node around the selected day. */
export interface NodeSeries {
  node_id: string;
  observed: DailyFlow[]; // up to and including the selected day
  forecast: { date: string; flow_cfs: number; low_cfs: number; high_cfs: number }[]; // issued on the selected day
  // What the flow turned out to be on the forecast days. Empty when those days haven't happened yet.
  outcome: DailyFlow[];
  kind: ReadingKind;
  model: string;
  issued_at: string;
  rainfall: { date: string; rainfall_mm: number }[]; // averaged over the node's local catchment
  rainfall_source: string;
  skill: ForecastSkill[]; // empty where there is no forecast
}

/** Water seen in a reach on one satellite pass. */
export interface ReachWater {
  reach_id: string;
  acquired_at: string;
  flood_area_km2: number; // water outside the normal river
  normal_water_km2: number;
  covered_fraction: number; // share of the reach the pass saw, 0 to 1
  source: string;
}

export interface Alert {
  id: string;
  reach_id: string;
  category: RiskCategory;
  message: string;
  status: "active" | "closed";
  issued_at: string;
}

/** A gauge next to the switched-off one, which the estimate can still read. */
export interface NeighbourReading {
  node_id: string;
  name: string;
  position: "upstream" | "downstream";
  inflow_cfs: number | null;
}

/** What Darya puts in place of a switched-off gauge, next to the real reading it was not shown. */
export interface GaugeEstimate {
  flow_cfs: number;
  low_cfs: number; // 80% range
  high_cfs: number;
  measured_cfs: number | null;
  typical_error_pct: number; // median over past flood seasons the estimate was not trained on
  high_flow_bias_pct: number; // on the highest 10% of days; below 0 is too low
  seasons: number;
  gauges_used: number;
  neighbours: NeighbourReading[];
}

/** One forecast day with the gauge on, with Darya's estimate, and with the gauge's long-term average instead. */
export interface AffectedForecast {
  lead_days: number;
  date: string;
  gauge_on_cfs: number;
  estimated_cfs: number;
  average_fill_cfs: number;
  outcome_cfs: number | null;
  gauge_on_error_pct: number; // typical errors over past flood seasons
  estimated_error_pct: number;
  average_fill_error_pct: number;
}

export interface AffectedStation {
  node_id: string;
  name: string;
  forecast: AffectedForecast[]; // empty on days without a forecast
}

/** What switching one gauge off does on one day (ADR-056). */
export interface GaugeOffReport {
  gauge_id: string;
  estimate: GaugeEstimate | null;
  affected: AffectedStation[]; // the gauge itself first, then the stations directly below it
}
