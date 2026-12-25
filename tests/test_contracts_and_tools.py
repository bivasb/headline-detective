import httpx
import pytest
from pydantic import ValidationError

from headline_detective.fixtures import DEMO_LISTINGS, SAMPLES, demo_extract
from headline_detective.llm import validate_extraction
from headline_detective.schemas import Candidate, Extraction, HeadlineRequest
from headline_detective.tools import SEC_URL, Directory, parse_directory, resolve


def candidate(company, relevance="direct", evidence=None):
    return Candidate(company=company, relevance=relevance, evidence=evidence or company,
                     rationale="Illustrative candidate")


@pytest.mark.parametrize("headline", [" ", "a" * 1001])
def test_invalid_headline(headline):
    with pytest.raises(ValidationError):
        HeadlineRequest(headline=headline)


def test_deterministic_demo():
    result = demo_extract(SAMPLES[0])
    assert [(c.company, c.relevance) for c in result.candidates] == [
        ("Nvidia", "direct"), ("AMD", "indirect"), ("TSMC", "indirect"),
    ]


def test_no_entities():
    assert not demo_extract(SAMPLES[3]).candidates


def test_extraction_rejects_fake_evidence_and_duplicate():
    request = HeadlineRequest(headline="Nvidia announces a chip")
    extraction = Extraction(candidates=[
        candidate("Nvidia"), candidate("Nvidia"),
        candidate("Apple", evidence="Nvidia"),
        candidate("AMD", "indirect", "not in evidence"),
        candidate("AMD", "indirect", "a chip"),
    ])
    assert [c.company for c in validate_extraction(request, extraction).candidates] == ["Nvidia", "AMD"]


@pytest.mark.parametrize(("name", "ticker"), [
    ("Nvidia", "NVDA"), ("AMD", "AMD"), ("TSMC", "TSM"), ("$AAPL", "AAPL"),
])
def test_exact_resolution(name, ticker):
    result = resolve(candidate(name), DEMO_LISTINGS)
    assert result.status == "matched"
    assert result.listings[0].ticker == ticker


def test_share_classes_not_collapsed():
    result = resolve(candidate("Alphabet"), DEMO_LISTINGS)
    assert result.status == "ambiguous"
    assert {row.ticker for row in result.listings} == {"GOOG", "GOOGL"}


@pytest.mark.parametrize("name", ["OpenAI", "Nvidi", "Google", "NVDA"])
def test_no_guess_or_parent_substitution(name):
    assert resolve(candidate(name), DEMO_LISTINGS).status == "unresolved"


def test_registry_schema_and_columns():
    data = {"fields": ["exchange", "name", "ticker", "cik"],
            "data": [["Nasdaq", "NVIDIA CORP", "NVDA", 1045810]]}
    listing = parse_directory(data)[0]
    assert listing.ticker == "NVDA" and listing.cik == "1045810"


async def test_demo_directory_needs_no_key():
    rows, source, _ = await Directory("").get("demo")
    assert rows == DEMO_LISTINGS and "fixture" in source


async def test_live_directory_cached(monkeypatch):
    calls = []
    def respond(request):
        calls.append(request)
        assert request.url == SEC_URL
        assert request.headers["user-agent"] == "Example contact@example.com"
        return httpx.Response(200, json={"fields": ["cik", "name", "ticker", "exchange"],
                                         "data": [[1, "Example Inc", "EX", "Nasdaq"]]})
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(
        transport=httpx.MockTransport(respond), **kw))
    directory = Directory("Example contact@example.com")
    first = await directory.get("live")
    assert first == await directory.get("live")
    assert len(calls) == 1


async def test_live_directory_requires_contact():
    with pytest.raises(ValueError, match="SEC_USER_AGENT"):
        await Directory("").get("live")
