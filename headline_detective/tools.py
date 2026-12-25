"""SEC ticker directory tool; not a relationship, market-price, or event-verification tool."""
import asyncio
import re
import time
from datetime import datetime, timezone

import httpx

from .fixtures import ALIASES, DEMO_LISTINGS
from .schemas import Candidate, Finding, Listing

SEC_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
SUFFIXES = {"inc", "incorporated", "corp", "corporation", "co", "company",
            "ltd", "limited", "plc", "llc", "sa", "nv", "ag"}


def normalize(name: str) -> str:
    words = re.findall(r"[a-z0-9]+", name.lower())
    while words and words[-1] in SUFFIXES:
        words.pop()
    return " ".join(words)


def resolve(candidate: Candidate, listings: list[Listing]) -> Finding:
    query = normalize(candidate.company)
    target = ALIASES.get(query, query)
    # Exact normalized legal name/curated alias only; no fuzzy auto-selection.
    matches = [row for row in listings if target and normalize(row.company) == target]
    # Explicit ticker spelling is accepted only with a dollar-sign prefix.
    if candidate.company.startswith("$"):
        matches = [row for row in listings if row.ticker == candidate.company[1:].upper()]
    unique = {(row.ticker, row.cik, row.exchange): row for row in matches}
    choices = sorted(unique.values(), key=lambda row: (row.ticker, row.exchange))
    status = "unresolved" if not choices else "matched" if len(choices) == 1 else "ambiguous"
    return Finding(candidate=candidate, status=status, listings=choices[:12])


def parse_directory(payload: dict) -> list[Listing]:
    fields = payload["fields"]
    columns = {name: fields.index(name) for name in ("cik", "name", "ticker", "exchange")}
    results = []
    for row in payload["data"]:
        if not row[columns["ticker"]] or not row[columns["name"]]:
            continue
        results.append(Listing(
            company=str(row[columns["name"]]), ticker=str(row[columns["ticker"]]),
            cik=str(row[columns["cik"]]), exchange=str(row[columns["exchange"]] or "unknown"),
        ))
    if not results:
        raise ValueError("SEC directory contained no listing records.")
    return results


class Directory:
    """One cached download per resolver process per hour; coalesce concurrent requests."""
    def __init__(self, user_agent: str):
        self.user_agent = user_agent
        self._cache = None
        self._expires = 0.0
        self._lock = asyncio.Lock()

    async def get(self, mode):
        if mode == "demo":
            return DEMO_LISTINGS, "Illustrative local fixture", "not a live retrieval"
        if "@" not in self.user_agent:
            raise ValueError("Set SEC_USER_AGENT to your name/organization and contact email.")
        async with self._lock:
            if self._cache is not None and time.monotonic() < self._expires:
                return self._cache
            try:
                async with httpx.AsyncClient(timeout=20, follow_redirects=False,
                                             trust_env=False) as client:
                    response = await client.get(SEC_URL, headers={
                        "User-Agent": self.user_agent, "Accept": "application/json",
                    })
                    response.raise_for_status()
                    rows = parse_directory(response.json())
            except (httpx.HTTPError, KeyError, ValueError, TypeError, IndexError):
                raise ValueError("SEC directory unavailable or invalid; no ticker was guessed.") from None
            self._cache = (rows, SEC_URL, datetime.now(timezone.utc).isoformat())
            self._expires = time.monotonic() + 3600
            return self._cache
