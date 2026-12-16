"use client";

import {
  GeoJSONSource, MapLibreMap, NavigationControl, setWorkerUrl, type MapLayerMouseEvent,
} from "maplibre-gl";
import { useEffect, useRef, useState } from "react";

import type { DataBoundary, Spot } from "@/lib/api";
import { tilesToGeoJSON } from "@/lib/geo";
import { divergingExpression, rampExpression } from "@/lib/heat-scale";

const BASEMAP = "https://tiles.openfreemap.org/styles/positron"; // free, no key; OSM data
const US_VIEW = { center: [-98.5, 39.3] as [number, number], zoom: 3.3 };
const EMPTY: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };

export type MapData = { tiles: number[][]; fields: string[]; bounds: [number, number, number, number] };
export type SpotRef = { kind: "hot" | "cool"; rank: number };

type Props = {
  data: MapData | null;
  field: string;
  fieldLabel: string;
  range: { min: number; max: number } | null;
  scale: "sequential" | "diverging";
  formatValue: (v: number | null) => string;
  previewAoi: GeoJSON.FeatureCollection | null;
  spots?: { hot: Spot[]; cool: Spot[] } | null;
  selectedSpot?: SpotRef | null;
  boundaries?: DataBoundary[] | null;
  focus?: [number, number, number, number] | null;
  onSpotClick?: (ref: SpotRef) => void;
};

type Hover = { x: number; y: number; value: number | null } | null;

function boxPolygon([w, s, e, n]: number[]): GeoJSON.Polygon {
  return { type: "Polygon", coordinates: [[[w, s], [e, s], [e, n], [w, n], [w, s]]] };
}

