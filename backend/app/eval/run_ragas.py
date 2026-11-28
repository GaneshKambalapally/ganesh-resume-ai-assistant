"""Step 6/7: evaluate the RAG system with RAGAS on the golden dataset.

  python -m app.eval.run_ragas retrieval   # no LLM needed: retrieval precision/recall (passage containment), hit rate, MRR
  python -m app.eval.run_ragas full        # needs GROQ_API_KEY/GROQ_MODEL: runs the agent, then RAGAS LLM metrics
                                           # (context precision/recall, faithfulness, answer correctness, answer relevancy)

Reports are written to docs/eval/.
"""

import json
import re
import statistics
import sys
import warnings
from datetime import date
from pathlib import Path

warnings.filterwarnings("ignore")

from app.config import BACKEND_DIR, get_settings  # noqa: E402
from app.rag.retriever import retrieve  # noqa: E402

GOLDEN = Path(__file__).with_name("golden_dataset.json")
REPORT_DIR = (BACKEND_DIR / ".." / "docs" / "eval").resolve()
REFUSAL_RE = re.compile(r"don't have that information|do not have that information|can't help with|cannot help with|only (answer|help)|not about ganesh|outside", re.I)


def load_golden() -> list[dict]:
    return json.loads(GOLDEN.read_text(encoding="utf-8"))


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _mean(xs: list[float]) -> float:
    xs = [x for x in xs if x == x]  # drop NaN
    return round(statistics.mean(xs), 3) if xs else float("nan")


# ------------------------------------------------------------------ retrieval (no LLM)
MATCH = 85  # rapidfuzz partial_ratio needed to say "this text contains that reference passage"


def _matches(a: str, b: str) -> bool:
    from rapidfuzz import fuzz

    return fuzz.partial_ratio(a.lower(), b.lower()) >= MATCH


def evaluate_retrieval(k: int | None = None) -> dict:
    """LLM-free retrieval metrics against the golden reference contexts.

    context_precision@k : share of retrieved chunks that overlap a reference passage.
    context_recall      : share of reference passages covered by the context the agent receives (top-k chunks + neighbours).
    (RAGAS' string-similarity metrics compare whole 300-char chunks with short reference sentences and
    score ~0.06 regardless of quality, so passage-containment is used here; the LLM-based RAGAS context
    precision/recall run in `full` mode.)
    """
    k = k or get_settings().top_k
    golden = load_golden()
    answerable = [g for g in golden if g["reference_contexts"]]
    refusal = [g for g in golden if not g["reference_contexts"]]

    precision, recall, hit, rr, per_item = [], [], [], [], []
    for g in answerable:
        # precision/hit/MRR use the plain top-k chunks; recall uses what the agent actually receives
        # (top-k chunks plus their neighbours, merged), because that is the context it answers from.
        hits = retrieve(g["question"], k=k, score_threshold=0.0, expand=False)
        expanded = retrieve(g["question"], k=k, score_threshold=0.0)
        texts = [_norm(h.text) for h in hits]
        refs = [_norm(c) for c in g["reference_contexts"]]
        joined = " ".join(_norm(h.text) for h in expanded)
        p = statistics.mean([1.0 if any(_matches(t, r) for r in refs) else 0.0 for t in texts]) if texts else 0.0
        r = statistics.mean([1.0 if _matches(ref, joined) else 0.0 for ref in refs])
        ok = [any(s in h.source_file for s in g["source_files"]) for h in hits]
        precision.append(p)
        recall.append(r)
        hit.append(1.0 if any(ok) else 0.0)
        rr.append(next((1 / (i + 1) for i, o in enumerate(ok) if o), 0.0))
        per_item.append({"id": g["id"], "question": g["question"], "source_hit": any(ok), "precision": round(p, 3), "recall": round(r, 3)})

    return {
        "k": k,
        "mode": get_settings().retrieval_mode,
        "n_answerable": len(answerable),
        "n_refusal": len(refusal),
        "context_precision": _mean(precision),
        "context_recall": _mean(recall),
        "hit_rate_at_k": _mean(hit),
        "mrr": _mean(rr),
        "per_item": per_item,
    }


# ------------------------------------------------------------------ full RAGAS (needs an LLM)
def quick_sample(golden: list[dict]) -> list[dict]:
    """First answerable question of each category + one unanswerable and one off-topic refusal case."""
    seen, out = set(), []
    for g in golden:
        if g["reference_contexts"] and g["category"] not in seen:
            seen.add(g["category"])
            out.append(g)
    for cat in ("unanswerable", "off_topic"):
        out.append(next(g for g in golden if g["category"] == cat))
    return out


