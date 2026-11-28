import Image from "next/image";
import type { ChatMessage } from "@/lib/chat-types";
import { FormCard } from "./FormCard";

type Props = { message: ChatMessage; onRetry: () => void; onFormSubmitted: (summary: string) => void };

export function TypingIndicator({ label = "Assistant is typing" }: { label?: string }) {
  return (
    <span role="status" aria-label={label} className="inline-flex items-center gap-1 py-1">
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-muted" />
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-muted" />
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-muted" />
    </span>
  );
}

export function MessageBubble({ message, onRetry, onFormSubmitted }: Props) {
  if (message.kind === "form") {
    return (
      <div className="w-full">
        <FormCard prefill={message.form} onSubmitted={onFormSubmitted} />
      </div>
    );
  }

  if (message.kind === "status") {
    return <p className="mx-auto max-w-[90%] rounded-md bg-surface-2 px-3 py-2 text-center text-xs text-muted">{message.text}</p>;
  }

  if (message.kind === "error") {
    return (
      <div role="alert" className="max-w-[90%] rounded-xl border border-red-400/60 bg-red-500/10 px-3 py-2 text-sm">
        <p>{message.text}</p>
        <button type="button" onClick={onRetry} className="mt-1 text-xs font-medium text-accent underline">
          Retry
        </button>
      </div>
    );
  }

  const isUser = message.role === "user";
  return (
    <div className={`flex items-end gap-2 ${isUser ? "justify-end" : "justify-start"}`}>
      {!isUser && (
        <Image src="/ganesh-avatar.png" alt="" width={48} height={48} className="h-6 w-6 shrink-0 rounded-full border border-border object-cover object-center" />
      )}
      <div
        className={`max-w-[88%] whitespace-pre-wrap break-words rounded-2xl px-3 py-2 text-sm leading-relaxed ${
          isUser ? "bg-accent text-accent-fg" : "border border-border bg-surface"
        }`}
      >
        {message.toolActivity && <p className="mb-1 text-xs italic text-muted">{message.toolActivity}</p>}
        {message.text || (!message.toolActivity && !isUser ? <TypingIndicator /> : null)}
        {message.sources && message.sources.length > 0 && (
          <p className="mt-2 border-t border-border pt-1 text-xs text-muted">
            Source: {message.sources.map((s) => (s.section ? `${s.file} (${s.section})` : s.file)).join(", ")}
          </p>
        )}
      </div>
    </div>
  );
}
