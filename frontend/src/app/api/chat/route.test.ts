import { describe, expect, it } from "vitest";
import type { ChatEvent } from "@/lib/chat-types";
import { parseSSE } from "@/lib/sse";
import { POST } from "./route";

const call = (body: unknown, raw = false) =>
  POST(new Request("http://x/api/chat", { method: "POST", body: raw ? (body as string) : JSON.stringify(body) }));

async function collect(res: Response): Promise<ChatEvent[]> {
  const text = await res.text();
  return parseSSE(text).events;
}

describe("POST /api/chat (mock)", () => {
  it("streams tokens then done for a general question", async () => {
    const res = await call({ message: "hello", sessionId: "s1" });
    expect(res.status).toBe(200);
    expect(res.headers.get("content-type")).toContain("text/event-stream");
    const events = await collect(res);
    expect(events[0].type).toBe("token");
    expect(events.at(-1)).toEqual({ type: "done" });
  });

  it("emits a form event when asked to schedule an interview", async () => {
    const events = await collect(await call({ message: "I would like to schedule an interview", sessionId: "s" }));
    expect(events.some((e) => e.type === "form")).toBe(true);
  });

  it("emits tool events and sources for a project question", async () => {
    const events = await collect(await call({ message: "Tell me about his projects", sessionId: "s" }));
    expect(events.map((e) => e.type)).toEqual(expect.arrayContaining(["tool_start", "tool_end", "sources", "done"]));
  });

  it("can emit an error event for the retry path", async () => {
    const events = await collect(await call({ message: "__error__", sessionId: "s" }));
    expect(events.some((e) => e.type === "error")).toBe(true);
  });

  it("rejects empty, oversized and invalid bodies", async () => {
    expect((await call({ message: "   " })).status).toBe(400);
    expect((await call({ message: "x".repeat(1001) })).status).toBe(413);
    expect((await call("{not json", true)).status).toBe(400);
  });
});
