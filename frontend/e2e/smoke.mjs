// Browser smoke test (uses the system Chrome; no browser download).
// Usage: start the app (npm run start -- -p 3100), then: node e2e/smoke.mjs http://localhost:3100
import { chromium } from "playwright-core";
import AxeBuilder from "@axe-core/playwright";
import { existsSync } from "node:fs";

const base = process.argv[2] ?? "http://localhost:3100";
const chromePaths = [
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
];
const executablePath = chromePaths.find(existsSync);
if (!executablePath) throw new Error("No Chrome/Edge found");

let failures = 0;
const check = (name, ok, extra = "") => {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? "  " + extra : ""}`);
  if (!ok) failures++;
};

const idle = (page) => page.locator('[role="log"][aria-busy="false"]').waitFor({ timeout: 10000 });

const browser = await chromium.launch({ executablePath, headless: true });
const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
const page = await ctx.newPage();
const consoleErrors = [];
page.on("console", (m) => m.type() === "error" && consoleErrors.push(m.text()));
page.on("pageerror", (e) => consoleErrors.push(String(e)));

await page.goto(base, { waitUntil: "networkidle" });

// one-pager: short intro only, details live in the PDF and the chat
check("hero shows name", (await page.locator("h1").innerText()).replace(/\s+/g, " ").includes("Ganesh Kambalapally"));
const bodyText = await page.locator("body").innerText();
for (const id of ["about", "skills", "experience", "projects", "certifications", "education", "contact"]) {
  check(`section #${id} present`, await page.locator(`#${id}`).isVisible());
}
check("nav links to every section", (await page.locator('nav[aria-label="Primary"] a').count()) === 7);
check("experience shown: TCS and Wipro", bodyText.includes("Tata Consultancy Services") && bodyText.includes("Wipro"));
check("4 certifications", (await page.locator("#certifications h3").count()) === 4);
check("interview availability card removed", !bodyText.includes("Interview availability"));
check("no sample-file content leaked (fraud-risk career, placeholder phone)", !/Osmania|CAMS|90000 00000|Senior Fraud Risk Analyst/.test(bodyText));
check("profile photo loads", await page.getByRole("img", { name: /Avatar of Ganesh/ }).evaluate((i) => i.complete && i.naturalWidth > 0));
check("points to the resume PDF", (await page.getByRole("link", { name: /view full resume/i }).getAttribute("href")) === "/Ganesh_Kambalapally_Resume.pdf");

// 1.5 resume download link is served
const pdf = await page.request.get(base + "/Ganesh_Kambalapally_Resume.pdf");
check("resume PDF served", pdf.ok() && (pdf.headers()["content-type"] ?? "").includes("pdf"));

// 1.2 theme toggle + persistence
const wasDark = await page.evaluate(() => document.documentElement.classList.contains("dark"));
await page.getByRole("button", { name: /switch to (dark|light) theme/i }).click();
const nowDark = await page.evaluate(() => document.documentElement.classList.contains("dark"));
check("theme toggles", wasDark !== nowDark);
await page.reload({ waitUntil: "networkidle" });
check("theme persists after reload", (await page.evaluate(() => document.documentElement.classList.contains("dark"))) === nowDark);

// 1.7 widget opens / closes
await page.getByRole("button", { name: "Open chat assistant" }).click();
const dialog = page.getByRole("dialog");
check("chat dialog opens", await dialog.isVisible());
await page.keyboard.press("Escape");
check("Escape closes chat", !(await dialog.isVisible()));

// 1.8 / 1.10 streaming reply via suggestion chip, with tool indicator + source
await page.getByRole("button", { name: "Open chat assistant" }).click();
await page.getByRole("button", { name: "Tell me about his projects" }).click();
await page.getByText("Searching Ganesh's profile...").waitFor({ timeout: 3000 }).then(
  () => check("tool activity shown while streaming", true),
  () => check("tool activity shown while streaming", false),
);
await page.getByText(/Source: projects\.md/).waitFor({ timeout: 8000 });
check("chat header and message avatars use the photo", (await dialog.locator("img[src*=ganesh]").count()) >= 2);
check("streamed reply with source rendered", (await dialog.innerText()).includes("Playwright"));

// typed message + Enter
await idle(page);
await page.locator("#chat-input").fill("hello there");
await page.locator("#chat-input").press("Enter");
await page.getByText(/I can answer questions about Ganesh/).waitFor({ timeout: 8000 });
check("typed message gets reply", true);

