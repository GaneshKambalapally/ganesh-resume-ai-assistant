import { describe, expect, it } from "vitest";
import { encodeEvent, parseSSE } from "./sse";

describe("parseSSE", () => {
  it("parses complete frames and keeps the remainder", () => {
    const text = encodeEvent({ type: "token", text: "Hel" }) + encodeEvent({ type: "token", text: "lo" }) + 'data: {"type":"to';
    const { events, rest } = parseSSE(text);
    expect(events).toEqual([
      { type: "token", text: "Hel" },
      { type: "token", text: "lo" },
    ]);
    expect(rest).toBe('data: {"type":"to');
  });

  it("reassembles a frame split across chunks", () => {
    const full = encodeEvent({ type: "sources", sources: [{ file: "projects.md" }] });
    const a = parseSSE(full.slice(0, 15));
    expect(a.events).toEqual([]);
    const b = parseSSE(a.rest + full.slice(15));
    expect(b.events).toEqual([{ type: "sources", sources: [{ file: "projects.md" }] }]);
    expect(b.rest).toBe("");
  });

  it("handles CRLF line endings", () => {
    const { events } = parseSSE('data: {"type":"done"}\r\n\r\n');
    expect(events).toEqual([{ type: "done" }]);
  });

  it("skips malformed frames without throwing", () => {
    const { events } = parseSSE("data: not-json\n\n" + encodeEvent({ type: "done" }));
    expect(events).toEqual([{ type: "done" }]);
  });

  it("ignores comments and frames without data", () => {
    const { events } = parseSSE(": keep-alive\n\n" + encodeEvent({ type: "done" }));
    expect(events).toEqual([{ type: "done" }]);
  });

  it("round-trips unicode and newlines inside text", () => {
    const e = { type: "token", text: "line1\nline2 ✓" } as const;
    expect(parseSSE(encodeEvent(e)).events).toEqual([e]);
  });
});
