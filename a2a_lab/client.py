"""A deterministic LangGraph caller delegates to a local A2A peer via JSON-RPC."""
import argparse
import json
from typing import TypedDict
from uuid import uuid4

import httpx
from langgraph.graph import START, END, StateGraph
from mcp_lab.client import STATUSES


class State(TypedDict, total=False):
    status: str
    result: dict


def request_summary(client, status: str) -> dict:
    if status not in STATUSES:
        raise ValueError("Unsupported status")
    card = client.get("/.well-known/agent-card.json")
    card.raise_for_status()
    if not any(s["id"] == "status-summary" for s in card.json()["skills"]):
        raise RuntimeError("Expected peer skill not available")
    response = client.post("/", json={
        "jsonrpc": "2.0", "id": str(uuid4()), "method": "message/send",
        "params": {"message": {"kind": "message", "messageId": str(uuid4()),
            "role": "user", "parts": [{"kind": "text", "text": status}]}},
    })
    response.raise_for_status()
    payload = response.json()
    if "error" in payload:
        raise RuntimeError("Peer rejected the A2A request")
    message = payload["result"]
    if message["kind"] != "message" or message["role"] != "agent":
        raise RuntimeError("Unexpected peer response")
    result = json.loads(message["parts"][0]["text"])
    if "error" in result or result.get("filter") != status:
        raise RuntimeError("Peer did not return the requested summary")
    return result


def build_graph(client):
    def delegate(state: State) -> State:
        return {"result": request_summary(client, state["status"])}
    graph = StateGraph(State)
    graph.add_node("delegate", delegate)
    graph.add_edge(START, "delegate")
    graph.add_edge("delegate", END)
    return graph.compile()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status", choices=STATUSES, default="ALL")
    args = parser.parse_args()
    with httpx.Client(base_url="http://127.0.0.1:8765", timeout=40, trust_env=False) as client:
        print(json.dumps(build_graph(client).invoke({"status": args.status})["result"], indent=2))


if __name__ == "__main__":
    main()
