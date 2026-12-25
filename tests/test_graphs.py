import pytest

pytest.importorskip("langgraph", reason="Install project dependencies for graph tests")
pytest.importorskip("a2a", reason="Install project dependencies for graph tests")

from headline_detective import graphs
from headline_detective.config import Settings
from headline_detective.fixtures import SAMPLES, demo_extract
from headline_detective.schemas import HeadlineRequest, Report, ResolveRequest, Resolution


async def test_no_candidates_skips_remote_agent(monkeypatch):
    async def forbidden(*args, **kwargs):
        pytest.fail("Empty investigation delegated")
    monkeypatch.setattr(graphs, "collect_task", forbidden)
    result = await graphs.build_detective_graph(Settings()).ainvoke({
        "request": HeadlineRequest(headline=SAMPLES[3]).model_dump(),
    })
    report = Report.model_validate(result["result"])
    assert not report.resolution.findings and report.usage.calls == 0


async def test_resolver_graph():
    request = ResolveRequest(headline=SAMPLES[0], candidates=demo_extract(SAMPLES[0]).candidates)
    state = await graphs.build_resolver_graph(Settings()).ainvoke({"request": request.model_dump()})
    result = Resolution.model_validate(state["result"])
    assert [f.listings[0].ticker for f in result.findings] == ["NVDA", "AMD", "TSM"]
