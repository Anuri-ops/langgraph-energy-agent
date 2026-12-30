"""Official MCP client: discover and invoke the local read-only tool."""
import argparse
import asyncio
import json
import sys
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
STATUSES = ("ALL", "NORMAL", "FAULT", "CURTAILED")


async def summarize(status: str = "ALL") -> dict:
    if status not in STATUSES:
        raise ValueError("Unsupported status")
    params = StdioServerParameters(command=sys.executable,
        args=["-m", "mcp_lab.server"], cwd=str(ROOT), env={})
    async with asyncio.timeout(30):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=10)) as session:
                await session.initialize()
                available = await session.list_tools()
                if "status_summary" not in {tool.name for tool in available.tools}:
                    raise RuntimeError("Expected MCP tool not found")
                result = await session.call_tool("status_summary", {"status": status})
                if result.isError or not isinstance(result.structuredContent, dict):
                    raise RuntimeError("MCP summary failed")
                return result.structuredContent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--status", choices=STATUSES, default="ALL")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(summarize(args.status)), indent=2))


if __name__ == "__main__":
    main()
