# Stage 1 report: resume site and chat UI shell

Run from `frontend/`:
- `npm run lint`, `npm run typecheck`, `npm test` (17 unit tests), `npm run build`
- `npm run start -- -p 3100` then `npm run e2e` (browser smoke test, 31 checks, uses system Chrome)

| Task | Result |
|---|---|
| 1.1 Scaffold | Next.js 16.4.6, React 19, Tailwind 4, TypeScript, ESLint. Cache Components is on by default in this Next version (no `dynamic` route config, no `new Date()` in prerendered components). |
| 1.2 Design system | CSS tokens, light/dark via `html.dark`, no-flash theme script, persisted choice. Verified by e2e. |
| 1.3 Content as data | `src/content/profile.ts`; unit tests cross-check it against `knowledge_base/*.md`. |
| 1.4 One-pager (changed per owner) | Styled after the owner's `ganesh-portfolio.html` (navy nav and hero, blue accent, GK avatar with gold tag, light cards, navy footer); content NOT taken from that file (it is outdated: fraud-risk career, placeholder phone, planned certifications). About one screen (<= 860px at 1280x800): name, headline, short tagline, focus chips, stats, looking-for, availability, buttons (assistant, schedule, resume PDF). No experience, projects, certification or education detail on the page; those live in the PDF and the chat. Test asserts the page does not contain Wipro, Annamacharya, certificate numbers, scores or tool names. |
| 1.5 Resume download | `public/Ganesh_Kambalapally_Resume.pdf` (corrected PDF), served as application/pdf. |
| 1.6 Responsive + a11y | axe (WCAG 2 A/AA) 0 violations in light and dark; no horizontal scroll at 375px; Lighthouse accessibility 100, best practices 100, SEO 100, performance 71-85 (main cost is the Next.js framework chunk under 4x CPU throttle; CLS 0). Reports in `docs/eval/`. |
| 1.7 Chat widget | Floating button, dialog, Escape to close, focus return, mobile fit. |
| 1.8 Streaming | `/api/chat` mock route streams SSE; client reads with `useChatStream`; parser unit-tested incl. split chunks. |
| 1.9 Message types | text, form (inline FormCard), status, error. |
| 1.10 Chat extras | Suggestion chips, retry on error, session id in sessionStorage, aria-busy while streaming. |
| 1.11 SEO | Metadata, Open Graph image, sitemap.xml, robots.txt. |

## Known limitations (by design for Stage 1)
- Replies are canned and labelled "(Demo reply)". The scheduling form validates but sends nothing.
- LinkedIn/GitHub links are hidden until `profile.links` is filled in.
- Phone number is intentionally not shown on the public page.
- Earlier TCS roles have no dates (not provided).
