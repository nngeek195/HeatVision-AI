import { afterEach, describe, expect, it, vi } from "vitest";

import { parseInline, parseReply } from "@/lib/chat-format";
import { isAllowedPaidEndpoint, reportHref, runPaidItem, runPaidItems, totalCredits } from "@/lib/paid";

const KEY = "a".repeat(64);

describe("reply formatter", () => {
  it("splits bold segments without producing markup", () => {
    expect(parseInline("Max **104.4 °F** at <b>H1</b>")).toEqual([
      { text: "Max ", bold: false }, { text: "104.4 °F", bold: true }, { text: " at <b>H1</b>", bold: false },
    ]);
  });

  it("groups paragraphs, bullet and numbered lists", () => {
    const blocks = parseReply("Phoenix, 15 Jul 2025:\n\n- Mean **40 °C**\n- Max 45 °C\n1. first\n2. second\n\n## Note\nDone.");
    expect(blocks.map((b) => b.kind)).toEqual(["p", "ul", "ol", "p"]);
    expect(blocks[1].kind === "ul" && blocks[1].items.length).toBe(2);
    expect(blocks[3]).toEqual({ kind: "p", parts: [{ text: "Note Done.", bold: false }] });
  });
});

describe("paid actions", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("only allows HeatVision's own paid routes", () => {
    expect(isAllowedPaidEndpoint("/api/heatmap/area")).toBe(true);
    expect(isAllowedPaidEndpoint(`/api/heatmap/${KEY}/environment`)).toBe(true);
    for (const bad of ["https://evil.test/api/heatmap/area", "/api/heatmap/area?x=1", "/api/heatmap",
                       `/api/heatmap/${KEY}/environment/../../x`, "/api/chat"]) {
      expect(isAllowedPaidEndpoint(bad)).toBe(false);
    }
  });

  it("builds report links only for our report route", () => {
    expect(reportHref(`/api/reports/${"b".repeat(32)}.pdf`)).toMatch(/\/api\/reports\/b{32}\.pdf$/);
    expect(reportHref("https://evil.test/x.pdf")).toBeNull();
    expect(reportHref("javascript:alert(1)")).toBeNull();
  });

  it("sums credits", () => {
    expect(totalCredits([{ credits: 4220 }, { credits: 2900 }])).toBe(7120);
  });

  it("refuses a disallowed endpoint without any network call", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    await expect(runPaidItem({ endpoint: "/api/chat", body: {} })).rejects.toThrow("not allowed");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("starts a job, polls until completed and reports progress", async () => {
    const replies = [
      { job_id: "j1", status: "pending" }, { job_id: "j1", status: "processing" }, { job_id: "j1", status: "completed" },
      { job_id: null, status: "completed", cached: true },
    ];
    const fetchMock = vi.fn(async () => new Response(JSON.stringify(replies.shift()), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    const progress: [number, number][] = [];
    const item = { kind: "map" as const, label: "Map", endpoint: "/api/heatmap/area", body: { a: 1 }, credits: 4220 };
    await runPaidItems([item, item], (d, t) => progress.push([d, t]), 0);
    expect(fetchMock).toHaveBeenCalledTimes(4);
    expect(progress).toEqual([[0, 2], [1, 2], [2, 2]]);
  });

  it("surfaces a failed job's error", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(
      { job_id: "j", status: "failed", error: "Outside coverage" }), { status: 200 })));
    await expect(runPaidItem({ endpoint: "/api/heatmap/area", body: {} }, 0)).rejects.toThrow("Outside coverage");
  });
});
