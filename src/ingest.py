from langchain_chroma import Chroma
from langchain_core.documents import Document

from src.config import get_settings


def get_embeddings():
    from langchain_openai import OpenAIEmbeddings

    s = get_settings()
    return OpenAIEmbeddings(model=s.embedding_model, api_key=s.openai_api_key)


def load_vectorstore(persist_dir: str | None = None) -> Chroma:
    """Open the persisted Chroma collection (the embedding model must match the one used at ingest)."""
    return Chroma(
        persist_directory=persist_dir or get_settings().chroma_dir,
        embedding_function=get_embeddings(),
    )


def build_index(chunks, persist_dir: str | None = None):
    return Chroma.from_documents(
        chunks,
        get_embeddings(),
        persist_directory=persist_dir or get_settings().chroma_dir,
    )


def replace_source(vectorstore: Chroma, chunks: list[Document], source: str) -> int:
    """Index `chunks` for `source`, first removing any chunks previously indexed from that source.

    Re-uploading the same file therefore replaces it instead of duplicating it.
    """
    existing = vectorstore.get(where={"source": source}, include=[])["ids"]
    if existing:
        vectorstore.delete(ids=existing)
    if chunks:
        vectorstore.add_documents(chunks, ids=[f"{source}::{i}" for i in range(len(chunks))])
    return len(chunks)


def list_companies(vectorstore: Chroma) -> list[str]:
    metadatas = vectorstore.get(include=["metadatas"])["metadatas"]
    return sorted({m["Company"] for m in metadatas if m and m.get("Company")})
