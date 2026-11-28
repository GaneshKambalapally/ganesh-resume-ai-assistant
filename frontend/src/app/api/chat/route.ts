import type { ChatRequest } from "@/lib/chat-types";
import { mockResponse } from "@/lib/mock-chat";
import { encodeEvent } from "@/lib/sse";

// Proxies the chat widget to the FastAPI service (BACKEND_URL). Without BACKEND_URL it serves mock replies,
// which the UI tests use. The backend streams the same SSE ChatEvent protocol, so the body is piped through.

const MAX_MESSAGE_LENGTH = 1000;
const BACKEND_TIMEOUT_MS = 60_000;
const SSE_HEADERS = {
  "Content-Type": "text/event-stream; charset=utf-8",
  "Cache-Control": "no-cache, no-transform",
  Connection: "keep-alive",
};

function errorStream(message: string): Response {
  const body = encodeEvent({ type: "error", message });
  return new Response(body, { headers: SSE_HEADERS });
}

export async function POST(req: Request) {
  let body: Partial<ChatRequest>;
  try {
    body = await req.json();
  } catch {
    return Response.json({ error: "Invalid JSON" }, { status: 400 });
  }
  const message = typeof body.message === "string" ? body.message.trim() : "";
  if (!message) return Response.json({ error: "Message is required" }, { status: 400 });
  if (message.length > MAX_MESSAGE_LENGTH) {
    return Response.json({ error: `Message too long (max ${MAX_MESSAGE_LENGTH} characters)` }, { status: 413 });
  }

  const backend = process.env.BACKEND_URL;
  if (!backend) return mockResponse(message);

  try {
    const upstream = await fetch(`${backend.replace(/\/$/, "")}/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "x-forwarded-for": req.headers.get("x-forwarded-for") ?? req.headers.get("x-real-ip") ?? "",
        "x-proxy-secret": process.env.PROXY_SECRET ?? "",
      },
      body: JSON.stringify({ message, sessionId: body.sessionId }),
      signal: AbortSignal.any([req.signal, AbortSignal.timeout(BACKEND_TIMEOUT_MS)]),
      cache: "no-store",
    });
    if (upstream.status === 429) return errorStream("You are sending messages quickly. Please wait a minute and try again.");
    if (!upstream.ok || !upstream.body) {
      return errorStream("The assistant is unavailable right now. Please try again, or email ganeshkambalapally@gmail.com.");
    }
    return new Response(upstream.body, { headers: SSE_HEADERS });
  } catch {
    return errorStream("I couldn't reach the assistant. Please try again in a moment.");
  }
}
