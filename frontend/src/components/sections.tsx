import Image from "next/image";
import type { ReactNode } from "react";
import { profile, type Role } from "@/content/profile";
import { OpenChatButton } from "./OpenChatButton";

// Portfolio sections in the owner's ganesh-portfolio.html style (navy hero, blue accent, light/dark cards).
// All content comes from src/content/profile.ts (the real resume), not from the HTML sample.

function Section({
  id,
  label,
  title,
  accent,
  alt,
  children,
}: {
  id: string;
  label: string;
  title: string;
  accent?: string; // part of the title rendered in blue
  alt?: boolean; // alternate background band
  children: ReactNode;
}) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={`px-4 py-14 sm:px-8 ${alt ? "bg-background" : "bg-surface"}`}>
      <div className="mx-auto max-w-5xl">
        <p className="mb-1 text-[0.7rem] font-bold uppercase tracking-[0.2em] text-accent">{label}</p>
        <h2 id={`${id}-title`} className="mb-8 text-[clamp(1.5rem,3vw,2.2rem)] font-extrabold text-foreground">
          {title} {accent && <span className="text-accent">{accent}</span>}
        </h2>
        {children}
      </div>
    </section>
  );
}

export function Hero() {
  const [first, last] = profile.name.split(" ");
  return (
    <section id="home" aria-labelledby="hero-title" className="bg-navy px-4 pb-10 pt-10 sm:px-8">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-12">
        <div className="min-w-[260px] flex-1">
          <p className="mb-4 inline-block rounded-full border border-brand/40 bg-brand/20 px-4 py-1 text-[0.72rem] font-semibold uppercase tracking-[0.15em] text-brand-light">
            Open to new opportunities
          </p>
          <h1 id="hero-title" className="text-[clamp(2.2rem,6vw,3.6rem)] font-extrabold leading-[1.1] text-white">
            {first}
            <br />
            <span className="text-brand-light">{last}</span>
          </h1>
          <p className="mt-1 text-lg font-semibold text-slate-300">{profile.headline}</p>
          <p className="mt-3 max-w-lg text-[0.97rem] leading-relaxed text-slate-400">{profile.tagline}</p>

          <dl className="my-5 flex flex-wrap items-start gap-7">
            {profile.stats.map((s) => (
              <div key={s.label} className="flex flex-col">
                <dd className="order-first text-3xl font-extrabold leading-none text-brand-light">{s.value}</dd>
                <dt className="mt-1 max-w-32 text-[0.68rem] uppercase tracking-wider text-slate-400">{s.label}</dt>
              </div>
            ))}
          </dl>

          <div className="flex flex-wrap gap-3">
            <OpenChatButton className="rounded-lg border-2 border-brand bg-brand px-6 py-3 text-sm font-bold text-white hover:brightness-110">
              Ask my AI assistant
            </OpenChatButton>
            <OpenChatButton
              message="I would like to schedule an interview"
              className="rounded-lg border-2 border-white/25 px-6 py-3 text-sm font-bold text-white hover:border-brand-light hover:text-brand-light"
            >
              Schedule an interview
            </OpenChatButton>
            <a
              href={profile.resumePdf}
              target="_blank"
              rel="noopener noreferrer"
              className="rounded-lg border-2 border-white/25 px-6 py-3 text-sm font-bold text-white hover:border-brand-light hover:text-brand-light"
            >
              View full resume (PDF)
            </a>
          </div>
        </div>

        <div className="relative h-44 w-44 shrink-0 sm:h-48 sm:w-48">
          <Image
            src="/ganesh-avatar.png"
            alt={`Avatar of ${profile.name}`}
            width={384}
            height={384}
            priority
            className="h-full w-full rounded-full border-[3px] border-brand object-cover object-center"
          />
          <span className="absolute -right-2 bottom-1.5 whitespace-nowrap rounded-full bg-gold px-2.5 py-1 text-[0.62rem] font-extrabold tracking-wide text-navy">
            12 YRS EXP
          </span>
        </div>
      </div>
    </section>
  );
}

