"use client";

import type { ReactNode } from "react";

export const OPEN_CHAT_EVENT = "open-chat";

export function OpenChatButton({
  children,
  message,
  className,
}: {
  children: ReactNode;
  message?: string;
  className?: string;
}) {
  return (
    <button
      type="button"
      className={className}
      onClick={() => window.dispatchEvent(new CustomEvent(OPEN_CHAT_EVENT, { detail: { message } }))}
    >
      {children}
    </button>
  );
}
