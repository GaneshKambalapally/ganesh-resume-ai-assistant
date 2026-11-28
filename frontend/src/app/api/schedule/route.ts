// Interview request submit: proxies to the FastAPI service (BACKEND_URL). Without BACKEND_URL it answers
// {demo: true} so the UI can be tested without a backend.

export async function POST(req: Request) {
  const backend = process.env.BACKEND_URL;
  if (!backend) return Response.json({ demo: true });

  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return Response.json({ error: "Invalid JSON", alternatives: [] }, { status: 400 });
  }
  try {
    const upstream = await fetch(`${backend.replace(/\/$/, "")}/schedule`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "x-forwarded-for": req.headers.get("x-forwarded-for") ?? req.headers.get("x-real-ip") ?? "",
        "x-proxy-secret": process.env.PROXY_SECRET ?? "",
      },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(30_000),
      cache: "no-store",
    });
    const data = await upstream.json().catch(() => ({ error: "Unexpected response from the server.", alternatives: [] }));
    return Response.json(data, { status: upstream.status });
  } catch {
    return Response.json({ error: "I couldn't reach the server. Please try again in a moment.", alternatives: [] }, { status: 502 });
  }
}
