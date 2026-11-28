import type { ChatEvent } from "./chat-types";

/** Encode one event as an SSE frame. */
export function encodeEvent(event: ChatEvent): string {
  return `data: ${JSON.stringify(event)}\n\n`;
}

/**
 * Incremental SSE parser. Feed it raw text chunks; it returns the complete events
 * found so far plus the unconsumed remainder to prepend to the next chunk.
 * Malformed frames are skipped rather than thrown, so one bad frame cannot kill a stream.
 */
export function parseSSE(buffer: string): { events: ChatEvent[]; rest: string } {
  const normalized = buffer.replace(/\r\n/g, "\n");
  const frames = normalized.split("\n\n");
  const rest = frames.pop() ?? "";
  const events: ChatEvent[] = [];
  for (const frame of frames) {
    const data = frame
      .split("\n")
      .filter((l) => l.startsWith("data:"))
      .map((l) => l.slice(5).trimStart())
      .join("\n");
    if (!data) continue;
    try {
      const parsed = JSON.parse(data);
      if (parsed && typeof parsed.type === "string") events.push(parsed as ChatEvent);
    } catch {
      // ignore malformed frame
    }
  }
  return { events, rest };
}
