import Link from "next/link";
import { profile } from "@/content/profile";

export function Footer() {
  return (
    <footer className="overflow-hidden bg-navy px-4 py-5 text-center text-xs text-slate-300">
      <p>
        © <span className="text-brand-light">{profile.name}</span> · Questions? Use the chat assistant at the bottom right. ·{" "}
        <Link href="/privacy" className="underline hover:text-white">
          Privacy
        </Link>
      </p>
    </footer>
  );
}
