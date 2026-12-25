"""SDK + LangGraph integration without any provider call."""
import httpx
import pytest

pytest.importorskip("a2a", reason="Install project dependencies for protocol tests")
pytest.importorskip("langgraph", reason="Install project dependencies for graph tests")

from headline_detective.a2a_client import collect_task
from headline_detective.config import Settings
from headline_detective.fixtures import SAMPLES
from headline_detective.schemas import HeadlineRequest, Report
from headline_detective.server import create_app


@pytest.fixture
def network(monkeypatch):
    settings = Settings(detective_url="http://detective/", resolver_url="http://resolver/")
    transports = {name: httpx.ASGITransport(app=create_app(name, settings))
                  for name in ("detective", "resolver")}
    class Router(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            return await transports[request.url.host].handle_async_request(request)
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(transport=Router(), **kw))
    return settings


async def test_two_agents(network):
    events = []
    data = await collect_task(network.detective_url,
                              HeadlineRequest(headline=SAMPLES[0]).model_dump(), events.append)
    report = Report.model_validate(data)
    assert len(report.resolution.findings) == 3
    assert report.usage.calls == 0
    assert events[0]["kind"] == "discovery"
    assert any("Ticker Resolver" in str(event) for event in events)
    assert any(event.get("kind") == "artifact-update" for event in events)
    assert events[-1]["status"]["state"] == "completed"


async def test_no_candidates(network):
    data = await collect_task(network.detective_url,
                              HeadlineRequest(headline=SAMPLES[3]).model_dump())
    report = Report.model_validate(data)
    assert not report.resolution.findings
    assert report.resolution.source == "none"


async def test_invalid_request(network):
    with pytest.raises(ValueError, match="A2A request failed"):
        await collect_task(network.detective_url, {"headline": ""})
