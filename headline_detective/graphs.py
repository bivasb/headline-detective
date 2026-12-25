"""Two LangGraph workflows. Only the detective decides what to delegate."""
from typing import TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph

from .a2a_client import collect_task, status_text
from .llm import extract, validate_extraction
from .schemas import Extraction, HeadlineRequest, Report, Resolution, ResolveRequest
from .tools import Directory, resolve


class State(TypedDict, total=False):
    request: dict
    candidates: list[dict]
    usage: dict
    resolution: dict
    result: dict


def build_resolver_graph(settings):
    directory = Directory(settings.sec_user_agent)

    async def lookup(state):
        request = ResolveRequest.model_validate(state["request"])
        valid = validate_extraction(request, Extraction(candidates=request.candidates))
        if valid.candidates != request.candidates:
            raise ValueError("Candidates must be distinct and grounded in exact headline evidence.")
        if not valid.candidates:
            result = Resolution(findings=[], source="none", retrieved_at="not requested", warnings=[])
        else:
            listings, source, as_of = await directory.get(request.mode)
            result = Resolution(
                findings=[resolve(candidate, listings) for candidate in valid.candidates],
                source=source, retrieved_at=as_of,
                warnings=["Directory matches identify securities, not the truth of the headline."],
            )
        return {"result": result.model_dump()}

    graph = StateGraph(State)
    graph.add_node("lookup_directory", lookup)
    graph.add_edge(START, "lookup_directory")
    graph.add_edge("lookup_directory", END)
    return graph.compile()


def build_detective_graph(settings):
    async def identify(state):
        request = HeadlineRequest.model_validate(state["request"])
        extraction, usage = await extract(request, settings)
        return {"candidates": [c.model_dump() for c in extraction.candidates],
                "usage": usage.model_dump()}

    def route(state):
        return "delegate" if state["candidates"] else "assemble"

    async def delegate(state):
        writer = get_stream_writer()

        def update(event):
            message = status_text(event)
            if message:
                writer({"agent": "Ticker Resolver", "message": message})
        payload = ResolveRequest.model_validate({
            **state["request"], "candidates": state["candidates"],
        })
        remote = Resolution.model_validate(await collect_task(
            settings.resolver_url, payload.model_dump(), update,
        ))
        if [f.candidate for f in remote.findings] != payload.candidates:
            raise ValueError("Resolver result does not correspond to delegated candidates.")
        return {"resolution": remote.model_dump()}

    def assemble(state):
        request = HeadlineRequest.model_validate(state["request"])
        resolution = state.get("resolution", {
            "findings": [], "source": "none", "retrieved_at": "not requested",
            "warnings": ["No grounded candidates; resolver was not contacted."],
        })
        result = Report(headline=request.headline, mode=request.mode,
                        resolution=Resolution.model_validate(resolution),
                        usage=state["usage"], warnings=[
                            "Headline assertions have not been independently verified.",
                            "Indirect exposure is a hypothesis, not a trade signal.",
                            "Demo uses a tiny illustrative registry." if request.mode == "demo"
                            else "Exact directory matches may miss aliases, private or foreign firms.",
                        ])
        return {"result": result.model_dump()}

    graph = StateGraph(State)
    graph.add_node("identify", identify)
    graph.add_node("delegate", delegate)
    graph.add_node("assemble", assemble)
    graph.add_edge(START, "identify")
    graph.add_conditional_edges("identify", route, {"delegate": "delegate", "assemble": "assemble"})
    graph.add_edge("delegate", "assemble")
    graph.add_edge("assemble", END)
    return graph.compile()
