"""
main.py – FastAPI App

Endpoints:
  POST /api/ingest        {ticker, forms, limit}  → Filings laden & indexieren
  POST /api/chat          {question, ticker?}     → RAG-Antwort mit Quellen
  GET  /api/stats                                 → Anzahl Chunks in der DB
  GET  /health
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.ingest.edgar_client import list_filings, fetch_filing_html
from app.ingest.processor import process_filing
from app.rag.vectorstore import add_documents, query, stats
from app.rag.llm import ask

app = FastAPI(title="EDGAR RAG Chatbot", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Schemas ───────────────────────────────────────────────────

class IngestRequest(BaseModel):
    ticker: str
    forms: list[str] = ["10-K", "10-Q"]
    limit: int = 3


class ChatRequest(BaseModel):
    question: str
    ticker: str | None = None
    form: str | None = None
    n_results: int = 6


# ── Endpoints ─────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/stats")
def get_stats():
    return stats()


@app.post("/api/ingest")
def ingest(req: IngestRequest):
    """Filings von EDGAR laden, verarbeiten und indexieren."""
    try:
        filings = list_filings(req.ticker, tuple(req.forms), req.limit)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    if not filings:
        raise HTTPException(status_code=404, detail="Keine Filings gefunden")

    total_chunks = 0
    processed = []
    for filing in filings:
        html = fetch_filing_html(filing)
        docs = process_filing(html, filing)
        total_chunks += add_documents(docs)
        processed.append({
            "form": filing["form"],
            "date": filing["filing_date"],
            "chunks": len(docs),
        })

    return {
        "ticker": req.ticker.upper(),
        "filings_processed": processed,
        "total_chunks_added": total_chunks,
    }


@app.post("/api/chat")
def chat(req: ChatRequest):
    """RAG: relevante Chunks suchen → LLM antwortet mit Quellen."""
    hits = query(req.question, req.n_results, req.ticker, req.form)

    if not hits:
        raise HTTPException(
            status_code=404,
            detail="Keine indexierten Dokumente – erst /api/ingest aufrufen",
        )

    answer = ask(req.question, hits)

    return {
        "answer": answer,
        "sources": [
            {
                "company": h["metadata"]["company"],
                "form": h["metadata"]["form"],
                "date": h["metadata"]["filing_date"],
                "section": h["metadata"]["section"],
                "relevance": round(1 - h["distance"], 3),
                "excerpt": h["text"][:200] + "…",
            }
            for h in hits
        ],
    }


# Frontend ausliefern (einfaches Chat-UI)
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
