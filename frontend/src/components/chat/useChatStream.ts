"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { ChatEvent, ChatMessage } from "@/lib/chat-types";
import { parseSSE } from "@/lib/sse";

const GREETING: ChatMessage = {
  id: "greeting",
  role: "assistant",
  kind: "text",
  text: "Hi, I'm Ganesh's assistant. Ask me about his experience, projects, skills or availability, or I can help request an interview.",
};

const uid = () => (globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`);

function newSessionId(): string {
  const id = uid();
  try {
    sessionStorage.setItem("chat-session", id);
  } catch {}
  return id;
}

function getSessionId(): string {
  try {
    let id = sessionStorage.getItem("chat-session");
    if (!id) {
      id = uid();
      sessionStorage.setItem("chat-session", id);
    }
    return id;
  } catch {
    return uid();
  }
}

const TOOL_LABELS: Record<string, string> = {
  search_profile: "Searching Ganesh's profile...",
  check_availability: "Checking calendar availability...",
  propose_schedule_form: "Preparing the request form...",
  current_datetime: "Checking today's date...",
};

export function useChatStream(endpoint = "/api/chat") {
  const [messages, setMessages] = useState<ChatMessage[]>([GREETING]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [lastUserText, setLastUserText] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const sessionRef = useRef<string>("");

  useEffect(() => {
    sessionRef.current = getSessionId();
    return () => abortRef.current?.abort();
  }, []);

  const patchAssistant = useCallback((id: string, patch: (m: ChatMessage) => ChatMessage) => {
    setMessages((prev) => prev.map((m) => (m.id === id ? patch(m) : m)));
  }, []);

  const send = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || isStreaming) return;

      const assistantId = uid();
      setLastUserText(trimmed);
      // drop an earlier error bubble when retrying
      setMessages((prev) => [
        ...prev.filter((m) => m.kind !== "error"),
        { id: uid(), role: "user", kind: "text", text: trimmed },
        { id: assistantId, role: "assistant", kind: "text", text: "" },
      ]);
      setIsStreaming(true);

      const controller = new AbortController();
      abortRef.current = controller;

      const apply = (e: ChatEvent) => {
        switch (e.type) {
          case "token":
            patchAssistant(assistantId, (m) => ({ ...m, text: m.text + e.text, toolActivity: undefined }));
            break;
          case "tool_start":
            patchAssistant(assistantId, (m) => ({ ...m, toolActivity: TOOL_LABELS[e.name] ?? "Working..." }));
            break;
          case "tool_end":
            patchAssistant(assistantId, (m) => ({ ...m, toolActivity: undefined }));
            break;
          case "sources":
            patchAssistant(assistantId, (m) => ({ ...m, sources: e.sources }));
            break;
          case "form":
            setMessages((prev) => [...prev, { id: uid(), role: "assistant", kind: "form", text: "", form: e.form }]);
            break;
          case "status":
            setMessages((prev) => [...prev, { id: uid(), role: "assistant", kind: "status", text: e.text }]);
            break;
          case "error":
            throw new Error(e.message);
          case "done":
            break;
        }
      };

      try {
        const res = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message: trimmed, sessionId: sessionRef.current }),
          signal: controller.signal,
        });
        if (!res.ok || !res.body) {
          let detail = "";
          try {
            detail = (await res.json())?.error ?? "";
          } catch {}
          throw new Error(detail || `Request failed (${res.status})`);
        }
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const { events, rest } = parseSSE(buffer);
          buffer = rest;
          events.forEach(apply);
        }
        // drop an empty assistant bubble (e.g. reply was only a form)
        setMessages((prev) => prev.filter((m) => !(m.id === assistantId && m.kind === "text" && m.text === "")));
      } catch (err) {
        if ((err as Error).name === "AbortError") return;
        setMessages((prev) => [
          ...prev.filter((m) => !(m.id === assistantId && m.text === "")),
          {
            id: uid(),
            role: "assistant",
            kind: "error",
            text: (err as Error).message || "Something went wrong. Please try again.",
          },
        ]);
      } finally {
        setIsStreaming(false);
      }
    },
    [endpoint, isStreaming, patchAssistant],
  );

  const retry = useCallback(() => {
    if (lastUserText) {
      // remove the failed user turn so it is not duplicated
      setMessages((prev) => {
        const idx = [...prev].reverse().findIndex((m) => m.role === "user");
        if (idx === -1) return prev.filter((m) => m.kind !== "error");
        const cut = prev.length - 1 - idx;
        return prev.slice(0, cut);
      });
      void send(lastUserText);
    }
  }, [lastUserText, send]);

  const addStatus = useCallback((text: string) => {
    setMessages((prev) => [...prev, { id: uid(), role: "assistant", kind: "status", text }]);
  }, []);

  // Ends the conversation: stops any reply in progress, clears the messages and starts a new server-side session.
  const reset = useCallback(() => {
    abortRef.current?.abort();
    setIsStreaming(false);
    setLastUserText(null);
    setMessages([GREETING]);
    sessionRef.current = newSessionId();
  }, []);

  return { messages, isStreaming, send, retry, addStatus, reset };
}
