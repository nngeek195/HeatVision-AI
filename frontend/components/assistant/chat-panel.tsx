"use client";

import { Bot, CircleCheck, Coins, FileDown, Loader2, MapPinned, Send, Sparkles, TriangleAlert, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  api, ApiError, type ChatAction, type ChatContext, type ChatMessage, type PaidItem, type ReportParams, type UiAction,
} from "@/lib/api";
import { parseReply, type Inline } from "@/lib/chat-format";
import { isAllowedPaidEndpoint, reportHref, runPaidItem, runPaidItems } from "@/lib/paid";

type Entry = ChatMessage & { id: number; actions?: ChatAction[]; tools?: string[] };

const SUGGESTIONS_NO_MAP = [
  "How hot was downtown Phoenix on 15 July 2025?",
  "Which saved maps are available?",
  "How many FortyGuard credits are left?",
];
const SUGGESTIONS_MAP = [
  "Where are the hotspots on this map?",
  "Make an overview report of this map",
  "Compare this area with the 3 days before",
];
const HISTORY_LIMIT = 12; // matches the backend's limit
const TOOL_HINT: Record<string, string> = {
  search_place: "Looked up a place", check_area: "Checked saved maps", get_map_details: "Read map statistics",
  get_conditions: "Read conditions", compare_dates: "Compared dates", list_saved_maps: "Listed saved maps",
  get_credit_balance: "Checked credits", propose_paid_action: "Prepared a paid action", create_report: "Prepared a report",
  highlight_spot: "Highlighted a spot",
};

