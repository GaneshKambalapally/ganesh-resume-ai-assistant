"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { OPEN_CHAT_EVENT } from "../OpenChatButton";
import { MessageBubble } from "./MessageBubble";
import { useChatStream } from "./useChatStream";

const SUGGESTIONS = [
  "What is Ganesh's education?",
  "Tell me about his projects",
  "Is he available for an interview?",
  "I would like to schedule an interview",
];

export function ChatWidget() {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const { messages, isStreaming, send, retry, addStatus, reset } = useChatStream();
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const launcherRef = useRef<HTMLButtonElement>(null);
  const sendRef = useRef(send);
  useEffect(() => {
    sendRef.current = send;
  }, [send]);

  // keep the newest message in view
  useEffect(() => {
    const el = listRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, open]);

  // open from anywhere on the page (hero buttons etc.)
  useEffect(() => {
    function onOpen(e: Event) {
      setOpen(true);
      const message = (e as CustomEvent<{ message?: string }>).detail?.message;
      if (message) setTimeout(() => void sendRef.current(message), 50);
    }
    window.addEventListener(OPEN_CHAT_EVENT, onOpen);
    return () => window.removeEventListener(OPEN_CHAT_EVENT, onOpen);
  }, []);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  // Minimize hides the window and keeps the conversation; close ends it (messages cleared, new session).
  const minimize = useCallback(() => {
    setOpen(false);
    setTimeout(() => launcherRef.current?.focus(), 0);
  }, []);
  const close = useCallback(() => {
    reset();
    setDraft("");
    minimize();
  }, [reset, minimize]);

  function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    const text = draft.trim();
    if (!text || isStreaming) return;
    setDraft("");
    void send(text);
  }

  return (
    <>
      {!open && (
        <div className="fixed bottom-4 right-4 z-50">
          <button
            ref={launcherRef}
            type="button"
            onClick={() => setOpen(true)}
            aria-label="Open chat assistant"
            className="relative flex h-16 w-16 items-center justify-center rounded-full border-[3px] border-white bg-brand shadow-xl ring-1 ring-black/10 transition-transform hover:scale-105"
          >
            <Image src="/ganesh-avatar.png" alt="" width={128} height={128} className="h-full w-full rounded-full object-cover object-center" />
            <span aria-hidden="true" className="absolute bottom-0 right-0 h-4 w-4 rounded-full border-2 border-white bg-[#4ade80]" />
          </button>
        </div>
      )}

      {open && (
        <section
          role="dialog"
          aria-label="Chat with Ganesh's assistant"
          onKeyDown={(e) => e.key === "Escape" && minimize()}
          className="fixed bottom-4 right-4 z-50 flex h-[min(36rem,calc(100dvh-2rem))] w-[min(26rem,calc(100vw-2rem))] flex-col overflow-hidden rounded-2xl border border-border bg-background shadow-2xl"
        >
          <header className="flex items-center justify-between border-b border-border bg-surface px-4 py-3">
            <div className="flex items-center gap-2">
              <Image src="/ganesh-avatar.png" alt="" width={64} height={64} className="h-8 w-8 rounded-full border border-brand object-cover object-center" />
              <div>
                <p className="text-sm font-semibold leading-tight">Ganesh&apos;s assistant</p>
                <p className="text-xs text-muted">AI assistant, answers from his profile</p>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={minimize}
                aria-label="Minimize chat"
                title="Minimize (keeps the conversation)"
                className="flex h-8 w-8 items-center justify-center rounded-md text-muted hover:bg-surface-2 hover:text-foreground"
              >
                <span aria-hidden="true">&minus;</span>
              </button>
              <button
                type="button"
                onClick={close}
                aria-label="Close chat"
                title="Close (ends the conversation)"
                className="flex h-8 w-8 items-center justify-center rounded-md text-muted hover:bg-surface-2 hover:text-foreground"
              >
                <span aria-hidden="true">✕</span>
              </button>
            </div>
          </header>

          <div ref={listRef} role="log" aria-live="polite" aria-busy={isStreaming} aria-label="Conversation" className="flex-1 space-y-3 overflow-y-auto p-3">
            {messages.map((m) => (
              <MessageBubble
                key={m.id}
                message={m}
                onRetry={retry}
                onFormSubmitted={addStatus}
              />
            ))}
            {messages.length === 1 && (
              <ul className="flex flex-wrap gap-2 pt-1" aria-label="Suggested questions">
                {SUGGESTIONS.map((s) => (
                  <li key={s}>
                    <button
                      type="button"
                      onClick={() => void send(s)}
                      disabled={isStreaming}
                      className="rounded-full border border-border bg-surface px-3 py-1 text-xs hover:bg-surface-2 disabled:opacity-50"
                    >
                      {s}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <form onSubmit={onSubmit} className="flex gap-2 border-t border-border bg-surface p-3">
            <label htmlFor="chat-input" className="sr-only">
              Message
            </label>
            <input
              id="chat-input"
              ref={inputRef}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              maxLength={1000}
              autoComplete="off"
              placeholder="Ask about experience, projects, availability..."
              className="min-w-0 flex-1 rounded-md border border-border bg-background px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={isStreaming || !draft.trim()}
              className="rounded-md bg-accent px-3 py-2 text-sm font-medium text-accent-fg disabled:opacity-50"
            >
              Send
            </button>
          </form>
          <p className="border-t border-border bg-surface px-3 pb-2 pt-1 text-[11px] leading-snug text-muted">
            AI assistant: answers can be wrong. Messages are processed by an AI provider, so please do not share sensitive details.{" "}
            <Link href="/privacy" className="underline">
              Privacy
            </Link>
          </p>
        </section>
      )}
    </>
  );
}
