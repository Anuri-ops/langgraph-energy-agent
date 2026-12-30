"""Opt-in LangChain tool adapter for the existing LangGraph agent."""
import asyncio
import json
from typing import Literal

from langchain_core.tools import tool
from mcp_lab.client import summarize


@tool
def mcp_status_summary(status: Literal["ALL", "NORMAL", "FAULT", "CURTAILED"] = "ALL") -> str:
    """Count synthetic asset-day records and distinct assets by fixed status via MCP.
    Use only for a simple status-count summary, not arbitrary SQL or document guidance.
    """
    try:
        return json.dumps(asyncio.run(summarize(status)), sort_keys=True)
    except Exception:
        return "The local MCP status summary is unavailable."