const highlights = [
  { icon: "🤖", title: "Agentic AI Engineer", sub: "2 years building LLM, RAG and agent-based systems" },
  { icon: "🧪", title: "Test Automation", sub: "Playwright, Selenium, Jira + Xray, CI/CD" },
  { icon: "🏦", title: "BFSI Domain", sub: "Insurance and banking, plus fraud risk at Wipro" },
  { icon: "🛡️", title: "Evaluation and Safety", sub: "Ragas, LLM-as-judge, guardrails, PII redaction" },
];

export function About() {
  const { goals } = profile;
  return (
    <Section id="about" label="About me" title="Who I" accent="Am" alt>
      <div className="grid gap-10 md:grid-cols-2">
        <div className="space-y-4 text-[0.95rem] leading-[1.85] text-muted">
          {profile.summary.map((p) => (
            <p key={p}>{p}</p>
          ))}
          <p>{profile.recognition}</p>
          <p>
            <strong className="text-foreground">Looking for:</strong> {goals.targetRoles.join(", ")}. {goals.openTo}
          </p>
        </div>
        <div className="flex flex-col gap-3">
          {highlights.map((h) => (
            <div key={h.title} className="flex items-center gap-3 rounded-xl border-l-4 border-brand bg-surface p-4 shadow-sm">
              <span aria-hidden="true" className="text-2xl">
                {h.icon}
              </span>
              <div>
                <h3 className="text-sm font-bold text-foreground">{h.title}</h3>
                <p className="text-xs text-muted">{h.sub}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </Section>
  );
}

export function Skills() {
  return (
    <Section id="skills" label="Expertise" title="Core" accent="Skills">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {profile.skills.map((g) => (
          <div key={g.group} className="rounded-2xl border border-border bg-background p-5">
            <h3 className="mb-3 text-[0.7rem] font-bold uppercase tracking-[0.15em] text-accent">{g.group}</h3>
            <ul className="flex flex-wrap gap-1.5">
              {g.items.map((i) => (
                <li key={i} className="rounded-full border border-border bg-surface px-3 py-1 text-xs font-medium text-foreground">
                  {i}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </Section>
  );
}

export function Experience() {
  return (
    <Section id="experience" label="Career journey" title="Work" accent="Experience" alt>
      <ol className="grid gap-5 md:grid-cols-2">
        {profile.experience.map((job) => (
          <li key={job.company} className="rounded-2xl border border-border bg-surface p-5 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h3 className="font-bold text-foreground">{job.company}</h3>
                <p className="text-sm font-semibold text-accent">{job.domain}</p>
              </div>
              <span className="whitespace-nowrap rounded-full bg-accent-soft px-3 py-0.5 text-xs font-semibold text-accent">
                {job.period}
              </span>
            </div>
            <ul className="mt-4 space-y-3 border-l-2 border-brand/30 pl-4">
              {(job.roles as readonly Role[]).map((r) => (
                <li key={r.title} className="relative">
                  <span aria-hidden="true" className="absolute -left-[22px] top-1.5 h-2.5 w-2.5 rounded-full bg-brand" />
                  <p className="text-sm font-bold text-foreground">
                    {r.title}
                    {r.period && <span className="ml-2 text-xs font-normal text-muted">({r.period})</span>}
                  </p>
                  <p className="text-xs leading-relaxed text-muted">{r.brief}</p>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </Section>
  );
}

export function Projects() {
  return (
    <Section id="projects" label="Portfolio" title="Key" accent="Projects">
      <div className="grid gap-5 md:grid-cols-2">
        {profile.projects.map((p, i) => (
          <article key={p.name} className="relative overflow-hidden rounded-2xl border border-brand/25 bg-navy p-6 text-white">
            <span aria-hidden="true" className="absolute inset-x-0 top-0 h-[3px] bg-gradient-to-r from-brand to-brand-light" />
            <div className="flex items-start justify-between">
              <span aria-hidden="true" className="text-2xl">{i === 0 ? "🧪" : "💬"}</span>
              <span className="rounded-full bg-brand/20 px-3 py-0.5 text-[0.7rem] font-semibold text-brand-light">{p.status}</span>
            </div>
            <h3 className="mb-1 mt-2 font-bold">{p.name}</h3>
            <p className="mb-2 text-[0.7rem] uppercase tracking-wider text-slate-400">{p.type}</p>
            <p className="mb-4 text-[0.82rem] leading-relaxed text-slate-300">{p.summary}</p>
            <ul className="flex flex-wrap gap-1.5" aria-label="Technologies">
              {p.tech.map((t) => (
                <li key={t} className="rounded-full bg-brand/15 px-2.5 py-0.5 text-[0.7rem] font-semibold text-brand-light">
                  {t}
                </li>
              ))}
            </ul>
          </article>
        ))}
      </div>
    </Section>
  );
}

const certIcons = ["🤖", "🎓", "♿", "🧪"];

export function Certifications() {
  return (
    <Section id="certifications" label="Credentials" title="" accent="Certifications" alt>
      <div className="grid gap-4 sm:grid-cols-2">
        {profile.certifications.map((c, i) => (
          <div key={c.name} className="relative flex items-start gap-3 overflow-hidden rounded-2xl border border-brand/20 bg-navy p-5 text-white">
            <span aria-hidden="true" className="text-2xl">
              {certIcons[i] ?? "🏅"}
            </span>
            <div>
              <h3 className="mb-1 text-sm font-bold">{c.name}</h3>
              <p className="mb-2 text-xs leading-relaxed text-slate-400">
                {c.issuer} · {c.date}. {c.detail}
              </p>
              <span className="inline-block rounded-full border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-0.5 text-[0.66rem] font-bold tracking-wide text-emerald-400">
                Earned
              </span>
            </div>
            <span aria-hidden="true" className="absolute inset-x-0 bottom-0 h-0.5 bg-gradient-to-r from-brand to-transparent" />
          </div>
        ))}
      </div>
    </Section>
  );
}

export function Education() {
  return (
    <Section id="education" label="Academic background" title="" accent="Education">
      <div className="grid gap-4 md:grid-cols-3">
        {profile.education.map((e, i) => (
          <div key={e.level} className="flex items-start gap-4 rounded-2xl border border-border bg-background p-5 shadow-sm">
            <span aria-hidden="true" className="text-3xl">
              {i === 0 ? "🎓" : "📘"}
            </span>
            <div>
              <h3 className="font-bold text-foreground">{e.level}</h3>
              <p className="text-sm font-semibold text-accent">{e.institution}</p>
              <p className="text-xs text-muted">
                {e.board} · {e.year}
              </p>
            </div>
          </div>
        ))}
      </div>
    </Section>
  );
}

export function Contact() {
  const { links } = profile;
  const items: { icon: string; label: string; value: string; href?: string; external?: boolean }[] = [
    { icon: "✉️", label: "Email", value: profile.email, href: `mailto:${profile.email}` },
    ...(links.linkedin ? [{ icon: "💼", label: "LinkedIn", value: "Profile", href: links.linkedin, external: true }] : []),
    ...(links.github ? [{ icon: "💻", label: "GitHub", value: "Profile", href: links.github, external: true }] : []),
    { icon: "📞", label: "Phone", value: profile.phone, href: `tel:${profile.phone.replace(/\s/g, "")}` },
    { icon: "📍", label: "Location", value: profile.location },
  ];
  const cls = "flex items-center gap-3 rounded-xl border border-border bg-surface p-4 text-foreground shadow-sm no-underline";
  return (
    <Section id="contact" label="Let's connect" title="Get in" accent="Touch" alt>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {items.map((it) => {
          const inner = (
            <>
              <span aria-hidden="true" className="text-2xl">
                {it.icon}
              </span>
              <span className="min-w-0">
                <span className="block text-sm font-bold">{it.label}</span>
                <span className="block break-words text-xs text-muted">{it.value}</span>
              </span>
            </>
          );
          return it.href ? (
            <a
              key={it.label}
              href={it.href}
              className={`${cls} hover:border-brand`}
              {...(it.external ? { target: "_blank", rel: "noopener noreferrer" } : {})}
            >
              {inner}
            </a>
          ) : (
            <div key={it.label} className={cls}>
              {inner}
            </div>
          );
        })}
      </div>
      <p className="mt-6 text-sm text-muted">
        Want to talk?{" "}
        <OpenChatButton message="Are you available for an interview this week?" className="font-semibold text-accent underline">
          Ask the assistant about availability
        </OpenChatButton>
        .
      </p>
    </Section>
  );
}
