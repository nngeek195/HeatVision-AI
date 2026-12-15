import { SystemStatus } from "@/components/system-status";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-10 px-6 py-16">
      <header className="flex flex-col gap-3">
        <p className="text-sm font-medium uppercase tracking-[0.2em] text-wine">
          Foundation preview
        </p>
        <h1 className="text-4xl font-semibold tracking-tight text-wine sm:text-5xl">
          HeatVision AI
        </h1>
        <p className="max-w-xl text-lg leading-8 text-slate">
          Urban temperature intelligence for US cities. The interactive map, analytics,
          assistant and reports arrive in later phases. This page confirms the platform
          foundation is wired up.
        </p>
      </header>

      <SystemStatus />

      <footer className="text-sm text-muted">
        Temperature data: FortyGuard. No temperature data is shown on this page.
      </footer>
    </main>
  );
}
