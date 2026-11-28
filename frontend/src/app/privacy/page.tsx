import type { Metadata } from "next";
import Link from "next/link";
import { profile } from "@/content/profile";

export const metadata: Metadata = {
  title: `Privacy | ${profile.name}`,
  description: "How the chat assistant and the interview request form handle your data.",
};

export default function PrivacyPage() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-12">
      <h1 className="text-2xl font-bold">Privacy</h1>
      <p className="mt-2 text-sm text-muted">How this site handles what you type into the chat and the interview request form.</p>

      <h2 className="mt-8 text-lg font-semibold">The chat assistant</h2>
      <ul className="mt-2 list-disc space-y-2 pl-5 text-sm">
        <li>The assistant is an AI. It answers from {profile.name}&apos;s profile documents and can be wrong; please check anything important.</li>
        <li>Your messages are processed by an AI provider (Groq) to produce answers. Please do not share sensitive personal information in the chat.</li>
        <li>The conversation is kept in the server&apos;s memory only for the time you chat, and is not stored in a database. Closing the chat window ends your session and clears it.</li>
      </ul>

      <h2 className="mt-8 text-lg font-semibold">Interview requests</h2>
      <ul className="mt-2 list-disc space-y-2 pl-5 text-sm">
        <li>If you send an interview request, the organisation, role, email address, requested time, timezone and format are stored so {profile.name} can review and reply.</li>
        <li>The request is sent to {profile.name} for approval, and a reply is emailed to the address you gave. Your details are used for nothing else.</li>
        <li>Requests are deleted automatically 90 days after they are decided or expire.</li>
        <li>The assistant only checks whether a time is free or busy. It never sees or reveals calendar details.</li>
      </ul>

      <h2 className="mt-8 text-lg font-semibold">Deleting your data</h2>
      <p className="mt-2 text-sm">
        To have a request removed sooner, email{" "}
        <a className="underline" href={`mailto:${profile.email}`}>
          {profile.email}
        </a>{" "}
        and mention the address you used.
      </p>

      <p className="mt-10 text-sm">
        <Link href="/" className="underline">
          Back to the home page
        </Link>
      </p>
    </div>
  );
}
