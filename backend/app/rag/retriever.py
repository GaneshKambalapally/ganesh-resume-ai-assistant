import logging
import re
from dataclasses import dataclass

from qdrant_client.models import FieldCondition, Filter, MatchAny, MatchValue

from app.config import get_settings
from app.rag.store import get_client, get_vector_store

log = logging.getLogger(__name__)

# The owner's name is in nearly every chunk and every question, so it only adds noise to the
# similarity score (and favours short FAQ chunks). BM25 already down-weights it through IDF.
NAME_RE = re.compile(r"\bganesh(?:'s|’s)?\b|\bkambalapally(?:'s|’s)?\b", re.IGNORECASE)
OVERLAP_MAX = 100  # must match chunk_overlap


@dataclass
class Hit:
    text: str  # raw chunk text (no enrichment header); merged text for expanded passages
    score: float
    source_file: str
    section: str
    doc_title: str
    chunk_index: int
    is_neighbor: bool = False  # True when added by neighbour expansion, not by the search itself

    def cite(self) -> str:
        return f"{self.doc_title} > {self.section}"


def normalize_query(query: str) -> str:
    """Drop the owner's name from the query; fall back to the original if too little is left."""
    cleaned = re.sub(r"\s+", " ", NAME_RE.sub(" ", query)).strip(" ,?.!")
    return cleaned if len(cleaned.split()) >= 2 else query.strip()


def merge_texts(first: str, second: str, max_overlap: int = OVERLAP_MAX) -> str:
    """Join two consecutive chunks, dropping the characters they share (the chunk overlap)."""
    for n in range(min(max_overlap, len(first), len(second)), 0, -1):
        if first.endswith(second[:n]):
            return first + second[n:]
    return first + "\n" + second


def merge_adjacent(hits: list[Hit]) -> list[Hit]:
    """Collapse runs of consecutive chunks of the same file into single passages.

    Order is preserved by first appearance of each file in `hits` (the best-ranked hit comes first).
    """
    order: list[str] = []
    by_file: dict[str, list[Hit]] = {}
    for h in hits:
        if h.source_file not in by_file:
            order.append(h.source_file)
            by_file[h.source_file] = []
        if all(h.chunk_index != x.chunk_index for x in by_file[h.source_file]):
            by_file[h.source_file].append(h)

    out: list[Hit] = []
    for f in order:
        run: list[Hit] = []
        for h in sorted(by_file[f], key=lambda x: x.chunk_index):
            if run and h.chunk_index == run[-1].chunk_index + 1:
                prev = run[-1]
                run[-1] = Hit(
                    text=merge_texts(prev.text, h.text),
                    score=max(prev.score, h.score),
                    source_file=f,
                    section=prev.section if not prev.is_neighbor else h.section,
                    doc_title=prev.doc_title,
                    chunk_index=h.chunk_index,
                    is_neighbor=prev.is_neighbor and h.is_neighbor,
                )
            else:
                if run:
                    out.append(run.pop())
                run.append(h)
        out.extend(run)
    return out


def _fetch_neighbors(primary: list[Hit], limit: int) -> list[Hit]:
    """Fetch chunk_index-1 and chunk_index+1 of each hit's file (same document only)."""
    wanted: dict[str, set[int]] = {}
    have = {(h.source_file, h.chunk_index) for h in primary}
    for h in primary:
        for idx in (h.chunk_index - 1, h.chunk_index + 1):
            if idx >= 0 and (h.source_file, idx) not in have:
                wanted.setdefault(h.source_file, set()).add(idx)
    neighbors: list[Hit] = []
    client, collection = get_client(), get_settings().qdrant_collection
    for source_file, indices in wanted.items():
        try:
            points, _ = client.scroll(
                collection,
                scroll_filter=Filter(
                    must=[
                        FieldCondition(key="metadata.source_file", match=MatchValue(value=source_file)),
                        FieldCondition(key="metadata.chunk_index", match=MatchAny(any=sorted(indices))),
                    ]
                ),
                limit=len(indices),
                with_payload=True,
            )
        except Exception:  # expansion is an optimisation: never fail a search because of it
            log.warning("neighbour fetch failed for %s", source_file, exc_info=True)
            continue
        parent_score = max(h.score for h in primary if h.source_file == source_file)
        for p in points:
            md = p.payload["metadata"]
            neighbors.append(
                Hit(md.get("raw_text", p.payload.get("page_content", "")), parent_score, source_file, md["section"], md["doc_title"], md["chunk_index"], True)
            )
        if len(neighbors) >= limit:
            break
    return neighbors[:limit]


def retrieve(
    query: str,
    k: int | None = None,
    score_threshold: float | None = None,
    mode: str | None = None,
    expand: bool | None = None,
) -> list[Hit]:
    """Top-k chunks for `query`, plus (optionally) their neighbouring chunks merged into passages.

    The first `k` items of the result are the search hits (in rank order within their passage);
    use `Hit.is_neighbor` to tell search hits from context added by expansion.
    """
    s = get_settings()
    k = k or s.top_k
    threshold = s.score_threshold if score_threshold is None else score_threshold
    expand = s.neighbor_expansion if expand is None else expand

    results = get_vector_store(mode).similarity_search_with_score(normalize_query(query) if s.strip_name_from_query else query, k=k)
    primary: list[Hit] = []
    for doc, score in results:
        if score < threshold:
            continue
        md = doc.metadata
        primary.append(
            Hit(md.get("raw_text", doc.page_content), float(score), md["source_file"], md["section"], md["doc_title"], md["chunk_index"])
        )
    if not expand or not primary:
        return primary

    extra = _fetch_neighbors(primary, limit=max(0, s.max_context_chunks - len(primary)))
    return merge_adjacent(primary + extra)
