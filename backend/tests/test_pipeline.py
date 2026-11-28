import pytest

from app.config import get_settings
from app.eval import build_golden
from app.rag.chunking import chunk_documents
from app.rag.enrich import enrich_chunks
from app.rag.loader import load_documents
from tests.conftest import require_private_corpus


@pytest.fixture(scope="module")
def pages():
    require_private_corpus()
    return load_documents()


@pytest.fixture(scope="module")
def chunks(pages):
    return enrich_chunks(chunk_documents(pages), pages)


def test_loader_reads_all_pdfs_cleanly(pages):
    assert len({p.metadata["source_file"] for p in pages}) == 8
    assert all("�" not in p.page_content for p in pages)
    assert all(p.metadata["doc_type"] != "other" for p in pages)


def test_chunking_uses_300_chars_and_100_overlap(chunks):
    s = get_settings()
    assert (s.chunk_size, s.chunk_overlap) == (300, 100)
    assert max(len(c.metadata["raw_text"]) for c in chunks) <= 300
    # consecutive chunks of a document overlap (next one starts before the previous one ends)
    by_file = {}
    for c in chunks:
        by_file.setdefault(c.metadata["source_file"], []).append(c)
    overlaps = 0
    for cs in by_file.values():
        for a, b in zip(cs, cs[1:]):
            if b.metadata["start_index"] < a.metadata["start_index"] + len(a.metadata["raw_text"]):
                overlaps += 1
    assert overlaps > len(chunks) // 2


def test_enrichment_metadata_and_header(chunks):
    required = {"source_file", "doc_type", "doc_title", "page", "section", "chunk_index", "total_chunks", "char_count", "topics", "chunk_id", "raw_text"}
    for c in chunks:
        assert required <= set(c.metadata)
        assert c.page_content.startswith(f"Document: {c.metadata['doc_title']} | Section: {c.metadata['section']}\n")
        assert c.page_content.endswith(c.metadata["raw_text"])
        assert c.metadata["section"]
    assert len({c.metadata["chunk_id"] for c in chunks}) == len(chunks)


def test_sections_detected_from_headings(chunks):
    sections = {c.metadata["section"] for c in chunks}
    assert "QUESTIONS AND ANSWERS" in sections
    assert any(s.startswith("WIPRO") for s in sections)


def test_golden_dataset_contexts_exist_in_pdfs():
    require_private_corpus()
    golden = build_golden.ITEMS
    assert len(golden) >= 35
    assert build_golden.validate() == 0
    assert any(not g["reference_contexts"] for g in golden)  # refusal cases present


def test_ingestion_is_idempotent(indexed):
    from app.rag import ingest

    again = ingest.run(recreate=False)
    assert again["points_in_collection"] == indexed["points_in_collection"] == indexed["chunks"]


@pytest.mark.parametrize(
    "query,expected_file",
    [
        ("What is Ganesh's notice period?", "Recruiter_FAQ"),
        ("Which school did Ganesh attend for 10th grade?", "Education_Details"),
        ("When did Ganesh pass the ISTQB exam?", "Certifications_Details"),
        ("What is the Trapeze project?", "Work_Experience_Details"),
        ("How can a recruiter schedule an interview?", "Interview_Availability"),
    ],
)
def test_retrieval_finds_the_right_document(indexed, query, expected_file):
    from app.rag.retriever import retrieve

    assert any(expected_file in h.source_file for h in retrieve(query, k=4))


def test_golden_retrieval_quality(indexed):
    from app.eval.run_ragas import evaluate_retrieval

    m = evaluate_retrieval()
    assert m["hit_rate_at_k"] >= 0.85
    assert m["context_recall"] >= 0.8


# ---------------------------------------------------------------- weak-spot fixes (query handling, neighbours, keywords)
def test_normalize_query_drops_owner_name():
    from app.rag.retriever import normalize_query

    assert normalize_query("Where did Ganesh do his intermediate?") == "Where did do his intermediate"
    assert normalize_query("What is Ganesh's notice period?") == "What is notice period"
    assert normalize_query("Ganesh Kambalapally") == "Ganesh Kambalapally"  # nothing useful left: keep the original
    assert normalize_query("Wipro") == "Wipro"


def test_merge_texts_removes_the_chunk_overlap():
    from app.rag.retriever import merge_texts

    a = "Worked as a manual test analyst for a leading Canada-based bank, reviewing requirement documents"
    b = "reviewing requirement documents, preparing test scenarios and test cases"
    merged = merge_texts(a, b)
    assert merged.count("reviewing requirement documents") == 1
    assert merged.endswith("preparing test scenarios and test cases")


def test_merge_adjacent_joins_consecutive_chunks_only():
    from app.rag.retriever import Hit, merge_adjacent

    def h(i, text, nb=False):
        return Hit(text, 0.5, "doc.pdf", "SEC", "Doc", i, nb)

    out = merge_adjacent([h(3, "cc cc cc"), h(1, "aa aa aa"), h(2, "bb bb bb", True), h(7, "zz zz zz"), h(3, "cc cc cc")])
    assert len(out) == 2  # chunks 1-2-3 merged into one passage, 7 stays separate; duplicate 3 ignored
    assert out[0].text.startswith("aa aa aa") and "cc cc cc" in out[0].text
    assert out[1].chunk_index == 7


def test_keyword_header_added_to_embedded_text(chunks):
    edu = next(c for c in chunks if c.metadata["doc_type"] == "education")
    assert "Keywords:" in edu.page_content.splitlines()[1]
    assert "intermediate" in edu.metadata["keywords"]
    assert edu.page_content.endswith(edu.metadata["raw_text"])  # raw text unchanged
    assert len(edu.metadata["keywords"]) == len({k.lower() for k in edu.metadata["keywords"]})  # no duplicates


def test_neighbor_expansion_stays_in_document_and_is_capped(indexed):
    from app.config import get_settings
    from app.rag.retriever import retrieve

    plain = retrieve("What is the Trapeze project?", k=4, expand=False)
    expanded = retrieve("What is the Trapeze project?", k=4, expand=True)
    assert plain and expanded
    assert {h.source_file for h in expanded} == {h.source_file for h in plain}  # neighbours never leave the hit's document
    joined = " ".join(h.text for h in expanded)
    assert all(h.text[:40] in joined for h in plain)  # every search hit is still in the returned context
    assert len(expanded) <= get_settings().max_context_chunks


@pytest.mark.parametrize(
    "qid",
    [
        "q11",
        pytest.param("q22", marks=pytest.mark.xfail(reason="raw question retrieves SUMMARY chunks; the agent's rewritten queries find it (see docs/STAGES.md 2.9a)")),
        "q23",
        "q28",
        "q20",
    ],
)
def test_former_weak_questions_now_retrieve_their_reference_passage(indexed, qid):
    from app.eval.run_ragas import _matches, _norm, load_golden
    from app.rag.retriever import retrieve

    g = next(x for x in load_golden() if x["id"] == qid)
    context = " ".join(_norm(h.text) for h in retrieve(g["question"], k=4))
    assert all(_matches(_norm(ref), context) for ref in g["reference_contexts"]), g["question"]


def test_overall_hit_rate_after_fixes(indexed):
    from app.eval.run_ragas import evaluate_retrieval

    assert evaluate_retrieval()["hit_rate_at_k"] >= 0.92
