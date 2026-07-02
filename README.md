# 📊 EDGAR RAG Chatbot

Ein RAG-Chatbot (Retrieval-Augmented Generation), der Fragen zu **SEC EDGAR Filings** beantwortet – 10-K Jahresberichte und 10-Q Quartalsberichte echter US-Unternehmen.

**Stack:** FastAPI · ChromaDB · sentence-transformers (lokale Embeddings) · Ollama oder Claude API

```
Frage: "Was sind Apples größte Risikofaktoren?"
  ↓
Semantische Suche in indexierten Filings (ChromaDB)
  ↓
Top-6 relevante Abschnitte + Frage → LLM
  ↓
Antwort mit Quellenangaben (Firma, Formtyp, Datum, Abschnitt)
```

## Features

- 📥 **Live EDGAR Ingestion** – Filings direkt von der SEC API laden (Ticker eingeben, fertig)
- 🔍 **Semantische Suche** – lokale Embeddings, keine API-Kosten
- 📑 **Section Detection** – erkennt Risk Factors, MD&A, Business etc. automatisch
- 💬 **Quellenangaben** – jede Antwort zeigt aus welchem Filing/Abschnitt sie stammt
- 🏠 **Läuft komplett lokal** – mit Ollama kein einziger API-Key nötig
- 🔄 **LLM austauschbar** – Ollama ↔ Claude API per Env-Variable

## Quickstart

### 1. Voraussetzungen

- Python 3.11+
- [Ollama](https://ollama.com) installiert mit einem Modell:
  ```bash
  ollama pull llama3.1:8b
  ```

### 2. Setup

```bash
git clone https://github.com/DEIN_USER/edgar-rag-chatbot.git
cd edgar-rag-chatbot

python -m venv .venv
# Windows:
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate

pip install -r requirements.txt

cp .env.example .env
# WICHTIG: SEC_USER_AGENT in .env mit deinem Namen/Email füllen!
# Die SEC blockt Requests ohne Identifikation.
```

### 3. Starten

```bash
uvicorn app.main:app --reload
```

→ **http://localhost:8000** öffnen

### 4. Benutzen

1. Ticker eingeben (z.B. `AAPL`, `MSFT`, `TSLA`) → **Filings laden**
2. Warten bis indexiert (~1-2 Min beim ersten Mal, Embedding-Modell wird geladen)
3. Fragen stellen:
   - *"Was sind die größten Risikofaktoren?"*
   - *"Wie bewertet das Management die Geschäftsentwicklung?"*
   - *"Welche Rechtsstreitigkeiten laufen?"*

## API

| Endpoint | Beschreibung |
|---|---|
| `POST /api/ingest` | `{ticker, forms, limit}` – Filings laden & indexieren |
| `POST /api/chat` | `{question, ticker?}` – RAG-Antwort mit Quellen |
| `GET /api/stats` | Anzahl indexierter Chunks |

## Claude API statt Ollama

In `.env`:
```
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
```

## Architektur

```
app/
├── main.py              # FastAPI Endpoints
├── core/config.py       # Settings (.env)
├── ingest/
│   ├── edgar_client.py  # SEC EDGAR API (Rate-Limiting, Ticker→CIK)
│   └── processor.py     # HTML→Text, Section Detection, Chunking
└── rag/
    ├── vectorstore.py   # ChromaDB + lokale Embeddings
    └── llm.py           # Ollama / Anthropic Abstraktion
frontend/
└── index.html           # Chat-UI (Vanilla JS)
```

## Wie es funktioniert

**Ingestion:** EDGAR liefert Filings als HTML (oft >1 MB). Der Processor extrahiert Text, erkennt Abschnitte per Regex (Item 1A = Risk Factors, Item 7 = MD&A, …) und schneidet überlappende Chunks à ~1200 Zeichen an Satzgrenzen.

**Retrieval:** Jeder Chunk wird mit `all-MiniLM-L6-v2` embedded (384 Dimensionen, läuft auf CPU). Bei einer Frage werden die 6 ähnlichsten Chunks per Cosine-Similarity geholt – optional gefiltert nach Ticker/Formtyp.

**Generation:** Die Chunks landen mit Quellen-Labels im Prompt. Das System-Prompt zwingt das LLM, nur aus den Auszügen zu antworten und Quellen zu nennen – das reduziert Halluzinationen deutlich.

## Hinweise

- Die SEC verlangt einen `User-Agent` mit Kontaktdaten und erlaubt max. 10 Requests/Sekunde – beides ist im Client umgesetzt.
- Kein Anlagetool: Der Bot gibt Fakten aus Filings wieder, keine Empfehlungen.

## Vorschau

![Demo](docs/demo_Stock_Chat.gif)

## Lizenz

MIT
