import { Badge } from "@/components/ui/badge";

/** Where a number comes from. Every analytic value in the UI carries one of these. */
const KINDS = {
  measured: { label: "Measured", tone: "success", title: "FortyGuard tile temperatures" },
  model: { label: "Model-derived", tone: "info", title: "FortyGuard environmental model output (env_params)" },
  derived: { label: "Derived", tone: "neutral", title: "Calculated by HeatVision from measured FortyGuard data" },
  unavailable: { label: "Unavailable", tone: "warning", title: "Not provided by the data source" },
} as const;

export type ProvenanceKind = keyof typeof KINDS;

export function Provenance({ kind }: { kind: ProvenanceKind }) {
  const k = KINDS[kind];
  return <Badge tone={k.tone} title={k.title}>{k.label}</Badge>;
}