export function ChatPanel({ open, onClose, context, onUiAction, onSpent }: {
  open: boolean; onClose: () => void; context: ChatContext;
  onUiAction: (action: UiAction) => void; onSpent: () => void;
}) {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const nextId = useRef(1);
  const scroller = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [entries, sending]);
  useEffect(() => {
    if (!open) return;
    inputRef.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  async function send(text: string) {
    const content = text.trim().slice(0, 4000);
    if (!content || sending) return;
    const user: Entry = { id: nextId.current++, role: "user", content };
    const history = [...entries, user].slice(-HISTORY_LIMIT);
    // The backend expects the conversation to start with a user message.
    while (history.length && history[0].role !== "user") history.shift();
    setEntries((e) => [...e, user]);
    setInput("");
    setError(null);
    setSending(true);
    try {
      const res = await api.chat(history.map(({ role, content: c }) => ({ role, content: c.slice(0, 4000) })), context);
      setEntries((e) => [...e, { id: nextId.current++, role: "assistant", content: res.reply, actions: res.actions,
                                 tools: res.tools_used }]);
      for (const a of res.actions) {
        if (a.type === "show_area" || a.type === "open_tab" || a.type === "select_spot") onUiAction(a);
      }
    } catch (err) {
      setError(err instanceof ApiError
        ? (err.status === 429 ? "You're sending messages quickly. Please wait a moment and try again." : err.message)
        : "The assistant could not answer.");
    } finally {
      setSending(false);
    }
  }

  if (!open) return null;
  const suggestions = context.map ? SUGGESTIONS_MAP : SUGGESTIONS_NO_MAP;

  return (
    <section
      aria-label="HeatVision assistant"
      className="fixed inset-x-0 bottom-0 z-30 flex h-[82dvh] flex-col rounded-t-xl border border-line bg-surface shadow-[var(--shadow-float)] lg:absolute lg:inset-x-auto lg:right-4 lg:top-4 lg:bottom-4 lg:h-auto lg:w-[25rem] lg:rounded-xl"
    >
      <header className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
        <div className="flex items-center gap-2.5">
          <span className="grid size-8 place-items-center rounded-full bg-slate-700 text-mint-100">
            <Sparkles aria-hidden className="size-4" />
          </span>
          <div>
            <h2 className="font-display text-base font-semibold text-wine-700">HeatVision assistant</h2>
            <p className="text-xs text-ink-soft">Answers only from saved platform data</p>
          </div>
        </div>
        <Button variant="ghost" size="icon" aria-label="Close assistant" onClick={onClose}>
          <X aria-hidden className="size-4" />
        </Button>
      </header>

      <div ref={scroller} className="flex flex-1 flex-col gap-3 overflow-y-auto px-4 py-4" aria-live="polite">
        {entries.length === 0 && (
          <div className="flex flex-col gap-3">
            <p className="rounded-lg bg-mint-50 p-3 text-sm text-slate-700">
              Ask about temperatures, hotspots, conditions or changes over time, or ask for a PDF report.
              I never spend credits myself: paid steps always need your confirmation.
            </p>
            <ul className="flex flex-col gap-2">
              {suggestions.map((s) => (
                <li key={s}>
                  <button type="button" onClick={() => send(s)}
                          className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-left text-sm text-ink transition-colors hover:border-wine-500">
                    {s}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}

        {entries.map((entry) => entry.role === "user" ? (
          <div key={entry.id} className="ml-8 self-end rounded-xl rounded-br-sm bg-wine-700 px-3.5 py-2 text-sm text-blush-50">
            {entry.content}
          </div>
        ) : (
          <div key={entry.id} className="mr-4 flex flex-col gap-2">
            <div className="flex gap-2">
              <Bot aria-hidden className="mt-1 size-4 shrink-0 text-slate-500" />
              <div className="flex min-w-0 flex-col gap-2 text-sm leading-relaxed text-ink">
                <Reply text={entry.content} />
                {!!entry.tools?.length && (
                  <p className="text-xs text-ink-soft">
                    {Array.from(new Set(entry.tools.map((t) => TOOL_HINT[t] ?? t))).join(" · ")}
                  </p>
                )}
              </div>
            </div>
            {entry.actions?.map((action, i) => (
              <ActionView key={i} action={action} onUiAction={onUiAction} onSpent={onSpent} />
            ))}
          </div>
        ))}

        {sending && (
          <p className="flex items-center gap-2 text-sm text-ink-soft">
            <Loader2 aria-hidden className="size-4 animate-spin" /> Checking the data…
          </p>
        )}
        {error && (
          <p role="alert" className="flex gap-2 rounded-lg bg-blush-100 p-3 text-sm text-wine-900">
            <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" /> {error}
          </p>
        )}
      </div>

      <form
        className="flex items-end gap-2 border-t border-line p-3"
        onSubmit={(e) => { e.preventDefault(); send(input); }}
      >
        <label htmlFor="chat-input" className="sr-only">Message the assistant</label>
        <textarea
          id="chat-input"
          ref={inputRef}
          rows={1}
          value={input}
          maxLength={4000}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); }
          }}
          placeholder="Ask about heat in a US place…"
          className="max-h-32 min-h-10 flex-1 resize-none rounded-xl border border-line-strong bg-surface px-3 py-2 text-sm"
        />
        <Button type="submit" size="icon" aria-label="Send" disabled={sending || !input.trim()}>
          <Send aria-hidden className="size-4" />
        </Button>
      </form>
    </section>
  );
}

function Parts({ parts }: { parts: Inline[] }) {
  return <>{parts.map((p, i) => (p.bold ? <strong key={i} className="font-semibold">{p.text}</strong> : <span key={i}>{p.text}</span>))}</>;
}

function Reply({ text }: { text: string }) {
  return (
    <>
      {parseReply(text).map((b, i) => b.kind === "p"
        ? <p key={i}><Parts parts={b.parts} /></p>
        : b.kind === "ul"
          ? <ul key={i} className="list-disc space-y-1 pl-5">{b.items.map((it, j) => <li key={j}><Parts parts={it} /></li>)}</ul>
          : <ol key={i} className="list-decimal space-y-1 pl-5">{b.items.map((it, j) => <li key={j}><Parts parts={it} /></li>)}</ol>)}
    </>
  );
}

type RunState = { status: "idle" | "running" | "done" | "failed" | "cancelled"; message?: string };

function ActionView({ action, onUiAction, onSpent }: {
  action: ChatAction; onUiAction: (a: UiAction) => void; onSpent: () => void;
}) {
  if (action.type === "show_area") {
    return <Chip icon={<MapPinned aria-hidden className="size-3.5" />} text={`Map shows ${action.label}, ${action.date}`} />;
  }
  if (action.type === "open_tab" || action.type === "select_spot") return null;
  if (action.type === "report") return <ReportLink url={action.url} title={action.title} pages={action.pages} />;
  if (action.type === "confirm_paid") {
    return (
      <PaidCard
        title={action.summary}
        credits={action.credits}
        allowed={action.within_daily_cap && isAllowedPaidEndpoint(action.endpoint)}
        blockedText={action.within_daily_cap ? "This action is not allowed." : "Today's credit limit has been reached."}
        run={async () => {
          await runPaidItem({ endpoint: action.endpoint, body: action.body });
          onSpent();
          if (action.after) onUiAction(action.after);
          return null;
        }}
      />
    );
  }
  return <ReportDataCard missing={action.missing} credits={action.credits} params={action.params} notes={action.notes}
                         onSpent={onSpent} />;
}

function Chip({ icon, text }: { icon: React.ReactNode; text: string }) {
  return (
    <p className="ml-6 inline-flex w-fit items-center gap-1.5 rounded-full bg-mint-50 px-2.5 py-1 text-xs text-mint-700">
      {icon} {text}
    </p>
  );
}

function ReportLink({ url, title, pages }: { url: string; title: string; pages: number }) {
  const href = reportHref(url);
  if (!href) return null;
  return (
    <a href={href} target="_blank" rel="noopener"
       className="ml-6 flex items-center gap-3 rounded-lg border border-mint-100 bg-mint-50 p-3 text-sm text-slate-700 transition-colors hover:border-mint-700">
      <FileDown aria-hidden className="size-5 shrink-0 text-mint-700" />
      <span className="min-w-0">
        <span className="block truncate font-medium text-ink">{title}</span>
        <span className="block text-xs text-ink-soft">PDF · {pages} pages · download</span>
      </span>
    </a>
  );
}

/** A paid step the user must confirm. `run` returns an optional report to show afterwards. */
function PaidCard({ title, credits, allowed, blockedText, run, details }: {
  title: string; credits: number; allowed: boolean; blockedText: string;
  run: (progress: (text: string) => void) => Promise<{ url: string; title: string; pages: number } | null>;
  details?: React.ReactNode;
}) {
  const [state, setState] = useState<RunState>({ status: "idle" });
  const [report, setReport] = useState<{ url: string; title: string; pages: number } | null>(null);

  async function confirm() {
    setState({ status: "running", message: "Starting…" });
    try {
      const r = await run((message) => setState({ status: "running", message }));
      setReport(r);
      setState({ status: "done" });
    } catch (err) {
      setState({ status: "failed", message: err instanceof ApiError ? err.message : "Something went wrong." });
    }
  }

  return (
    <div className="ml-6 flex flex-col gap-2 rounded-lg border border-line bg-blush-50 p-3 text-sm">
      <p className="font-medium text-ink">{title}</p>
      {details}
      <p className="flex items-center gap-1.5 text-ink-soft">
        <Coins aria-hidden className="size-3.5" />
        {credits > 0 ? <>Uses <strong className="text-ink">{credits.toLocaleString()}</strong> FortyGuard credits</> : "Free"}
      </p>
      {state.status === "idle" && (allowed ? (
        <div className="flex gap-2">
          <Button size="sm" onClick={confirm}>Confirm{credits > 0 ? ` · ${credits.toLocaleString()} credits` : ""}</Button>
          <Button size="sm" variant="outline" onClick={() => setState({ status: "cancelled" })}>Cancel</Button>
        </div>
      ) : <p className="text-warning-ink">{blockedText}</p>)}
      {state.status === "running" && (
        <p className="flex items-center gap-2 text-ink-soft" aria-live="polite">
          <Loader2 aria-hidden className="size-4 animate-spin" /> {state.message}
        </p>
      )}
      {state.status === "done" && (
        <p className="flex items-center gap-1.5 text-mint-700"><CircleCheck aria-hidden className="size-4" /> Done</p>
      )}
      {state.status === "cancelled" && <p className="text-ink-soft">Cancelled. Nothing was spent.</p>}
      {state.status === "failed" && <p role="alert" className="text-danger">{state.message}</p>}
      {report && <ReportLink {...report} />}
    </div>
  );
}

function ReportDataCard({ missing, credits, params, notes, onSpent }: {
  missing: PaidItem[]; credits: number; params: ReportParams; notes: string[]; onSpent: () => void;
}) {
  const allowed = missing.every((m) => isAllowedPaidEndpoint(m.endpoint));
  return (
    <PaidCard
      title="Fetch the missing data and build the report"
      credits={credits}
      allowed={allowed}
      blockedText="This action is not allowed."
      details={(
        <>
          <ul className="list-disc pl-5 text-ink-soft">{missing.map((m) => <li key={m.label}>{m.label}</li>)}</ul>
          {notes.map((n) => <p key={n} className="text-xs text-ink-soft">{n}</p>)}
        </>
      )}
      run={async (progress) => {
        await runPaidItems(missing, (done, total) => progress(`Fetching data ${Math.min(done + 1, total)} of ${total}…`));
        onSpent();
        progress("Building the PDF…");
        const meta = await api.reportGenerate(params);
        return { url: meta.url, title: meta.title, pages: meta.pages };
      }}
    />
  );
}
