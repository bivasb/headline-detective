from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from headline_detective import llm
from headline_detective.config import Settings
from headline_detective.schemas import Candidate, Extraction, HeadlineRequest


async def test_demo_does_not_call_model(monkeypatch):
    monkeypatch.setattr(llm, "AsyncOpenAI", lambda **kw: pytest.fail("Demo used OpenAI"))
    _, usage = await llm.extract(HeadlineRequest(headline="Nvidia announces a chip"), Settings())
    assert usage.calls == 0


async def test_live_uses_one_bounded_structured_call(monkeypatch):
    parsed = Extraction(candidates=[Candidate(company="Nvidia", relevance="direct",
                                              evidence="Nvidia", rationale="Named company")])
    parse = AsyncMock(return_value=SimpleNamespace(status="completed", output_parsed=parsed,
                                                    usage=SimpleNamespace(input_tokens=30, output_tokens=20)))
    class MockClient:
        def __init__(self, **kw):
            assert kw["max_retries"] == 0
            self.responses = SimpleNamespace(parse=parse)
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
    monkeypatch.setattr(llm, "AsyncOpenAI", MockClient)
    result, usage = await llm.extract(HeadlineRequest(headline="Nvidia announces a chip", mode="live"),
                                      Settings(openai_key="test"))
    assert result == parsed and usage.calls == 1
    parse.assert_awaited_once()
    assert parse.call_args.kwargs["max_output_tokens"] == 2400
    assert parse.call_args.kwargs["store"] is False
    assert parse.call_args.kwargs["model"] == "gpt-5-nano"


async def test_live_missing_key():
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        await llm.extract(HeadlineRequest(headline="Nvidia announces a chip", mode="live"), Settings())