// 1.9 form card renders inline and validates
await idle(page);
await page.locator("#chat-input").fill("I would like to schedule an interview");
await page.locator("#chat-input").press("Enter");
const form = page.getByRole("form", { name: "Interview request" });
await form.waitFor({ timeout: 8000 });
check("form card renders inline", await form.isVisible());
await form.getByRole("button", { name: /send request/i }).click();
check("form blocks empty submit (native validation)", await form.getByRole("button", { name: /send request/i }).isEnabled());
await form.getByLabel("Organisation name").fill("Acme");
await form.getByLabel("Role", { exact: true }).fill("AI Engineer");
await form.getByLabel("Your email").fill("hr@example.com");
const future = new Date(Date.now() + 3 * 864e5).toISOString().slice(0, 10);
await form.getByLabel("Date", { exact: true }).fill(future);
await form.getByLabel("Time", { exact: true }).fill("10:00");
await form.getByRole("button", { name: /send request/i }).click();
await page.getByText(/Demo only: nothing was sent/).waitFor({ timeout: 3000 });
check("form submit shows demo status (nothing sent)", true);

// error + retry
await idle(page);
await page.locator("#chat-input").fill("__error__");
await page.locator("#chat-input").press("Enter");
const alert = dialog.getByRole("alert");
await alert.waitFor({ timeout: 5000 });
check("error state shown", await alert.isVisible());
await alert.getByRole("button", { name: "Retry" }).click();
await alert.waitFor({ timeout: 5000 });
check("retry re-sends (error again, single bubble)", (await dialog.getByRole("alert").count()) === 1);

// session id persisted
check("session id stored", !!(await page.evaluate(() => sessionStorage.getItem("chat-session"))));

// minimize keeps the conversation, close ends it (new session, messages cleared)
const sid1 = await page.evaluate(() => sessionStorage.getItem("chat-session"));
const msgCount = await dialog.getByRole("log").locator("> *").count();
await dialog.getByRole("button", { name: "Minimize chat" }).click();
check("minimize hides the chat", !(await dialog.isVisible()));
await page.getByRole("button", { name: "Open chat assistant" }).click();
check("minimize keeps the conversation", (await dialog.getByRole("log").locator("> *").count()) === msgCount && msgCount > 1);
await dialog.getByRole("button", { name: "Close chat" }).click();
check("close hides the chat", !(await dialog.isVisible()));
await page.getByRole("button", { name: "Open chat assistant" }).click();
check("close clears the conversation and starts a new session",
  (await dialog.getByText("hello there").count()) === 0 && (await page.evaluate(() => sessionStorage.getItem("chat-session"))) !== sid1);
await dialog.getByRole("button", { name: "Minimize chat" }).click();

// hero button opens chat and sends a message
await page.reload({ waitUntil: "networkidle" });
await page.getByRole("button", { name: "Schedule an interview" }).first().click();
await page.getByRole("form", { name: "Interview request" }).waitFor({ timeout: 8000 });
check("hero 'Schedule an interview' opens chat + form", true);

// 1.6 accessibility (axe) light and dark, desktop
for (const scheme of ["light", "dark"]) {
  await page.evaluate((s) => document.documentElement.classList.toggle("dark", s === "dark"), scheme);
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  check(`axe: no violations (${scheme})`, results.violations.length === 0,
    results.violations.map((v) => `${v.id}(${v.nodes.length})`).join(","));
  if (results.violations.length) for (const v of results.violations) console.log("   ", v.id, v.help, v.nodes[0]?.target?.join(" "));
}

// responsive: no horizontal overflow at phone width, chat panel fits
const mobile = await browser.newContext({ viewport: { width: 375, height: 700 }, isMobile: true });
const mp = await mobile.newPage();
await mp.goto(base, { waitUntil: "networkidle" });
check("mobile: no horizontal scroll", await mp.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
await mp.getByRole("button", { name: "Open chat assistant" }).click();
const box = await mp.getByRole("dialog").boundingBox();
check("mobile: chat panel fits viewport", !!box && box.x >= 0 && box.x + box.width <= 375 && box.y >= 0 && box.y + box.height <= 700);

check("no console errors", consoleErrors.length === 0, consoleErrors.slice(0, 3).join(" | "));

await browser.close();
console.log(failures ? `\n${failures} check(s) FAILED` : "\nAll checks passed");
process.exit(failures ? 1 : 0);
