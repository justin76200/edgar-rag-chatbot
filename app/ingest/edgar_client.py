"""
edgar_client.py
───────────────
Client für die SEC EDGAR API.

Wichtig: Die SEC verlangt einen User-Agent Header mit Kontakt-Info.
Rate Limit: max. 10 Requests/Sekunde.

Docs: https://www.sec.gov/edgar/sec-api-documentation
"""

from __future__ import annotations

import time
import httpx

from app.core.config import settings

BASE_SUBMISSIONS = "https://data.sec.gov/submissions"
BASE_ARCHIVES = "https://www.sec.gov/Archives/edgar/data"
TICKER_URL = "https://www.sec.gov/files/company_tickers.json"

HEADERS = {
    "User-Agent": settings.sec_user_agent,   # z.B. "Max Mustermann max@example.com"
    "Accept-Encoding": "gzip, deflate",
}

_last_request = 0.0


def _throttle() -> None:
    """SEC erlaubt max 10 req/s – wir bleiben konservativ bei 8/s."""
    global _last_request
    elapsed = time.time() - _last_request
    if elapsed < 0.125:
        time.sleep(0.125 - elapsed)
    _last_request = time.time()


def _get(url: str) -> httpx.Response:
    _throttle()
    resp = httpx.get(url, headers=HEADERS, timeout=30, follow_redirects=True)
    resp.raise_for_status()
    return resp


# ── Ticker → CIK ──────────────────────────────────────────────

def ticker_to_cik(ticker: str) -> str:
    """AAPL → '0000320193' (CIK mit führenden Nullen, 10-stellig)."""
    data = _get(TICKER_URL).json()
    ticker = ticker.upper()
    for entry in data.values():
        if entry["ticker"] == ticker:
            return str(entry["cik_str"]).zfill(10)
    raise ValueError(f"Ticker '{ticker}' nicht in EDGAR gefunden")


# ── Filings abrufen ───────────────────────────────────────────

def get_company_filings(cik: str) -> dict:
    """Alle Submissions einer Firma (Metadaten)."""
    return _get(f"{BASE_SUBMISSIONS}/CIK{cik}.json").json()


def list_filings(
    ticker: str,
    form_types: tuple[str, ...] = ("10-K", "10-Q"),
    limit: int = 5,
) -> list[dict]:
    """
    Liste der letzten Filings eines Tickers.

    Returns: [{accession, form, filing_date, primary_doc, cik, company}]
    """
    cik = ticker_to_cik(ticker)
    data = get_company_filings(cik)
    recent = data["filings"]["recent"]

    results = []
    for i in range(len(recent["form"])):
        if recent["form"][i] in form_types:
            results.append({
                "cik": cik,
                "company": data.get("name", ticker),
                "ticker": ticker.upper(),
                "form": recent["form"][i],
                "filing_date": recent["filingDate"][i],
                "accession": recent["accessionNumber"][i].replace("-", ""),
                "primary_doc": recent["primaryDocument"][i],
            })
        if len(results) >= limit:
            break
    return results


def fetch_filing_html(filing: dict) -> str:
    """Lädt das primäre Dokument eines Filings als HTML-Text."""
    cik_int = str(int(filing["cik"]))   # ohne führende Nullen
    url = f"{BASE_ARCHIVES}/{cik_int}/{filing['accession']}/{filing['primary_doc']}"
    return _get(url).text
