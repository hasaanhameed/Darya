"use client";

import "maplibre-gl/dist/maplibre-gl.css";

import { setWorkerUrl, type ExpressionSpecification, type VectorTileSource } from "maplibre-gl";
import { useEffect, useMemo, useRef, useState } from "react";
import Map, {
  AttributionControl,
  Layer,
  Marker,
  Source,
  type ErrorEvent,
  type MapEvent,
  type MapLayerMouseEvent,
} from "react-map-gl/maplibre";

import { NodeShape } from "@/components/map/NodeMarker";
import type { ReachRisk, ReachWater, RiverNetwork } from "@/lib/api/types";
import { NOT_ASSESSED_COLOR, RISK_COLOR } from "@/lib/risk/categories";

// MapLibre finds its worker file relative to its own location, which breaks once bundled.
// Point it at the file explicitly so the bundler ships it.
setWorkerUrl(new URL("maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url).href);

// Muted, free basemap with no API key (ADR-010).
const BASEMAP_STYLE = "https://tiles.openfreemap.org/styles/positron";
// The source inside that style with the borders, water and place names.
const BASEMAP_SOURCE_ID = "openmaptiles";
const BASEMAP_SOURCE_URL = "https://tiles.openfreemap.org/planet";
const BASEMAP_RETRY_MS = 3000;

// Node names appear once the map is zoomed in enough for them not to overlap.
const LABEL_MIN_ZOOM = 6.5;

// Opens framed on the prototype river network (Tarbela in the north to Kotri in the south).
const NETWORK_BOUNDS: [[number, number], [number, number]] = [
  [67.6, 24.9],
  [75.0, 34.6],
];

// Copies of the map-land and map-water tokens in globals.css (MapLibre can't read CSS variables).
const MAP_LAND = "#d3d0c0";
const MAP_WATER = "#9dbfd6";
// Copies of the flood and sheet tokens. Flood water is solid: a see-through line turns blotchy at river bends.
const FLOOD_WATER = "#82accb";
const LINE_EDGE = "#fafaf8";
// Country borders, dark enough to read on map-land.
const COUNTRY_BORDER = "#85847a";

const LINE_WIDTH: ExpressionSpecification = ["case", ["get", "selected"], 6, 4];
const LINE_EDGE_WIDTH: ExpressionSpecification = ["case", ["get", "selected"], 9, 7];

/**
 * Tint the near-white Positron basemap: one warm land color, blue water, clear borders, faded place names.
 * Rivers, nodes and risk colors stay the strongest thing on the map.
 */
function tintBasemap(event: MapEvent) {
  const map = event.target;
  for (const layer of map.getStyle().layers) {
    if (layer.type === "background") map.setPaintProperty(layer.id, "background-color", MAP_LAND);
    if (layer.type === "fill") {
      map.setPaintProperty(layer.id, "fill-color", layer.id.startsWith("water") ? MAP_WATER : MAP_LAND);
    }
    if (layer.type === "line" && layer.id.startsWith("waterway")) map.setPaintProperty(layer.id, "line-color", MAP_WATER);
    if (layer.id === "boundary_2" || layer.id === "boundary_disputed") {
      map.setPaintProperty(layer.id, "line-color", COUNTRY_BORDER);
    }
    if (layer.type === "symbol") map.setPaintProperty(layer.id, "text-opacity", 0.7);
  }
}

interface RiverMapProps {
  network: RiverNetwork;
  risks: ReachRisk[];
  /** The latest satellite pass per reach. */
  water: ReachWater[];
  selectedReachId: string | null;
  selectedNodeId: string | null;
  /** The station switched off in the simulation, and the stations whose forecast that changes. */
  gaugeOff: string | null;
  affectedNodeIds: string[];
  onSelectReach: (reachId: string) => void;
  onSelectNode: (nodeId: string) => void;
}

/** Width of the flood water band. It grows with the square root, so a huge flood doesn't hide the map. */
function floodBandWidth(flood_area_km2: number): number {
  return 5 + Math.sqrt(flood_area_km2) * 0.8;
}

export default function RiverMap({
  network,
  risks,
  water,
  selectedReachId,
  selectedNodeId,
  gaugeOff,
  affectedNodeIds,
  onSelectReach,
  onSelectNode,
}: RiverMapProps) {
  const [cursor, setCursor] = useState("");
  const [zoom, setZoom] = useState(0);

  // Next.js keeps this page hidden, not unmounted, while another page is open. Coming back builds a new map but
  // leaves the markers on the old one, so a new key on leaving makes the map and markers start again together.
  const [mapKey, setMapKey] = useState(0);
  useEffect(() => () => setMapKey((key) => key + 1), []);

  // MapLibre never asks again for a basemap file that failed, so one dropped request would leave the map blank.
  const basemapRetry = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(basemapRetry.current), []);

  function retryBasemap(event: ErrorEvent) {
    console.error(event.error);
    const map = event.target;
    const styleFailed = !map.getStyle();
    const sourceFailed = "sourceId" in event && event.sourceId === BASEMAP_SOURCE_ID;
    if (!styleFailed && !sourceFailed) return;

    clearTimeout(basemapRetry.current);
    basemapRetry.current = setTimeout(() => {
      if (styleFailed) setMapKey((key) => key + 1);
      else map.getSource<VectorTileSource>(BASEMAP_SOURCE_ID)?.setUrl(BASEMAP_SOURCE_URL);
    }, BASEMAP_RETRY_MS);
  }

  const reachLines = useMemo(() => {
    const riskByReach = new globalThis.Map(risks.map((r) => [r.reach_id, r]));
    const waterByReach = new globalThis.Map(water.map((w) => [w.reach_id, w]));
    return {
      type: "FeatureCollection" as const,
      features: network.reaches.map((reach) => {
        const risk = riskByReach.get(reach.id);
        const reachWater = waterByReach.get(reach.id);
        return {
          type: "Feature" as const,
          properties: {
            id: reach.id,
            color: risk ? RISK_COLOR[risk.category] : NOT_ASSESSED_COLOR,
            modelled: risk !== undefined && risk.based_on !== "measured",
            selected: reach.id === selectedReachId,
            floodWidth: reachWater ? floodBandWidth(reachWater.flood_area_km2) : 0,
          },
          geometry: { type: "LineString" as const, coordinates: reach.path },
        };
      }),
    };
  }, [network, risks, water, selectedReachId]);

  function handleClick(event: MapLayerMouseEvent) {
    const reachId = event.features?.[0]?.properties?.id;
    if (typeof reachId === "string") onSelectReach(reachId);
  }

  return (
    <Map
      key={mapKey}
      initialViewState={{ bounds: NETWORK_BOUNDS, fitBoundsOptions: { padding: 32 } }}
      mapStyle={BASEMAP_STYLE}
      onLoad={tintBasemap}
      onError={retryBasemap}
      interactiveLayerIds={["reach-hit"]}
      onClick={handleClick}
      onMouseEnter={() => setCursor("pointer")}
      onMouseLeave={() => setCursor("")}
      onZoom={(event) => setZoom(event.viewState.zoom)}
      cursor={cursor}
      // Bottom-left, so the reach panel on the right never covers the required attribution.
      attributionControl={false}
      style={{ width: "100%", height: "100%" }}
    >
      <AttributionControl position="bottom-left" compact customAttribution="Rivers: HydroRIVERS" />
      <Source id="reaches" type="geojson" data={reachLines}>
        <Layer
          id="flood-water"
          type="line"
          layout={{ "line-cap": "round", "line-join": "round" }}
          paint={{ "line-color": FLOOD_WATER, "line-width": ["get", "floodWidth"] }}
        />
        {/* A light edge, so every risk color stands out from the land and the flood water. */}
        <Layer
          id="reach-edge"
          type="line"
          layout={{ "line-cap": "round", "line-join": "round" }}
          paint={{ "line-color": LINE_EDGE, "line-width": LINE_EDGE_WIDTH }}
        />
        <Layer
          id="reach-line"
          type="line"
          filter={["!", ["get", "modelled"]]}
          layout={{ "line-cap": "round", "line-join": "round" }}
          paint={{ "line-color": ["get", "color"], "line-width": LINE_WIDTH }}
        />
        {/* Dashed, so an estimate is never mistaken for a gauge reading. */}
        <Layer
          id="reach-line-modelled"
          type="line"
          filter={["get", "modelled"]}
          paint={{ "line-color": ["get", "color"], "line-width": LINE_WIDTH, "line-dasharray": [4, 1.2] }}
        />
        {/* Wider invisible line on top, so reaches are easy to click. */}
        <Layer id="reach-hit" type="line" paint={{ "line-color": "#000000", "line-opacity": 0, "line-width": 16 }} />
      </Source>

      {network.nodes.map((node) => {
        const isOff = node.id === gaugeOff;
        const simulationNote = isOff ? ": gauge off" : affectedNodeIds.includes(node.id) ? ": forecast affected" : "";
        return (
          <Marker key={node.id} longitude={node.lon} latitude={node.lat} anchor="center" style={isOff ? { zIndex: 1 } : undefined}>
            {/* The label is positioned outside the flow so the shape stays centred on the node. */}
            <button
              type="button"
              onClick={(event) => {
                event.stopPropagation(); // otherwise the reach under the station is selected too
                onSelectNode(node.id);
              }}
              aria-label={`${node.name} station${simulationNote}`}
              title={node.name}
              className="relative block cursor-pointer p-1.5"
            >
              <NodeShape type={node.type} size={isOff ? 22 : 12} isOff={isOff} />
              {(zoom >= LABEL_MIN_ZOOM || node.id === selectedNodeId || simulationNote) && (
                // The switched-off label goes on the left, where the station panel can't cover it.
                <span
                  className={`absolute top-1/2 -translate-y-1/2 rounded-control bg-sheet/90 px-1 text-meta font-medium whitespace-nowrap text-ink ${
                    isOff ? "right-full mr-1" : "left-full ml-1"
                  }`}
                >
                  {node.name}
                  {simulationNote}
                </span>
              )}
            </button>
          </Marker>
        );
      })}
    </Map>
  );
}
