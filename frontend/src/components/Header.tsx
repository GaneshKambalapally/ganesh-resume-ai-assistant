import { profile } from "@/content/profile";
import { ThemeToggle } from "./ThemeToggle";

const nav = [
  { href: "#about", label: "About" },
  { href: "#skills", label: "Skills" },
  { href: "#experience", label: "Experience" },
  { href: "#projects", label: "Projects" },
  { href: "#certifications", label: "Certifications" },
  { href: "#education", label: "Education" },
  { href: "#contact", label: "Contact" },
];

export function Header() {
  return (
    <header className="sticky top-0 z-40 border-b-2 border-brand bg-navy px-4 sm:px-8">
      <div className="mx-auto flex h-14 max-w-5xl items-center justify-between gap-4">
        <a href="#home" className="text-xl font-extrabold text-white" aria-label={`${profile.name}, back to top`}>
          G<span className="text-brand-light">.</span>K
        </a>
        <nav aria-label="Primary" className="hidden items-center gap-5 lg:flex">
          {nav.map((n) => (
            <a key={n.href} href={n.href} className="text-xs font-semibold uppercase tracking-wide text-slate-400 hover:text-brand-light">
              {n.label}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <a
            href={profile.resumePdf}
            download
            className="rounded-lg border-2 border-white/25 px-4 py-1.5 text-xs font-bold uppercase tracking-wide text-white hover:border-brand-light hover:text-brand-light"
          >
            Download resume
          </a>
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
