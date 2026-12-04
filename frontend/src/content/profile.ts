// Single source of truth for resume content. Mirrors /knowledge_base/*.md.
// If you change a fact here, change it in the knowledge base too (and re-ingest).

export type Role = { title: string; period?: string; brief: string; summary: string; bullets?: string[] };
export type Job = { company: string; location: string; period: string; domain: string; roles: Role[] };
export type Project = {
  name: string;
  type: string;
  status: "Delivered" | "In progress";
  summary: string;
  highlights: string[];
  tech: string[];
};
export type Certification = { name: string; issuer: string; date: string; detail: string };
export type Education = { level: string; institution: string; board: string; year: string };

export const profile = {
  name: "Ganesh Kambalapally",
  headline: "Agentic AI Engineer",
  tagline:
    "12 years in software engineering, including 2 years building LLM, RAG and agent-based systems. I turn requirements into tested, observable AI-assisted pipelines.",
  location: "Hyderabad, India",
  email: "ganeshkambalapally@gmail.com",
  phone: "+91 95058 42922", // as on the owner's resume
  // Fill these in when you have the URLs; empty values are hidden on the page.
  links: { linkedin: "https://www.linkedin.com/in/ganesh-kambalapally-7a3048249", github: "https://github.com/GaneshKambalapally" } as { linkedin: string; github: string },
  resumePdf: "/Ganesh_Kambalapally_Resume.pdf",
  stats: [
    { value: "12 yrs", label: "in software engineering" },
    { value: "2 yrs", label: "building LLM and agent systems" },
    { value: "4", label: "certifications" },
    { value: "45 days", label: "notice period" },
  ],
  summary: [
    "Agentic AI Engineer with 12 years of experience across BFSI, including 2 years building LLM, RAG and agent-based systems.",
    "I build AI-assisted automation pipelines end to end, from requirements and generated test assets to CI/CD execution, with evaluation, guardrails and observability.",
  ],
  goals: {
    targetRoles: ["Agentic AI Engineer", "AI Engineer / LLM Engineer", "Test Automation Developer with AI"],
    shortTerm: "Build production agent systems: multi-agent workflows, retrieval-augmented generation and evaluation.",
    longTerm: "Grow into a technical lead or architect who leads AI solution design.",
    openTo: "Full-time roles. Remote, hybrid or onsite, in India or abroad, including relocation.",
  },
  experience: [
    {
      company: "Tata Consultancy Services (TCS)",
      location: "Hyderabad",
      period: "Jun 2016 - Present",
      domain: "Insurance and Banking (BFSI)",
      roles: [
        {
          title: "Agentic AI Engineer",
          period: "Current role, about the last 2 years",
          brief: "Builds agent-based pipelines that turn requirements into tested, CI-executed automation, with evaluation and guardrails.",
          summary:
            "Insurance domain. Built an agent-based pipeline that takes test requirements through to executed automated tests.",
          bullets: [
            "Turns Jira requirements into manual test cases and Playwright/Selenium scripts using generative AI models.",
            "Generates synthetic test data, reducing dependence on manual data preparation.",
            "Runs through Jenkins and Maven CI/CD and reports results to Jira + Xray.",
            "Applies evaluation, guardrails and tracing: Ragas, LLM-as-judge, PII redaction and Langfuse.",
          ],
        },
        {
          title: "Automation Test Engineer and Testing Lead",
          brief: "Led manual and automation testing for banking clients, from regression suites to client reporting.",
          summary:
            "Managed manual and automation activities: functional regression, smoke and cross-browser testing, automation scripts, defect logging in ALM, sprint reporting and client interaction.",
        },
        {
          title: "Manual Test Analyst",
          brief: "Tested banking applications for a leading Canada-based bank.",
          summary:
            "For a leading Canada-based bank (project Trapeze, claims on fraudulent card transactions): reviewed requirements, prepared test scenarios and cases, executed tests and logged defects in ALM.",
        },
      ],
    },
    {
      company: "Wipro",
      location: "Hyderabad",
      period: "Jun 2014 - Jun 2016",
      domain: "Digital payments risk",
      roles: [
        {
          title: "Fraud Risk Analyst",
          brief: "Investigated suspicious transactions and screened customers against sanctions lists.",
          summary: "Investigated suspicious transactions and screened customers against sanctions lists.",
          bullets: [
            "Detected fraud trends and recommended anti-fraud process and system improvements.",
            "Performed enhanced due diligence and supported anti-money-laundering compliance.",
            "Worked with engineering and product teams to improve fraud detection tools.",
          ],
        },
      ],
    },
  ] satisfies Job[],
  recognition:
    "Multiple Rewards and Recognition (R&R) from the client for automation and AI delivery, approved process-improvement ideas, delivery quality and mentoring. Recognised as a best performer, mentor and subject matter expert.",
  projects: [
    {
      name: "AI-assisted test automation (end to end with agents)",
      type: "Professional project at TCS, insurance domain",
      status: "Delivered",
      summary:
        "An agent-based pipeline that turns written test requirements into executed automated tests, with generative AI assisting at every stage.",
      highlights: [
        "Inception: reads test requirements from Jira.",
        "Translation: generative AI turns them into manual test cases.",
        "Implementation: generates Playwright/Selenium scripts and synthetic test data.",
        "Execution: runs via Jenkins and Maven CI/CD, results reported to Jira + Xray.",
      ],
      tech: ["Claude", "LangGraph", "Playwright", "Selenium", "Jira + Xray", "Jenkins", "Maven"],
    },
    {
      name: "Web-based resume with AI chatbot",
      type: "Personal portfolio project",
      status: "In progress",
      summary:
        "This site. A chatbot grounded in a curated knowledge base answers recruiter questions, checks my calendar availability and requests interviews for my approval.",
      highlights: [
        "RAG over approved profile documents, so answers stay factual.",
        "Calendar availability checks that expose only free/busy.",
        "Interview requests with owner approval before anything is confirmed.",
      ],
      tech: ["Next.js", "LangChain", "Groq", "Qdrant", "FastAPI", "Google MCP"],
    },
  ] satisfies Project[],
  skills: [
    { group: "Languages", items: ["Python", "TypeScript", "SQL"] },
    { group: "LLMs and APIs", items: ["Anthropic Claude", "OpenAI", "Prompt engineering", "Structured outputs", "Tool use"] },
    { group: "Orchestration", items: ["LangGraph", "LangChain", "MCP", "Human-in-the-loop"] },
    { group: "RAG", items: ["Retrieval pipelines", "pgvector", "Qdrant", "Chroma", "FAISS"] },
    { group: "Evaluation and safety", items: ["Ragas", "LLM-as-judge", "Golden datasets", "Guardrails", "PII redaction"] },
    { group: "Production", items: ["FastAPI", "Docker", "AWS", "Jenkins", "Maven", "GitHub", "Langfuse", "LangSmith"] },
    { group: "Test automation", items: ["Playwright", "Selenium", "TestNG", "Jira + Xray"] },
  ],
  certifications: [
    {
      name: "Claude Certified Developer Foundations (CCDV-F)",
      issuer: "Anthropic",
      date: "Aug 2026",
      detail: "Agent architecture, Claude API, prompt and context engineering, tools, MCP, guardrails.",
    },
    {
      name: "Claude Certified Associate Foundations (CCAO-F)",
      issuer: "Anthropic",
      date: "Aug 2026",
      detail: "Prompting, evaluating outputs, model selection, workflows, responsible AI.",
    },
    {
      name: "DHS Trusted Tester for Web on Windows (v5)",
      issuer: "U.S. Department of Homeland Security",
      date: "Mar 2026",
      detail: "Web accessibility testing method. Certification no. TT-2603-08900.",
    },
    {
      name: "ISTQB Certified Tester, Foundation Level (syllabus 2018)",
      issuer: "ISTQB",
      date: "Oct 2023",
      detail: "Fundamentals of testing, techniques, test management and tooling. Certificate no. 23-CTFL-220383-12.",
    },
  ] satisfies Certification[],
  education: [
    {
      level: "B.Tech, Computer Science Engineering",
      institution: "Annamacharya Institute of Technology and Sciences",
      board: "JNTU Hyderabad",
      year: "2012",
    },
    {
      level: "Intermediate (MPC)",
      institution: "Narayana Junior College, Saidabad, Hyderabad",
      board: "Board of Intermediate",
      year: "2008",
    },
    {
      level: "SSC (10th)",
      institution: "Arya High School, Hyderabad",
      board: "SSC Board",
      year: "2006",
    },
  ] satisfies Education[],
  availability: {
    summary: "Interviews on weekdays and weekends, mornings (9 AM - 12 PM IST) and evenings (6 PM - 9 PM IST).",
    formats: ["Video call", "Phone call", "In person (Hyderabad)"],
    notice: "24 hours notice needed.",
  },
};

export type ProfileData = typeof profile;
