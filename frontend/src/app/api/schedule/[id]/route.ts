// Request status for the chat widget's polling: proxies to FastAPI /schedule/{id}/status.

export async function GET(req: Request, { params }: { params: Promise<{ id: string }> }) {
  const backend = process.env.BACKEND_URL;
  const { id } = await params;
  if (!backend || !/^[a-f0-9]{32}$/.test(id)) return Response.json({ error: "Not found" }, { status: 404 });
  try {
    const upstream = await fetch(`${backend.replace(/\/$/, "")}/schedule/${id}/status`, {
      cache: "no-store",
      signal: AbortSignal.timeout(15_000),
      headers: {
        "x-forwarded-for": req.headers.get("x-forwarded-for") ?? req.headers.get("x-real-ip") ?? "",
        "x-proxy-secret": process.env.PROXY_SECRET ?? "",
      },
    });
    return Response.json(await upstream.json().catch(() => ({ error: "Bad response" })), { status: upstream.status });
  } catch {
    return Response.json({ error: "Unavailable" }, { status: 502 });
  }
}
