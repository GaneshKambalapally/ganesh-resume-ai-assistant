"""Pipeline: load (PyMuPDF) -> chunk (300/100) -> enrich -> embed -> upsert into Qdrant.

Run:  python -m app.rag.ingest [--recreate]
"""

import argparse
from collections import Counter

from app.rag.chunking import chunk_documents
from app.rag.enrich import enrich_chunks
from app.rag.loader import load_documents
from app.rag.store import index_documents


def run(recreate: bool = False) -> dict:
    pages = load_documents()
    chunks = enrich_chunks(chunk_documents(pages), pages)
    total = index_documents(chunks, recreate=recreate)
    sizes = [c.metadata["char_count"] for c in chunks]
    return {
        "pdfs": len({p.metadata["source_file"] for p in pages}),
        "pages": len(pages),
        "chunks": len(chunks),
        "points_in_collection": total,
        "avg_chunk_chars": round(sum(sizes) / len(sizes), 1),
        "max_chunk_chars": max(sizes),
        "chunks_per_doc": dict(Counter(c.metadata["doc_type"] for c in chunks)),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--recreate", action="store_true", help="drop and rebuild the collection")
    args = ap.parse_args()
    from app.rag.store import reset_client_cache

    stats = run(args.recreate)
    reset_client_cache()
    for k, v in stats.items():
        print(f"{k}: {v}")
