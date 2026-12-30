"""Local peer agent: fixed status requests, delegated to the MCP service."""
import json

import uvicorn
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.apps import A2AStarletteApplication
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentSkill, UnsupportedOperationError
from a2a.utils import new_agent_text_message
from a2a.utils.errors import ServerError

from mcp_lab.client import STATUSES, summarize

URL = "http://127.0.0.1:8765/"


class EnergyPeer(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        query = context.get_user_input().strip().upper()
        if query not in STATUSES:
            response = {"error": "Unsupported status", "allowed": list(STATUSES)}
        else:
            try:
                response = await summarize(query)
            except Exception:
                response = {"error": "Local MCP data service unavailable"}
        await event_queue.enqueue_event(new_agent_text_message(json.dumps(response)))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise ServerError(error=UnsupportedOperationError())


card = AgentCard(
    name="Energy status peer",
    description="Read-only status summary over the synthetic operational dataset.",
    url=URL,
    version="0.1.0",
    default_input_modes=["text"],
    default_output_modes=["text"],
    capabilities=AgentCapabilities(streaming=False, push_notifications=False),
    skills=[AgentSkill(id="status-summary", name="Status summary", 
        description="Accepts ALL, NORMAL, FAULT or CURTAILED and returns record counts.",
        tags=["energy", "status", "synthetic"], examples=["FAULT"])],
)
app = A2AStarletteApplication(
    agent_card=card,
    http_handler=DefaultRequestHandler(agent_executor=EnergyPeer(), task_store=InMemoryTaskStore()),
).build()


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765)
