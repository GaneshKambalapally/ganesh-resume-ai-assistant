import Link from "next/link";
import { profile } from "@/content/profile";

export function Footer() {
  return (
    <footer className="bg-navy py-4 text-center text-xs text-slate-400">
      <p>
        © <span className="text-brand-light">{profile.name}</span> · Questions? Use the chat assistant at the bottom right. ·{" "}
        <Link href="/privacy" className="underline hover:text-white">
          Privacy
        </Link>
      </p>
    </footer>
  );
}
