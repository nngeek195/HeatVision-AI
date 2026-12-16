/** Approximate US boxes (same as the backend). FortyGuard coverage is regional within these. */
const US_BOXES: [number, number, number, number][] = [
  [-125.0, 24.4, -66.9, 49.4], // contiguous US
  [-179.2, 51.2, -129.9, 71.4], // Alaska
  [-160.3, 18.9, -154.8, 22.3], // Hawaii
];

export function inUnitedStates(lat: number, lon: number): boolean {
  return US_BOXES.some(([x0, y0, x1, y1]) => lon >= x0 && lon <= x1 && lat >= y0 && lat <= y1);
}

export type CompactTile = number[]; // [west, south, east, north, ...values]

/** Compact tiles → GeoJSON polygons with a property per value field. */
export function tilesToGeoJSON(tiles: CompactTile[], fields: string[]) {
  return {
    type: "FeatureCollection" as const,
    features: tiles.map((t, id) => {
      const [w, s, e, n] = t;
      const properties: Record<string, number | null> = {};
      fields.forEach((f, i) => (properties[f] = t[4 + i] ?? null));
      return {
        type: "Feature" as const,
        id,
        properties,
        geometry: { type: "Polygon" as const, coordinates: [[[w, s], [e, s], [e, n], [w, n], [w, s]]] },
      };
    }),
  };
}

/** Min / max / mean / standard deviation of one value column, ignoring nulls. */
export function columnStats(tiles: CompactTile[], index: number) {
  const vals = tiles.map((t) => t[4 + index]).filter((v): v is number => typeof v === "number");
  if (!vals.length) return null;
  const mean = vals.reduce((a, b) => a + b, 0) / vals.length;
  const sd = Math.sqrt(vals.reduce((a, b) => a + (b - mean) ** 2, 0) / vals.length);
  return { min: Math.min(...vals), max: Math.max(...vals), mean, sd, n: vals.length };
}
