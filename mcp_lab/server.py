"""Serve deterministic, read-only tools over MCP stdio; no model or network calls."""
import csv
from collections import Counter
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel

DATA = Path(__file__).resolve().parents[1] / "data" / "operational_data.csv"
Status = Literal["ALL", "NORMAL", "FAULT", "CURTAILED"]
mcp = FastMCP("Energy operational data (synthetic)")
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False,
    idempotentHint=True, openWorldHint=False)


class StatusSummary(BaseModel):
    dataset: str
    filter: Status
    record_count: int
    distinct_asset_count: int
    status_counts: dict[str, int]


@mcp.tool(annotations=READ_ONLY, structured_output=True)
def status_summary(status: Status = "ALL") -> StatusSummary:
    """Summarize synthetic asset-day records by status and count distinct assets.

    Counts are records, not unique incidents. The dataset is a fixed demo snapshot.
    """
    with DATA.open(newline="", encoding="utf-8") as handle:
        rows = [r for r in csv.DictReader(handle) if status == "ALL" or r["status"] == status]
    counts = Counter(r["status"] for r in rows)
    return StatusSummary(
        dataset="synthetic operational data",
        filter=status,
        record_count=len(rows),
        distinct_asset_count=len({r["asset"] for r in rows}),
        status_counts=dict(sorted(counts.items())),
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
