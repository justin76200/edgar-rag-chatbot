"""
llm.py
──────
LLM-Abstraktion mit zwei Backends:
  • ollama    – lokal, kostenlos (Default)
  • anthropic – Claude API (besserе Qualität, braucht API-Key)

Umschalten via LLM_PROVIDER in .env
"""

from __future__ import annotations

import httpx

from app.core.config import settings

SYSTEM_PROMPT = """Du bist ein Finanzanalyst-Assistent mit Zugriff auf SEC EDGAR Filings.

Regeln:
- Antworte NUR basierend auf den bereitgestellten Auszügen aus den Filings.
- Zitiere die Quelle: (Firma, Formtyp, Datum, Abschnitt).
- Wenn die Auszüge die Frage nicht beantworten, sage das ehrlich.
- Keine Anlageberatung – nur Fakten aus den Dokumenten.
- Antworte in der Sprache der Frage."""


def _build_prompt(question: str, context_chunks: list[dict]) -> str:
    context_parts = []
    for i, chunk in enumerate(context_chunks, 1):
        m = chunk["metadata"]
        context_parts.append(
            f"[Quelle {i}: {m['company']} {m['form']} vom {m['filing_date']}, "
            f"Abschnitt: {m['section']}]\n{chunk['text']}"
        )
    context = "\n\n---\n\n".join(context_parts)

    return f"""Auszüge aus SEC Filings:

{context}

---

Frage: {question}"""


# ── Ollama (lokal) ────────────────────────────────────────────

def _ask_ollama(question: str, context_chunks: list[dict]) -> str:
    resp = httpx.post(
        f"{settings.ollama_url}/api/chat",
        json={
            "model": settings.ollama_model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _build_prompt(question, context_chunks)},
            ],
            "stream": False,
        },
        timeout=180,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]


# ── Anthropic Claude ──────────────────────────────────────────

def _ask_anthropic(question: str, context_chunks: list[dict]) -> str:
    resp = httpx.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": settings.anthropic_api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": settings.anthropic_model,
            "max_tokens": 1500,
            "system": SYSTEM_PROMPT,
            "messages": [
                {"role": "user", "content": _build_prompt(question, context_chunks)},
            ],
        },
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["content"][0]["text"]


# ── Public API ────────────────────────────────────────────────

def ask(question: str, context_chunks: list[dict]) -> str:
    if settings.llm_provider == "anthropic":
        return _ask_anthropic(question, context_chunks)
    return _ask_ollama(question, context_chunks)
