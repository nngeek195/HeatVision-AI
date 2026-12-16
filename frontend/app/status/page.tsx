import type { Metadata } from "next";
import Link from "next/link";

import { SystemStatus } from "@/components/system-status";

export const metadata: Metadata = { title: "System status — HeatVision AI" };

export default function StatusPage() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-8 px-6 py-16">
      <header className="flex flex-col gap-2">
        <Link href="/" className="text-sm text-wine-700 underline">← Back to the map</Link>
        <h1 className="font-display text-4xl font-semibold tracking-tight text-wine-700">System status</h1>
        <p className="text-ink-soft">Backend, configuration and database health. These checks never use FortyGuard credits.</p>
      </header>
      <SystemStatus />
    </main>
  );
}
