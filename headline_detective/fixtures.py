"""Small illustrative registry. Example announcements are invented."""
import re

from .schemas import Candidate, Extraction, Listing

SAMPLES = [
    "Nvidia announces a new AI accelerator for cloud data centers",
    "Microsoft and OpenAI announce an expanded research partnership",
    "Apple reports a delay in its next iPhone launch",
    "A central bank announces a policy review",
]
DEMO_ROWS = [
    ("NVIDIA CORP", "NVDA", "1045810", "Nasdaq"),
    ("ADVANCED MICRO DEVICES INC", "AMD", "2488", "Nasdaq"),
    ("MICROSOFT CORP", "MSFT", "789019", "Nasdaq"),
    ("APPLE INC", "AAPL", "320193", "Nasdaq"),
    ("ALPHABET INC", "GOOG", "1652044", "Nasdaq"),
    ("ALPHABET INC", "GOOGL", "1652044", "Nasdaq"),
    ("TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD", "TSM", "1046179", "NYSE"),
]
ALIASES = {
    "nvidia": "nvidia", "amd": "advanced micro devices",
    "advanced micro devices": "advanced micro devices",
    "microsoft": "microsoft", "apple": "apple", "alphabet": "alphabet",
    "tsmc": "taiwan semiconductor manufacturing",
    "taiwan semiconductor manufacturing": "taiwan semiconductor manufacturing",
}
DEMO_LISTINGS = [Listing(company=n, ticker=t, cik=c, exchange=e) for n, t, c, e in DEMO_ROWS]


def demo_extract(headline: str) -> Extraction:
    names = list(ALIASES) + ["OpenAI", "Google"] + ["$" + row.ticker for row in DEMO_LISTINGS]
    matches = []
    for name in sorted(names, key=len, reverse=True):
        match = re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", headline, re.I)
        if match and not any(match.start() < end and match.end() > start
                             for start, end, _ in matches):
            matches.append((match.start(), match.end(), match.group()))
    candidates = [
        Candidate(company=name, relevance="direct", evidence=name,
                  rationale="Explicit company mention; demo does not infer the event's truth.")
        for _, _, name in sorted(matches)[:8]
    ]
    if headline == SAMPLES[0]:
        candidates.append(Candidate(
            company="AMD", relevance="indirect", evidence="new AI accelerator",
            rationale="Possible competitive exposure; the headline does not establish impact.",
        ))
        candidates.append(Candidate(
            company="TSMC", relevance="indirect", evidence="new AI accelerator",
            rationale="Possible manufacturing-chain exposure; no supply agreement is established.",
        ))
    return Extraction(candidates=candidates)
