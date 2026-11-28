"""Step 2: load the profile PDFs with LangChain's PyMuPDFLoader.

PyMuPDF is used instead of Docling because the source PDFs are small, text-only,
machine-generated documents: PyMuPDF extracts them accurately in milliseconds with no
model downloads, while Docling (layout/OCR models, torch) adds weight without benefit here.
"""

from pathlib import Path

from langchain_community.document_loaders import PyMuPDFLoader
from langchain_core.documents import Document

from app.config import get_settings

DOC_TYPES = {
    "Agentic_AI_Engineer_Resume": ("resume", "Resume"),
    "Education_Details": ("education", "Education"),
    "Certifications_Details": ("certifications", "Certifications"),
    "Work_Experience_Details": ("work_experience", "Work Experience"),
    "Projects_Details": ("projects", "Projects"),
    "Recruiter_FAQ": ("recruiter_faq", "Recruiter FAQ"),
    "Interview_Availability": ("interview_availability", "Interview Availability"),
    "Career_Goals_and_Achievements": ("career_goals", "Career Goals and Achievements"),
}


def clean_text(text: str) -> str:
    """Remove glyphs PyMuPDF cannot map (bullets come out as U+FFFD) and tidy whitespace."""
    text = text.replace("�", "").replace("•", "")
    lines = [ln.strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def _doc_type(path: Path) -> tuple[str, str]:
    for key, value in DOC_TYPES.items():
        if path.stem.endswith(key):
            return value
    return ("other", path.stem)


def load_documents(docs_dir: Path | None = None) -> list[Document]:
    docs_dir = docs_dir or get_settings().docs_path
    pdfs = sorted(docs_dir.glob("*.pdf"))
    if not pdfs:
        raise FileNotFoundError(f"No PDFs found in {docs_dir}")
    out: list[Document] = []
    for pdf in pdfs:
        doc_type, doc_title = _doc_type(pdf)
        for page in PyMuPDFLoader(str(pdf)).load():
            text = clean_text(page.page_content)
            if not text:
                continue
            out.append(
                Document(
                    page_content=text,
                    metadata={
                        "source_file": pdf.name,
                        "doc_type": doc_type,
                        "doc_title": doc_title,
                        "page": page.metadata.get("page", 0),
                        "total_pages": page.metadata.get("total_pages", 1),
                    },
                )
            )
    return out
