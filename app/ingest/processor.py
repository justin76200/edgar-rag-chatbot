"""
processor.py
────────────
HTML-Filings säubern und in Chunks für die Vektor-DB zerlegen.

SEC-Filings sind riesige HTML-Dokumente (10-Ks oft >1 MB).
Strategie:
  1. HTML → Plaintext (BeautifulSoup)
  2. Abschnitte erkennen (Item 1, Item 1A Risk Factors, Item 7 MD&A, …)
  3. Chunks mit Überlappung schneiden, Metadaten anhängen
"""

from __future__ import annotations

import re
from bs4 import BeautifulSoup

# Die wichtigsten 10-K / 10-Q Abschnitte für Q&A
SECTION_PATTERNS = [
    (r"item\s*1a[\.\s]*risk\s*factors", "Risk Factors"),
    (r"item\s*1[\.\s]*business", "Business"),
    (r"item\s*7a[\.\s]*quantitative", "Market Risk"),
    (r"item\s*7[\.\s]*management", "MD&A"),
    (r"item\s*8[\.\s]*financial", "Financial Statements"),
    (r"item\s*2[\.\s]*management", "MD&A"),          # 10-Q
    (r"item\s*3[\.\s]*quantitative", "Market Risk"), # 10-Q
]


def html_to_text(html: str) -> str:
    """HTML → sauberer Plaintext."""
    soup = BeautifulSoup(html, "html.parser")

    # Tabellen, Skripte, Styles raus
    for tag in soup(["script", "style"]):
        tag.decompose()

    text = soup.get_text(separator="\n")

    # Whitespace normalisieren
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\xa0", " ", text)
    return text.strip()


def detect_section(text_before: str) -> str:
    """Findet den letzten erkannten Abschnitt vor der aktuellen Position."""
    lowered = text_before[-3000:].lower()
    best = "General"
    best_pos = -1
    for pattern, name in SECTION_PATTERNS:
        for m in re.finditer(pattern, lowered):
            if m.start() > best_pos:
                best_pos = m.start()
                best = name
    return best


def chunk_text(
    text: str,
    chunk_size: int = 1200,
    overlap: int = 200,
) -> list[dict]:
    """
    Zerlegt Text in überlappende Chunks.
    Schneidet bevorzugt an Satzenden.

    Returns: [{text, section, position}]
    """
    chunks = []
    start = 0
    n = len(text)

    while start < n:
        end = min(start + chunk_size, n)

        # An Satzende schneiden wenn möglich
        if end < n:
            last_period = text.rfind(". ", start + chunk_size // 2, end)
            if last_period != -1:
                end = last_period + 1

        chunk = text[start:end].strip()
        if len(chunk) > 100:   # Mini-Chunks überspringen
            chunks.append({
                "text": chunk,
                "section": detect_section(text[:start]),
                "position": len(chunks),
            })

        start = end - overlap if end < n else n

    return chunks


def process_filing(html: str, filing_meta: dict) -> list[dict]:
    """
    Komplette Verarbeitung: HTML → Chunks mit Metadaten.

    Returns: [{id, text, metadata}] bereit für die Vektor-DB
    """
    text = html_to_text(html)
    chunks = chunk_text(text)

    docs = []
    for c in chunks:
        docs.append({
            "id": f"{filing_meta['accession']}_{c['position']}",
            "text": c["text"],
            "metadata": {
                "ticker": filing_meta["ticker"],
                "company": filing_meta["company"],
                "form": filing_meta["form"],
                "filing_date": filing_meta["filing_date"],
                "section": c["section"],
                "accession": filing_meta["accession"],
            },
        })
    return docs
