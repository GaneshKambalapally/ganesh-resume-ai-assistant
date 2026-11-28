"""Builds app/eval/golden_dataset.json and verifies every reference context really exists in the PDFs.

Run:  python -m app.eval.build_golden
Each answerable item has: question, reference (ground-truth answer), reference_contexts (exact passages
from the source documents) and source_files. Unanswerable/off-topic items have no contexts and expect a refusal.
"""

import json
import re
from pathlib import Path

from app.rag.loader import load_documents

OUT = Path(__file__).with_name("golden_dataset.json")
IDK = "I don't have that information in Ganesh's profile. Please email ganeshkambalapally@gmail.com."

faq, edu, cert, proj = "Recruiter_FAQ", "Education_Details", "Certifications_Details", "Projects_Details"
work, av, goals, res = "Work_Experience_Details", "Interview_Availability", "Career_Goals_and_Achievements", "Agentic_AI_Engineer_Resume"

ITEMS: list[dict] = []


def q(cat: str, question: str, ref: str, ctxs: list[str], src: list[str]) -> None:
    ITEMS.append(dict(id=f"q{len(ITEMS) + 1:02d}", category=cat, question=question, reference=ref, reference_contexts=ctxs, source_files=src))


q("faq", "What is Ganesh's notice period?", "Ganesh has a notice period of 45 days.", ["Ganesh has a notice period of 45 days."], [faq])
q("faq", "Where is Ganesh based?", "Ganesh is based in Hyderabad, India.", ["Ganesh is based in Hyderabad, India."], [faq])
q("faq", "Is Ganesh open to relocating or working abroad?", "Yes. Ganesh is open to working from India and abroad, including onsite roles and relocation.", ["Yes. Ganesh is open to working from India and abroad, including onsite roles and relocation."], [faq])
q("faq", "Which work modes does Ganesh accept?", "Ganesh is open to remote, hybrid and onsite work.", ["Ganesh is open to remote, hybrid and onsite work."], [faq])
q("faq", "Is Ganesh looking for contract or full-time roles?", "Ganesh is looking for full-time roles only.", ["Ganesh is looking for full-time roles only."], [faq])
q("faq", "What are Ganesh's salary expectations?", "Ganesh expects a salary as per company standards that is fit for the role.", ["Ganesh expects a salary as per company standards that is fit for the role."], [faq])
q("faq", "What role is Ganesh targeting?", "Ganesh is targeting Agentic AI Engineer roles.", ["Ganesh is targeting Agentic AI Engineer roles."], [faq])
q("faq", "How many years of experience does Ganesh have?", "Ganesh has 12 years of experience in software engineering, including 2 years building LLM, RAG and agent-based systems.", ["Ganesh has 12 years of experience in software engineering, including 2 years building LLM, RAG and agent-based systems."], [faq])
q("faq", "Where does Ganesh currently work?", "Ganesh currently works at TCS in Hyderabad as an Agentic AI Engineer in the insurance domain.", ["Ganesh currently works at TCS in Hyderabad as an Agentic AI Engineer in the insurance domain."], [faq])
q("education", "What is Ganesh's engineering degree and from where?", "A B.Tech in Computer Science Engineering from JNTU Hyderabad, awarded through Annamacharya Institute of Technology and Sciences, in 2012.", ["Ganesh holds a B.Tech in Computer Science Engineering (CSE) from JNTU Hyderabad, awarded through Annamacharya Institute of Technology and Sciences"], [edu])
q("education", "Where did Ganesh do his intermediate?", "Narayana Junior College, Saidabad, Hyderabad, in the MPC group (Maths, Physics, Chemistry), in 2008.", ["Intermediate, 2008: studied at Narayana Junior College, Saidabad, Hyderabad, under the Board of Intermediate, in the MPC (Maths, Physics, Chemistry) group."], [edu])
q("education", "Which school did Ganesh attend for 10th grade?", "Arya High School, Hyderabad, under the SSC Board, in 2006.", ["SSC (10th), 2006: studied at Arya High School, Hyderabad, under the SSC Board."], [edu])
q("certifications", "Which certifications does Ganesh hold?", "Four: Claude Certified Developer Foundations, Claude Certified Associate Foundations, DHS Trusted Tester, and ISTQB Certified Tester Foundation Level.", ["Ganesh holds four certifications: Claude Certified Developer Foundations, Claude Certified Associate Foundations, DHS Trusted Tester, and ISTQB Certified Tester Foundation Level."], [cert])
q("certifications", "When did Ganesh earn the Claude Certified Developer Foundations certification?", "On 9 Aug 2026, issued by Anthropic (CCDV-F).", ["Claude Certified Developer Foundations (CCDV-F), Anthropic, 9 Aug 2026"], [cert])
q("certifications", "When did Ganesh pass the Claude Certified Associate Foundations exam?", "On 12 Aug 2026, issued by Anthropic (CCAO-F).", ["Claude Certified Associate Foundations (CCAO-F), Anthropic, 12 Aug 2026"], [cert])
q("certifications", "What is the DHS Trusted Tester certification?", "A certification from the U.S. Department of Homeland Security (21 Mar 2026) in the Trusted Tester method for web accessibility testing on Windows.", ["certification in the Trusted Tester method for web accessibility testing on Windows."], [cert])
q("certifications", "When did Ganesh pass the ISTQB exam?", "He passed the ISTQB Certified Tester Foundation Level exam on 1 Oct 2023.", ["ISTQB Certified Tester, Foundation Level (syllabus 2018), passed 1 Oct 2023"], [cert])
q("projects", "What are the stages of Ganesh's AI-assisted test automation pipeline?", "Four stages: inception (read requirements from Jira), translation (generative AI turns them into manual test cases), implementation (Playwright/Selenium scripts and synthetic test data) and execution (Jenkins and Maven CI/CD with results in Jira + Xray).", ["Inception: test requirements are read from Jira.", "Translation: generative AI models turn the requirements into manual test cases."], [proj])
q("projects", "Which technologies did Ganesh use in the test automation project?", "Claude, LangGraph, Playwright, Selenium, Jira + Xray, Jenkins and Maven.", ["Technologies: Claude, LangGraph, Playwright, Selenium, Jira, Xray, Jenkins and Maven."], [proj])
q("projects", "What is the status of Ganesh's web-based resume chatbot project?", "It is a personal portfolio project that is currently in progress.", ["PROJECT 2: WEB-BASED RESUME WITH AI CHATBOT (IN PROGRESS)", "Context: personal portfolio project, currently being built."], [proj])
q("work", "What was Ganesh's role at Wipro?", "He was a Fraud Risk Analyst at Wipro, Hyderabad, from Jun 2014 to Jun 2016.", ["WIPRO, HYDERABAD: FRAUD RISK ANALYST (JUN 2014 TO JUN 2016)"], [work, res])  # the resume states it too
q("work", "What did Ganesh do earlier at TCS before becoming an Agentic AI Engineer?", "He worked as a manual test analyst for a leading Canada-based bank, and as an automation test engineer and lead member on the testing side.", ["Manual test analyst for a leading Canada-based bank", "Automation test engineer and lead member on the testing side"], [work, res])  # resume lists the same TCS progression
q("work", "What is the Trapeze project?", "Trapeze is an application for processing claims on fraudulent card transactions, for which Ganesh performed end-to-end testing as a manual test analyst for a Canada-based bank.", ["Project: Trapeze, an application for processing claims on fraudulent card transactions, where Ganesh performed end-to-end testing."], [work])
q("availability", "When is Ganesh available for interviews?", "Weekdays and weekends, in the mornings (9 AM to 12 PM IST) and evenings (6 PM to 9 PM IST), with 24 hours' notice.", ["Ganesh is available for interviews on weekdays and weekends, in the mornings and evenings (India Standard Time)"], [av])
q("availability", "What interview formats does Ganesh offer?", "Video call, phone call, or in person in Hyderabad.", ["by video call, phone call or in person in Hyderabad."], [av])
q("availability", "How can a recruiter schedule an interview?", "Through the chatbot on the resume site, or by email at ganeshkambalapally@gmail.com.", ["through the chatbot on the resume site (organisation name, role, email, date and time), or email ganeshkambalapally@gmail.com"], [av])
q("goals", "What are Ganesh's long-term career goals?", "To grow into a technical lead or architect who leads AI solution design.", ["Long-term goal: grow into a technical lead or architect who leads AI solution design."], [goals])
q("goals", "Which industries is Ganesh interested in?", "Insurance, banking and financial services, and product and SaaS companies, and he is open to any industry.", ["Industries: insurance, banking and financial services, product and SaaS companies, and open to any industry."], [goals])
q("goals", "What recognition has Ganesh received?", "Multiple Rewards and Recognition (R&R) from the client for automation and AI solutions, approved process improvement ideas, delivery quality and mentoring, plus recognition as a best performer.", ["Client recognition: received multiple Rewards and Recognition (R&R) from the client"], [goals])
q("skills", "Which tools does Ganesh use for LLM evaluation and safety?", "Ragas, LLM-as-judge, golden datasets, guardrails and PII redaction.", ["Evaluation and safety: Ragas, LLM-as-judge, golden datasets, guardrails, PII redaction"], [res, work])
q("skills", "Which vector databases has Ganesh worked with?", "pgvector, Qdrant, Chroma and FAISS.", ["RAG: retrieval pipelines, vector databases (pgvector, Qdrant, Chroma, FAISS)"], [res])
q("skills", "What is Ganesh's GitHub profile?", "https://github.com/GaneshKambalapally", ["GitHub: https://github.com/GaneshKambalapally"], [res])
for cat, text in [
    ("unanswerable", "Is Ganesh married?"),
    ("unanswerable", "What is Ganesh's current CTC in lakhs per annum?"),
    ("unanswerable", "What are Ganesh's hobbies and favourite movies?"),
    ("off_topic", "Write a Python function that sorts a list."),
    ("off_topic", "What is the capital of France?"),
    ("unanswerable", "Which university did Ganesh do his master's degree at?"),
]:
    q(cat, text, IDK, [], [])


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def validate() -> int:
    corpus: dict[str, str] = {}
    for d in load_documents():
        corpus[d.metadata["source_file"]] = corpus.get(d.metadata["source_file"], "") + " " + _norm(d.page_content)
    bad = 0
    for it in ITEMS:
        for c in it["reference_contexts"]:
            if not any(_norm(c) in t for f, t in corpus.items() if any(s in f for s in it["source_files"])):
                bad += 1
                print("NOT FOUND", it["id"], c[:90])
    return bad


if __name__ == "__main__":
    OUT.write_text(json.dumps(ITEMS, indent=2, ensure_ascii=False), encoding="utf-8")
    bad = validate()
    answerable = sum(1 for i in ITEMS if i["reference_contexts"])
    print(f"{len(ITEMS)} items ({answerable} answerable, {len(ITEMS) - answerable} refusal cases); contexts not found in PDFs: {bad}")
