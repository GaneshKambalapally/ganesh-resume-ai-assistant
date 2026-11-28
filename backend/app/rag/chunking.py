"""Step 3: chunk with LangChain's RecursiveCharacterTextSplitter (300 chars, 100 overlap)."""

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import get_settings


def build_splitter(chunk_size: int | None = None, chunk_overlap: int | None = None) -> RecursiveCharacterTextSplitter:
    s = get_settings()
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size or s.chunk_size,
        chunk_overlap=chunk_overlap if chunk_overlap is not None else s.chunk_overlap,
        add_start_index=True,  # char offset into the cleaned page text; used for section lookup
    )


def chunk_documents(docs: list[Document], splitter: RecursiveCharacterTextSplitter | None = None) -> list[Document]:
    splitter = splitter or build_splitter()
    return splitter.split_documents(docs)
