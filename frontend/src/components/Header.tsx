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
    <header className="sticky top-0 z-40 bg-[#4f0388]/85 px-4 backdrop-blur sm:px-8">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4">
        <a href="#home" className="font-display text-2xl font-black tracking-tight text-white" aria-label={`${profile.name}, back to top`}>
          G<span className="text-brand-light">.</span>K
        </a>
        <nav aria-label="Primary" className="hidden items-center gap-7 lg:flex">
          {nav.map((n) => (
            <a key={n.href} href={n.href} className="text-[0.95rem] font-medium text-white/85 hover:text-brand-light">
              {n.label}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <a
            href={profile.resumePdf}
            download
            className="rounded-xl bg-[#111] px-4 py-2.5 text-sm font-semibold text-white hover:bg-black sm:px-5"
          >
            Download resume <span aria-hidden="true">→</span>
          </a>
        </div>
      </div>
    </header>
  );
}
