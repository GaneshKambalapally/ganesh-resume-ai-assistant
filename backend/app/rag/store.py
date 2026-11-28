"""Step 5: embeddings + Qdrant (Cloud when QDRANT_URL is set, otherwise local on-disk)."""

from functools import lru_cache

from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_core.documents import Document
from langchain_qdrant import FastEmbedSparse, QdrantVectorStore, RetrievalMode
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PayloadSchemaType, SparseIndexParams, SparseVectorParams, VectorParams

from app.config import get_settings


@lru_cache
def get_embeddings() -> FastEmbedEmbeddings:
    return FastEmbedEmbeddings(model_name=get_settings().embedding_model)


SPARSE_NAME = "langchain-sparse"


@lru_cache
def get_sparse_embeddings() -> FastEmbedSparse:
    return FastEmbedSparse(model_name=get_settings().sparse_model)


@lru_cache
def get_client() -> QdrantClient:
    s = get_settings()
    if s.qdrant_url:
        return QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key or None)
    s.local_qdrant_path.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(s.local_qdrant_path))


def reset_client_cache() -> None:
    """Release the local on-disk lock (needed between ingest and query in one process)."""
    try:
        get_client().close()
    except Exception:
        pass
    get_client.cache_clear()


def ensure_collection(recreate: bool = False) -> None:
    s = get_settings()
    client = get_client()
    exists = client.collection_exists(s.qdrant_collection)
    if exists and recreate:
        client.delete_collection(s.qdrant_collection)
        exists = False
    if not exists:
        dim = len(get_embeddings().embed_query("dimension probe"))
        client.create_collection(
            s.qdrant_collection,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
            sparse_vectors_config={SPARSE_NAME: SparseVectorParams(index=SparseIndexParams(on_disk=False))},
        )
    ensure_payload_indexes()


def ensure_payload_indexes() -> None:
    """Qdrant Cloud refuses filtered queries on un-indexed payload fields (neighbour expansion filters on these)."""
    client, name = get_client(), get_settings().qdrant_collection
    client.create_payload_index(name, "metadata.source_file", PayloadSchemaType.KEYWORD)
    client.create_payload_index(name, "metadata.chunk_index", PayloadSchemaType.INTEGER)


def get_vector_store(mode: str | None = None) -> QdrantVectorStore:
    mode = mode or get_settings().retrieval_mode
    if mode == "hybrid":
        return QdrantVectorStore(
            client=get_client(),
            collection_name=get_settings().qdrant_collection,
            embedding=get_embeddings(),
            sparse_embedding=get_sparse_embeddings(),
            retrieval_mode=RetrievalMode.HYBRID,
            sparse_vector_name=SPARSE_NAME,
        )
    return QdrantVectorStore(
        client=get_client(),
        collection_name=get_settings().qdrant_collection,
        embedding=get_embeddings(),
        retrieval_mode=RetrievalMode.DENSE,
    )


def index_documents(chunks: list[Document], recreate: bool = False) -> int:
    ensure_collection(recreate=recreate)
    store = get_vector_store("hybrid")  # always index both dense and sparse vectors
    # deterministic ids -> re-running ingestion updates points instead of duplicating them
    store.add_documents(chunks, ids=[c.metadata["chunk_id"] for c in chunks])
    return get_client().count(get_settings().qdrant_collection, exact=True).count
