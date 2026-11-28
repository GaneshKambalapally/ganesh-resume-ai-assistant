import type { ChatEvent } from "@/lib/chat-types";
import { encodeEvent } from "@/lib/sse";

// MOCK replies in the real protocol, used by /api/chat only when BACKEND_URL is not set (UI tests, no backend).

const DEMO_NOTE = " (Demo reply: the real assistant is connected in a later stage.)";

function plan(message: string): ChatEvent[] {
  const m = message.toLowerCase();
  const words = (t: string) => t.split(/(\s+)/).filter(Boolean).map((text): ChatEvent => ({ type: "token", text }));

  if (/(schedule|book|set up).*(interview|call|meeting)|interview.*(schedule|book)/.test(m)) {
    return [
      ...words("Happy to help. Please fill in the details below and I will send the request to Ganesh for approval."),
      { type: "form", form: { format: "video" } },
    ];
  }
  if (/(avail|free|slot)/.test(m)) {
    return [
      { type: "tool_start", name: "check_availability" },
      { type: "tool_end", name: "check_availability" },
      ...words("Ganesh takes interviews on weekdays and weekends, 9 AM to 12 PM and 6 PM to 9 PM IST, with 24 hours notice." + DEMO_NOTE),
    ];
  }
  if (/(project|built|build)/.test(m)) {
    return [
      { type: "tool_start", name: "search_profile" },
      { type: "tool_end", name: "search_profile" },
      ...words("His main project is an agent-based pipeline that turns Jira requirements into executed Playwright and Selenium tests." + DEMO_NOTE),
      { type: "sources", sources: [{ file: "projects.md", section: "Project 1" }] },
    ];
  }
  if (/(educat|degree|b\.?tech|college)/.test(m)) {
    return [
      { type: "tool_start", name: "search_profile" },
      { type: "tool_end", name: "search_profile" },
      ...words("Ganesh holds a B.Tech in Computer Science Engineering from JNTU Hyderabad (2012)." + DEMO_NOTE),
      { type: "sources", sources: [{ file: "education.md", section: "Summary" }] },
    ];
  }
  if (/__error__/.test(m)) {
    return [{ type: "error", message: "Simulated error for testing the retry state." }];
  }
  return [...words("I can answer questions about Ganesh's experience, projects, education and availability." + DEMO_NOTE)];
}

export function mockResponse(message: string): Response {
  const events = plan(message);
  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      try {
        for (const e of events) {
          controller.enqueue(encoder.encode(encodeEvent(e)));
          await new Promise((r) => setTimeout(r, e.type === "token" ? 25 : 250));
        }
        controller.enqueue(encoder.encode(encodeEvent({ type: "done" })));
      } finally {
        controller.close();
      }
    },
  });

  return new Response(stream, {
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
    },
  });
}
