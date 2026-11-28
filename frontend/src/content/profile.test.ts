import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { profile, type Role } from "./profile";

const kbDir = path.resolve(__dirname, "../../../knowledge_base");
const kb = (file: string) => readFileSync(path.join(kbDir, file), "utf-8");
// The knowledge base is private and not in the public repo: tests that compare against it skip on a fresh clone.
const kbIt = existsSync(kbDir) ? it : it.skip;

describe("profile content matches the knowledge base", () => {
  it("has no unfilled placeholders", () => {
    expect(JSON.stringify(profile)).not.toMatch(/\[URL to add\]|TODO|TBD/i);
  });

  kbIt("lists the four certifications with the names used in the knowledge base", () => {
    const certs = kb("certifications.md");
    expect(profile.certifications).toHaveLength(4);
    for (const c of profile.certifications) {
      const base = c.name.replace(/ \(syllabus 2018\)/, "").replace(/ \(v5\)/, "");
      expect(certs, c.name).toContain(base.split(" (")[0]);
    }
    // scores and percentages are intentionally not shown on the website
    expect(JSON.stringify(profile.certifications)).not.toMatch(/734|769|pass 720/i);
    expect(JSON.stringify(profile.education)).not.toMatch(/%/);
  });

  kbIt("agrees with the recruiter FAQ and availability documents", () => {
    expect(kb("recruiter_faq.md")).toContain("45 days");
    expect(profile.stats.some((s) => s.value === "45 days")).toBe(true);
    const avail = kb("interview_availability.md");
    expect(avail).toContain("9 AM to 12 PM");
    expect(avail).toContain("6 PM to 9 PM");
    expect(profile.availability.summary).toContain("9 AM - 12 PM");
    expect(profile.availability.summary).toContain("6 PM - 9 PM");
  });

  it("describes the chatbot project as in progress, not live", () => {
    const p = profile.projects.find((x) => x.name.startsWith("Web-based resume"));
    expect(p?.status).toBe("In progress");
  });

  it("does not claim a 2016 start as Agentic AI Engineer", () => {
    const tcs = profile.experience[0];
    const current: Role = tcs.roles[0];
    expect(current.title).toBe("Agentic AI Engineer");
    expect(current.period).toMatch(/last 2 years/);
  });

  kbIt("education entries exist in the knowledge base", () => {
    const edu = kb("education.md");
    for (const e of profile.education) {
      expect(edu).toContain(e.institution);
    }
  });
});
