"""Expose a compiled LangGraph through the official A2A Python SDK."""

import argparse
import json
import logging

import uvicorn
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.apps import A2AStarletteApplication
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentSkill,
    DataPart,
    InvalidParamsError,
    Part,
    TaskState,
    UnsupportedOperationError,
)
from a2a.utils import new_agent_text_message, new_task
from a2a.utils.errors import ServerError
from pydantic import ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from .config import Settings
from .graphs import build_detective_graph, build_resolver_graph
from .schemas import HeadlineRequest, ResolveRequest

logger = logging.getLogger(__name__)


def read_request(context: RequestContext, schema):
    if context.message is None:
        raise ValueError("A message is required.")
    data_parts = [part.root.data for part in context.message.parts
                  if isinstance(part.root, DataPart)]
    if len(data_parts) == 1:
        return schema.model_validate(data_parts[0])
    if not data_parts:
        # JSON text also works when experimenting with an A2A inspector.
        return schema.model_validate_json(context.get_user_input())
    raise ValueError("Send exactly one request data part.")


class GraphExecutor(AgentExecutor):
    def __init__(self, graph, name, schema):
        self.graph, self.name, self.schema = graph, name, schema

    async def execute(self, context: RequestContext, event_queue: EventQueue):
        try:
            request = read_request(context, self.schema)
        except (ValueError, ValidationError):
            raise ServerError(error=InvalidParamsError(
                message="Expected a headline (5-1000 characters), mode, and candidates for the resolver."
            )) from None
        # One message creates one investigation. Task resumption is outside this version's scope.
        if context.current_task:
            raise ServerError(error=UnsupportedOperationError(message="Create a new investigation task."))
        task = new_task(context.message)
        await event_queue.enqueue_event(task)
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        await updater.update_status(TaskState.working, new_agent_text_message(
            f"{self.name}: starting {request.mode} workflow", task.context_id, task.id
        ))
        result = None
        try:
            async for mode, value in self.graph.astream(
                {"request": request.model_dump()}, stream_mode=["updates", "custom"]
            ):
                if mode == "custom":
                    description = f"{value['agent']}: {value['message']}"
                else:
                    step, update = next(iter(value.items()))
                    description = f"{self.name}: completed {step}"
                    if "result" in update:
                        result = update["result"]
                await updater.update_status(TaskState.working, new_agent_text_message(
                    description, task.context_id, task.id
                ))
            if result is None:
                raise ValueError("Workflow ended without a result.")
            await updater.add_artifact(
                [Part(root=DataPart(data=result))], name=f"{self.name.lower()}-result.json"
            )
            await updater.complete()
        except Exception as exc:
            # Log the type only. Provider exceptions can contain authenticated request URLs.
            logger.error("%s task failed (%s)", self.name, type(exc).__name__)
            message = (str(exc) if type(exc) is ValueError else
                       "Workflow failed. Check agent reachability and local configuration.")
            await updater.update_status(TaskState.failed, new_agent_text_message(
                message[:500], task.context_id, task.id
            ), final=True)

    async def cancel(self, context: RequestContext, event_queue: EventQueue):
        raise ServerError(error=UnsupportedOperationError(
            message="Cancellation is not implemented for these short tasks."
        ))


def create_app(agent: str, settings: Settings | None = None, public_url: str | None = None):
    settings = settings or Settings.load()
    is_resolver = agent == "resolver"
    name = "Ticker Resolver" if is_resolver else "Headline Detective"
    schema = ResolveRequest if is_resolver else HeadlineRequest
    example = {"headline": "Nvidia announces an accelerator", "mode": "demo"}
    if is_resolver:
        example["candidates"] = [{"company": "Nvidia", "relevance": "direct",
                                  "evidence": "Nvidia", "rationale": "Explicit mention"}]
    skill = AgentSkill(
        id="resolve_tickers" if is_resolver else "investigate_headline",
        name=name,
        description="Resolve candidate company names against a ticker directory" if is_resolver
        else "Identify direct and possible indirect company exposure to a headline",
        tags=["finance", "entity-resolution", "langgraph"],
        examples=[json.dumps(example)],
    )
    card = AgentCard(
        name=name, description=f"Headline Detective: {name}, powered by LangGraph",
        url=public_url or (settings.resolver_url if is_resolver else settings.detective_url),
        version="0.1.0", protocol_version="0.3.0",
        default_input_modes=["application/json"], default_output_modes=["application/json"],
        capabilities=AgentCapabilities(streaming=True, push_notifications=False), skills=[skill],
    )
    graph = build_resolver_graph(settings) if is_resolver else build_detective_graph(settings)
    handler = DefaultRequestHandler(
        agent_executor=GraphExecutor(graph, name, schema), task_store=InMemoryTaskStore()
    )
    app = A2AStarletteApplication(agent_card=card, http_handler=handler).build()

    async def ping(request: Request):
        return JSONResponse({"status": "Healthy"})

    app.routes.append(Route("/ping", ping, methods=["GET"]))
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("agent", choices=["resolver", "detective"])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int)
    parser.add_argument("--public-url")
    args = parser.parse_args()
    port = args.port or (9011 if args.agent == "resolver" else 9010)
    uvicorn.run(create_app(args.agent, public_url=args.public_url), host=args.host, port=port,
                log_level="warning", access_log=False)


if __name__ == "__main__":
    main()