def evaluate_full(quick: bool = False) -> dict:
    from langchain_groq import ChatGroq
    from ragas import EvaluationDataset, RunConfig, evaluate
    from ragas.dataset_schema import SingleTurnSample
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import AnswerCorrectness, ContextPrecision, ContextRecall, Faithfulness, ResponseRelevancy

    from app.rag.agent import ask, build_agent, make_llm
    from app.rag.store import get_embeddings

    s = get_settings()
    agent = build_agent(make_llm())
    golden = load_golden()
    if quick:
        golden = quick_sample(golden)

    rows, refusal_ok, refusal_n, searches = [], 0, 0, []
    for g in golden:
        r = ask(agent, g["question"])
        searches.append(len(r.searches))
        if not g["reference_contexts"]:
            refusal_n += 1
            refusal_ok += 1 if REFUSAL_RE.search(r.answer) else 0
            continue  # context metrics are undefined without reference contexts
        rows.append((g, r))

    samples = [
        SingleTurnSample(
            user_input=g["question"],
            retrieved_contexts=[_norm(c) for c in r.contexts] or ["(no passages retrieved)"],
            response=r.answer,
            reference=g["reference"],
            reference_contexts=[_norm(c) for c in g["reference_contexts"]],
        )
        for g, r in rows
    ]
    judge = LangchainLLMWrapper(ChatGroq(model=s.groq_model, api_key=s.groq_api_key, temperature=0))
    emb = LangchainEmbeddingsWrapper(get_embeddings())
    result = evaluate(
        EvaluationDataset(samples=samples),
        metrics=[ContextPrecision(), ContextRecall(), Faithfulness(), AnswerCorrectness()] + ([] if quick else [ResponseRelevancy()]),
        llm=judge,
        embeddings=emb,
        run_config=RunConfig(max_workers=4 if quick else 2, timeout=240),
        show_progress=True,
    )
    names = ["context_precision", "context_recall", "faithfulness", "answer_correctness", "answer_relevancy"]
    names = names[:4] if quick else names
    out = {n: _mean([sc.get(n, float("nan")) for sc in result.scores]) for n in names}
    out["quick"] = quick
    out.setdefault("answer_relevancy", "not run (quick sample)")
    out.update(
        n_answerable=len(samples),
        refusal_accuracy=round(refusal_ok / refusal_n, 3) if refusal_n else None,
        n_refusal=refusal_n,
        avg_searches_per_question=_mean(searches),
        judge_model=s.groq_model,
        per_item=[{"id": g["id"], "question": g["question"], **{n: round(sc.get(n, float("nan")), 3) for n in names}, "answer": r.answer} for (g, r), sc in zip(rows, result.scores)],
    )
    return out


# ------------------------------------------------------------------ reporting
def write_report(retrieval: dict, full: dict | None) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    lines = [f"# Stage 2 RAG evaluation ({date.today().isoformat()})", ""]
    lines += [
        f"Golden dataset: {retrieval['n_answerable']} answerable + {retrieval['n_refusal']} refusal questions "
        f"(`backend/app/eval/golden_dataset.json`). Chunks: 300 chars, 100 overlap. Embeddings: `{get_settings().embedding_model}`. "
        f"Retrieval: {retrieval['mode']}, top-k {retrieval['k']}.",
        "",
        "## Retrieval metrics (no LLM needed)",
        "| Metric | Value |", "|---|---|",
        f"| Context precision@{retrieval['k']} (retrieved chunks that overlap a reference passage) | {retrieval['context_precision']} |",
        f"| Context recall (reference passages covered by the retrieved chunks) | {retrieval['context_recall']} |",
        f"| Hit rate @{retrieval['k']} (right source document in top-k) | {retrieval['hit_rate_at_k']} |",
        f"| MRR | {retrieval['mrr']} |",
        "",
    ]
    if full:
        lines += [
            f"## End-to-end RAGAS metrics (agent + judge `{full['judge_model']}`)" + (f" - QUICK SAMPLE: {full['n_answerable']} answerable + {full['n_refusal']} refusal questions, not the full set" if full.get("quick") else ""),
            "| Metric | Value |", "|---|---|",
            f"| Context precision | {full['context_precision']} |",
            f"| Context recall | {full['context_recall']} |",
            f"| Faithfulness (truthfulness / groundedness) | {full['faithfulness']} |",
            f"| Answer correctness | {full['answer_correctness']} |",
            f"| Answer relevancy | {full['answer_relevancy']} |",
            f"| Refusal accuracy ({full['n_refusal']} unanswerable/off-topic) | {full['refusal_accuracy']} |",
            f"| Avg. searches per question (agentic behaviour) | {full['avg_searches_per_question']} |",
            "",
        ]
    else:
        lines += ["## End-to-end RAGAS metrics", "Not run yet: needs `GROQ_API_KEY` and `GROQ_MODEL` in `backend/.env` "
                  "(faithfulness, answer correctness, answer relevancy and LLM-based context precision/recall use an LLM judge).", ""]
    lines += ["## Per-question retrieval results", "| id | question | source hit | precision | recall |", "|---|---|---|---|---|"]
    for i in retrieval["per_item"]:
        lines.append(f"| {i['id']} | {i['question']} | {i['source_hit']} | {i['precision']} | {i['recall']} |")
    path = REPORT_DIR / "stage2-rag-report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (REPORT_DIR / "stage2-rag-report.json").write_text(json.dumps({"retrieval": retrieval, "full": full}, indent=2, default=str), encoding="utf-8")
    return path


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "retrieval"
    ret = evaluate_retrieval()
    full = evaluate_full(quick="--quick" in sys.argv) if mode == "full" else None
    p = write_report(ret, full)
    print({k: v for k, v in ret.items() if k != "per_item"})
    if full:
        print({k: v for k, v in full.items() if k != "per_item"})
    print("report:", p)
