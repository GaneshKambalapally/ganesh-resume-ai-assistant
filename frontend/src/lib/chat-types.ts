// Chat protocol shared by the widget, the Next.js proxy route and (later) the FastAPI backend.
// The server streams Server-Sent Events; each `data:` line holds one JSON ChatEvent.

export type SourceRef = { file: string; section?: string };

export type ScheduleFormPrefill = {
  date?: string; // YYYY-MM-DD
  time?: string; // HH:mm
  timezone?: string; // IANA name
  format?: "video" | "phone" | "in-person";
};

export type ChatEvent =
  | { type: "token"; text: string }
  | { type: "tool_start"; name: string }
  | { type: "tool_end"; name: string }
  | { type: "sources"; sources: SourceRef[] }
  | { type: "form"; form: ScheduleFormPrefill }
  | { type: "status"; text: string }
  | { type: "done" }
  | { type: "error"; message: string };

export type MessageKind = "text" | "form" | "status" | "error";

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  kind: MessageKind;
  text: string;
  sources?: SourceRef[];
  form?: ScheduleFormPrefill;
  toolActivity?: string; // e.g. "Searching profile..." while a tool runs
};

export type ChatRequest = { message: string; sessionId: string };
