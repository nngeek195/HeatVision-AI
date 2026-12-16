// Copy MapLibre's web worker into public/ so the browser can load it.
// MapLibre v6 locates its worker next to its own module file; Turbopack renames
// that file into a chunk, so we serve the worker ourselves and point MapLibre at
// it with setWorkerUrl(). Runs before `dev` and `build` to stay version-matched.
import { copyFileSync, mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";

const require = createRequire(import.meta.url);
const dist = dirname(require.resolve("maplibre-gl/package.json")) + "/dist";
const target = join(process.cwd(), "public", "maplibre");
mkdirSync(target, { recursive: true });
copyFileSync(join(dist, "maplibre-gl-worker.mjs"), join(target, "maplibre-gl-worker.mjs"));
console.log("Copied maplibre-gl-worker.mjs to public/maplibre/");
