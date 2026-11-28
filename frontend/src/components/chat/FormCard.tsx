"use client";

import { useEffect, useId, useRef, useState } from "react";
import type { ScheduleFormPrefill } from "@/lib/chat-types";

// Posts the request to /api/schedule. Ganesh approves or declines on his phone; this card then polls the
// request status and reports the outcome in the chat. Without a backend it only shows a demo message.

type Props = { prefill?: ScheduleFormPrefill; onSubmitted: (summary: string) => void };

const POLL_MS = 8000;
const input =
  "mt-1 w-full rounded-md border border-border bg-background px-2.5 py-1.5 text-sm focus:border-accent";

const OUTCOME: Record<string, string> = {
  APPROVED: "Good news: Ganesh accepted your request and is available at that time. An email with the details is on its way to you, so please check your inbox and send the meeting invite.",
  REJECTED: "Ganesh isn't able to take that slot. You will get a short email from him, and you are welcome to pick another time and send a new request.",
  EXPIRED: "The request expired without a reply. Please send a new one, or email Ganesh directly.",
  CANCELLED: "The request was cancelled.",
};

function sessionId(): string {
  try {
    return sessionStorage.getItem("chat-session") ?? "";
  } catch {
    return "";
  }
}

export function FormCard({ prefill, onSubmitted }: Props) {
  const uid = useId();
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ message: string; alternatives: string[] } | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const tz = prefill?.timezone ?? Intl.DateTimeFormat().resolvedOptions().timeZone;
  const today = new Date().toISOString().slice(0, 10);

  useEffect(
    () => () => {
      if (timer.current) clearInterval(timer.current);
    },
    [],
  );

  function poll(id: string) {
    timer.current = setInterval(async () => {
      try {
        const res = await fetch(`/api/schedule/${id}`, { cache: "no-store" });
        if (!res.ok) return;
        const { status } = (await res.json()) as { status: string };
        if (status !== "PENDING") {
          if (timer.current) clearInterval(timer.current);
          onSubmitted(OUTCOME[status] ?? `Request status: ${status}`);
        }
      } catch {
        // keep polling; a failed poll is not an outcome
      }
    }, POLL_MS);
  }

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true);
    setError(null);
    try {
      const res = await fetch("/api/schedule", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sessionId: sessionId(),
          organisation: f.get("organisation"),
          role: f.get("role"),
          email: f.get("email"),
          date: f.get("date"),
          time: f.get("time"),
          timezone: f.get("timezone"),
          format: f.get("format"),
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (data.demo) {
        setDone(true);
        onSubmitted(
          `Demo only: nothing was sent. Details captured: ${f.get("organisation")}, ${f.get("role")}, ${f.get("date")} ${f.get("time")} (${f.get("timezone")}). Scheduling goes live when the backend is connected.`,
        );
        return;
      }
      if (!res.ok) {
        setError({ message: data.error ?? "Something went wrong. Please try again.", alternatives: data.alternatives ?? [] });
        return;
      }
      setDone(true);
      onSubmitted("Your request was sent to Ganesh for approval. I will update you here as soon as he replies (this can take a while, so you can minimize the chat).");
      poll(data.id);
    } catch {
      setError({ message: "I couldn't reach the server. Please try again.", alternatives: [] });
    } finally {
      setBusy(false);
    }
  }

  const off = done || busy;
  return (
    <form onSubmit={submit} aria-label="Interview request" className="space-y-3 rounded-xl border border-border bg-surface p-3 text-sm">
      <p className="font-medium">Request an interview</p>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <label htmlFor={`${uid}-org`} className="block">
          Organisation name
          <input id={`${uid}-org`} name="organisation" required maxLength={120} className={input} disabled={off} />
        </label>
        <label htmlFor={`${uid}-role`} className="block">
          Role
          <input id={`${uid}-role`} name="role" required maxLength={120} className={input} disabled={off} />
        </label>
        <label htmlFor={`${uid}-email`} className="block sm:col-span-2">
          Your email
          <input id={`${uid}-email`} name="email" type="email" required maxLength={200} className={input} disabled={off} />
        </label>
        <label htmlFor={`${uid}-date`} className="block">
          Date
          <input id={`${uid}-date`} name="date" type="date" min={today} required defaultValue={prefill?.date} className={input} disabled={off} />
        </label>
        <label htmlFor={`${uid}-time`} className="block">
          Time
          <input id={`${uid}-time`} name="time" type="time" required defaultValue={prefill?.time} className={input} disabled={off} />
        </label>
        <label htmlFor={`${uid}-tz`} className="block">
          Your timezone
          <input id={`${uid}-tz`} name="timezone" required defaultValue={tz} className={input} disabled={off} />
        </label>
        <label htmlFor={`${uid}-fmt`} className="block">
          Format
          <select id={`${uid}-fmt`} name="format" defaultValue={prefill?.format ?? "video"} className={input} disabled={off}>
            <option value="video">Video call</option>
            <option value="phone">Phone call</option>
            <option value="in-person">In person (Hyderabad)</option>
          </select>
        </label>
      </div>
      {error && (
        <div role="alert" className="rounded-md border border-border bg-background p-2 text-sm">
          <p>{error.message}</p>
          {error.alternatives.length > 0 && (
            <>
              <p className="mt-1 text-muted">Nearest free times:</p>
              <ul className="list-disc pl-5">
                {error.alternatives.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
      <button
        type="submit"
        disabled={off}
        className="w-full rounded-md bg-accent px-3 py-2 font-medium text-accent-fg hover:opacity-90 disabled:opacity-50"
      >
        {done ? "Submitted" : busy ? "Sending..." : "Send request for approval"}
      </button>
    </form>
  );
}
