"""
vectorstore.py
──────────────
ChromaDB Vektor-Datenbank mit lokalen Embeddings (sentence-transformers).
Läuft komplett offline – keine API-Keys für Embeddings nötig.
"""

from __future__ import annotations

import chromadb
from chromadb.utils import embedding_functions

from app.core.config import settings

_client: chromadb.ClientAPI | None = None
_collection = None


def get_collection():
    """Singleton – Chroma Collection mit lokalem Embedding-Modell."""
    global _client, _collection
    if _collection is None:
        _client = chromadb.PersistentClient(path=settings.chroma_dir)
        embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=settings.embedding_model   # all-MiniLM-L6-v2
        )
        _collection = _client.get_or_create_collection(
            name="edgar_filings",
            embedding_function=embed_fn,
            metadata={"hnsw:space": "cosine"},
        )
    return _collection


def add_documents(docs: list[dict]) -> int:
    """Chunks in die Vektor-DB schreiben (idempotent per ID)."""
    col = get_collection()
    if not docs:
        return 0

    # In Batches von 100 (Chroma-Limit beachten)
    for i in range(0, len(docs), 100):
        batch = docs[i : i + 100]
        col.upsert(
            ids=[d["id"] for d in batch],
            documents=[d["text"] for d in batch],
            metadatas=[d["metadata"] for d in batch],
        )
    return len(docs)


def query(
    question: str,
    n_results: int = 6,
    ticker: str | None = None,
    form: str | None = None,
) -> list[dict]:
    """
    Semantische Suche mit optionalen Metadaten-Filtern.

    Returns: [{text, metadata, distance}]
    """
    col = get_collection()

    where = {}
    if ticker and form:
        where = {"$and": [{"ticker": ticker.upper()}, {"form": form}]}
    elif ticker:
        where = {"ticker": ticker.upper()}
    elif form:
        where = {"form": form}

    res = col.query(
        query_texts=[question],
        n_results=n_results,
        where=where or None,
    )

    hits = []
    for i in range(len(res["ids"][0])):
        hits.append({
            "text": res["documents"][0][i],
            "metadata": res["metadatas"][0][i],
            "distance": res["distances"][0][i],
        })
    return hits


def stats() -> dict:
    col = get_collection()
    return {"total_chunks": col.count()}