export default function HeatMap(props: Props) {
  const { data, field, fieldLabel, range, scale, formatValue, previewAoi, spots, selectedSpot,
          boundaries, focus, onSpotClick } = props;
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const hoveredId = useRef<number | null>(null);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  const [hover, setHover] = useState<Hover>(null);
  // Handlers are registered once; they read current values through refs.
  const fieldRef = useRef(field);
  const spotClickRef = useRef(onSpotClick);
  useEffect(() => {
    fieldRef.current = field;
    spotClickRef.current = onSpotClick;
  }, [field, onSpotClick]);

  // Create the map once.
  useEffect(() => {
    if (!container.current) return;
    // Worker served from public/ (see scripts/copy-maplibre-worker.mjs).
    setWorkerUrl(new URL("/maplibre/maplibre-gl-worker.mjs", window.location.origin).href);
    const map = new MapLibreMap({
      container: container.current,
      style: BASEMAP,
      ...US_VIEW,
      attributionControl: { compact: true },
      dragRotate: false,
      pitchWithRotate: false,
    });
    map.touchZoomRotate.disableRotation();
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");

    let removed = false; // React Strict Mode (dev) mounts twice; ignore the discarded map
    let styleRetries = 0;
    map.on("error", (e) => {
      if (removed) return;
      const message = String(e.error?.message ?? "");
      console.error("Map error:", message || e);
      // Style failed before ever loading (network blip, or an aborted request shared with a
      // discarded dev-mode instance): retry twice, then tell the user.
      if (!map.isStyleLoaded() && /fetch|network|style/i.test(message)) {
        if (styleRetries < 2) {
          styleRetries += 1;
          setTimeout(() => !removed && map.setStyle(BASEMAP), 800 * styleRetries);
        } else {
          setFailed(true);
        }
      }
    });

    map.on("load", () => {
      for (const id of ["tiles", "aoi", "spot-tiles", "spot-points", "boundaries"]) {
        map.addSource(id, { type: "geojson", data: EMPTY });
      }
      map.addLayer({
        id: "tiles-fill", type: "fill", source: "tiles",
        // No anti-aliasing: adjacent tiles would otherwise show hairline seams.
        paint: { "fill-color": "#cccccc", "fill-opacity": 0.85, "fill-antialias": false },
      });
      map.addLayer({
        id: "tiles-hover", type: "line", source: "tiles",
        paint: { "line-color": "#1e292f",
                 "line-width": ["case", ["boolean", ["feature-state", "hover"], false], 2, 0] },
      });
      map.addLayer({
        id: "spot-tiles-line", type: "line", source: "spot-tiles",
        paint: { "line-color": ["match", ["get", "kind"], "hot", "#4a1328", "#1e292f"], "line-width": 1.2 },
      });
      map.addLayer({
        id: "boundaries-line", type: "line", source: "boundaries",
        paint: { "line-color": "#1e292f", "line-width": 2, "line-dasharray": [1, 1.5] },
      });
      map.addLayer({
        id: "aoi-line", type: "line", source: "aoi",
        paint: { "line-color": "#6b1d3a", "line-width": 2, "line-dasharray": [2, 1.5] },
      });
      map.addLayer({
        id: "spot-circles", type: "circle", source: "spot-points",
        paint: {
          "circle-radius": ["case", ["boolean", ["get", "selected"], false], 13, 10],
          "circle-color": ["match", ["get", "kind"], "hot", "#6b1d3a", "#2e3c45"],
          "circle-stroke-color": "#ffffff", "circle-stroke-width": 2,
        },
      });
      map.addLayer({
        id: "spot-labels", type: "symbol", source: "spot-points",
        layout: { "text-field": ["get", "label"], "text-font": ["Noto Sans Bold"], "text-size": 11,
                  "text-allow-overlap": true, "text-ignore-placement": true },
        paint: { "text-color": "#ffffff" },
      });

      map.on("mousemove", "tiles-fill", (e: MapLayerMouseEvent) => {
        const feature = e.features?.[0];
        if (!feature) return;
        map.getCanvas().style.cursor = "crosshair";
        const id = feature.id as number;
        if (hoveredId.current !== null && hoveredId.current !== id) {
          map.setFeatureState({ source: "tiles", id: hoveredId.current }, { hover: false });
        }
        hoveredId.current = id;
        map.setFeatureState({ source: "tiles", id }, { hover: true });
        const value = feature.properties?.[fieldRef.current];
        setHover({ x: e.point.x, y: e.point.y, value: typeof value === "number" ? value : null });
      });
      map.on("mouseleave", "tiles-fill", () => {
        map.getCanvas().style.cursor = "";
        if (hoveredId.current !== null) map.setFeatureState({ source: "tiles", id: hoveredId.current }, { hover: false });
        hoveredId.current = null;
        setHover(null);
      });
      map.on("click", "spot-circles", (e: MapLayerMouseEvent) => {
        const p = e.features?.[0]?.properties;
        if (p) spotClickRef.current?.({ kind: p.kind, rank: Number(p.rank) });
      });
      map.on("mouseenter", "spot-circles", () => (map.getCanvas().style.cursor = "pointer"));
      setReady(true);
    });
    mapRef.current = map;
    if (process.env.NODE_ENV !== "production") {
      (window as unknown as { __hvMap?: MapLibreMap }).__hvMap = map; // dev-only debugging handle
    }
    return () => {
      removed = true;
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Tile data.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const source = map.getSource("tiles") as GeoJSONSource;
    if (!data) {
      source.setData(EMPTY);
      return;
    }
    source.setData(tilesToGeoJSON(data.tiles, data.fields) as GeoJSON.FeatureCollection);
    const [w, s, e, n] = data.bounds;
    map.fitBounds([[w, s], [e, n]], { padding: 48, duration: 900, maxZoom: 14 });
  }, [data, ready]);

  // Colour scale.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !range) return;
    const expr = scale === "diverging"
      ? divergingExpression(field, Math.max(Math.abs(range.min), Math.abs(range.max)))
      : rampExpression(field, range.min, range.max);
    map.setPaintProperty("tiles-fill", "fill-color", expr as never);
  }, [field, range, scale, ready]);

  // Hot / cool spot markers and the selected spot's tiles.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const all = [
      ...(spots?.hot ?? []).map((s) => ({ s, kind: "hot" as const })),
      ...(spots?.cool ?? []).map((s) => ({ s, kind: "cool" as const })),
    ];
    const isSelected = (kind: string, rank: number) => selectedSpot?.kind === kind && selectedSpot.rank === rank;
    (map.getSource("spot-points") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: all.map(({ s, kind }) => ({
        type: "Feature",
        properties: { kind, rank: s.rank, label: `${kind === "hot" ? "H" : "C"}${s.rank}`,
                      selected: isSelected(kind, s.rank) },
        geometry: { type: "Point", coordinates: [s.centroid.longitude, s.centroid.latitude] },
      })),
    });
    const chosen = all.find(({ s, kind }) => isSelected(kind, s.rank));
    (map.getSource("spot-tiles") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: chosen
        ? chosen.s.tiles.map((t) => ({ type: "Feature", properties: { kind: chosen.kind }, geometry: boxPolygon(t) }))
        : [],
    });
  }, [spots, selectedSpot, ready]);

  // Suspected data boundaries: dashed line along the middle of each band, across the map.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const b = data?.bounds;
    (map.getSource("boundaries") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: b ? (boundaries ?? []).map((band) => {
        const mid = (band.from_position + band.to_position) / 2;
        const coords = band.orientation === "east-west" ? [[b[0], mid], [b[2], mid]] : [[mid, b[1]], [mid, b[3]]];
        return { type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: coords } };
      }) : [],
    });
  }, [boundaries, data, ready]);

  // Outline of the selected (not yet loaded) study area.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    (map.getSource("aoi") as GeoJSONSource).setData(previewAoi ?? EMPTY);
    if (previewAoi && !data) {
      const ring = (previewAoi.features[0]?.geometry as GeoJSON.Polygon | undefined)?.coordinates[0];
      if (ring) {
        const lons = ring.map((p) => p[0]);
        const lats = ring.map((p) => p[1]);
        map.fitBounds([[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]],
          { padding: 64, duration: 900, maxZoom: 13 });
      }
    }
  }, [previewAoi, data, ready]);

  // Fly to a requested area (e.g. a selected hotspot).
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !focus) return;
    map.fitBounds([[focus[0], focus[1]], [focus[2], focus[3]]], { padding: 96, duration: 800, maxZoom: 15 });
  }, [focus, ready]);

  return (
    <div className="relative h-full w-full">
      {/* maplibre-gl.css sets the container to position: relative, so size it explicitly. */}
      <div ref={container} className="h-full w-full" aria-label="Temperature map" role="region" />
      {hover && (
        <div
          className="pointer-events-none absolute z-10 rounded-md bg-slate-900 px-2.5 py-1.5 text-xs text-white shadow-[var(--shadow-float)]"
          style={{ left: hover.x + 14, top: hover.y + 14 }}
        >
          <div className="text-[11px] text-mint-100">{fieldLabel}</div>
          <div className="font-mono text-sm tabular-nums">{formatValue(hover.value)}</div>
        </div>
      )}
      {failed && (
        <div className="absolute inset-x-4 top-4 z-10 rounded-md bg-warning-bg px-3 py-2 text-sm text-warning-ink">
          The map could not be displayed. Check your connection and reload; the summary on the left still shows the measured values.
        </div>
      )}
    </div>
  );
}
