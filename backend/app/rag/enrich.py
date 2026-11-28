"""Step 4: chunk enrichment.

Each chunk gets (a) structured metadata and (b) a short context header prepended to the text
that is embedded, so a 300-character fragment still carries who/what/where it came from
(e.g. "Document: Certifications | Section: DETAILS") plus a "Keywords:" line of the terms recruiters use for that kind of document. The untouched chunk text is kept in
metadata["raw_text"].
"""

import re
import uuid
from collections import defaultdict

from langchain_core.documents import Document

# Section headings in the profile PDFs are single ALL-CAPS lines, optionally ending with a year/range.
HEADING_RE = re.compile(r"^[A-Z][A-Z0-9 &/,()\-:.']{3,}$", re.MULTILINE)

TOPICS = {
    "resume": ["resume", "summary", "skills", "experience"],
    "education": ["education", "qualifications", "degree", "college"],
    "certifications": ["certifications", "credentials", "exams"],
    "work_experience": ["work history", "employers", "roles", "experience"],
    "projects": ["projects", "portfolio", "pipelines"],
    "recruiter_faq": ["faq", "notice period", "location", "salary", "work preferences"],
    "interview_availability": ["interview", "availability", "scheduling", "slots"],
    "career_goals": ["goals", "achievements", "target roles"],
}

# Words recruiters actually use for each document type. They are not in the PDFs verbatim
# (e.g. "intermediate" vs "Board of Intermediate, MPC"), so adding them to the embedded header
# lets both the dense and the BM25 side match those questions.
SYNONYMS = {
    "resume": ["resume", "CV", "summary", "skills", "experience", "education", "certifications", "projects", "contact", "LinkedIn", "GitHub"],
    "education": ["intermediate", "junior college", "SSC", "10th", "school", "B.Tech", "engineering", "degree", "college", "percentage", "marks", "graduation", "qualification"],
    "certifications": ["certificate", "certified", "exam", "Anthropic", "Claude", "DHS", "ISTQB", "Trusted Tester", "passed"],
    "work_experience": ["employer", "company", "TCS", "Tata Consultancy Services", "Wipro", "Trapeze", "manual tester", "automation lead", "fraud risk analyst", "previous roles", "earlier roles", "career history"],
    "projects": ["project", "pipeline", "chatbot", "RAG", "test automation", "status", "in progress", "delivered", "technologies"],
    "recruiter_faq": ["notice period", "location", "relocation", "remote", "hybrid", "onsite", "full-time", "salary", "expectations", "experience"],
    "interview_availability": ["interview", "schedule", "slots", "time zone", "IST", "video", "phone", "in person", "notice"],
    "career_goals": ["industries", "domains", "sectors", "insurance", "banking", "recognition", "awards", "R&R", "best performer", "mentor", "long-term goal", "short-term goal"],
}

NAMESPACE = uuid.UUID("6f1c6d0e-3c3a-4f0e-9c52-2f5a5f7b9a11")


def _keywords(doc_type: str) -> list[str]:
    seen: list[str] = []
    for kw in TOPICS.get(doc_type, []) + SYNONYMS.get(doc_type, []):
        if kw.lower() not in (x.lower() for x in seen):
            seen.append(kw)
    return seen


def _section_at(page_text: str, start: int) -> str:
    """Nearest ALL-CAPS heading at or before `start`; the document title if none."""
    current = ""
    for m in HEADING_RE.finditer(page_text):
        if m.start() <= start:
            current = m.group(0).strip()
        else:
            break
    return current


def enrich_chunks(chunks: list[Document], pages: list[Document]) -> list[Document]:
    page_text = {(d.metadata["source_file"], d.metadata["page"]): d.page_content for d in pages}
    per_file_total: dict[str, int] = defaultdict(int)
    for c in chunks:
        per_file_total[c.metadata["source_file"]] += 1

    counters: dict[str, int] = defaultdict(int)
    enriched: list[Document] = []
    for c in chunks:
        md = dict(c.metadata)
        f = md["source_file"]
        idx = counters[f]
        counters[f] += 1
        section = _section_at(page_text[(f, md["page"])], md.get("start_index", 0)) or md["doc_title"].upper()
        raw = c.page_content
        md.update(
            {
                "raw_text": raw,
                "section": section,
                "chunk_index": idx,
                "total_chunks": per_file_total[f],
                "char_count": len(raw),
                "topics": TOPICS.get(md["doc_type"], []),
                "keywords": _keywords(md["doc_type"]),
                "chunk_id": str(uuid.uuid5(NAMESPACE, f"{f}:{idx}")),
            }
        )
        header = f"Document: {md['doc_title']} | Section: {section}\nKeywords: {', '.join(md['keywords'])}\n"
        enriched.append(Document(page_content=header + raw, metadata=md))
    return enriched
