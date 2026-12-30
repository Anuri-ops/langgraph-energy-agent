"""Real MCP subprocess transport integration tests; no API keys needed."""
import asyncio
import csv
import unittest
from collections import Counter
from pathlib import Path

from mcp_lab.client import summarize

DATA = Path(__file__).resolve().parents[1] / "data" / "operational_data.csv"


class MCPIntegrationTests(unittest.TestCase):
    def test_discovery_and_all_summary(self):
        with DATA.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        result = asyncio.run(summarize())
        self.assertEqual(result["record_count"], len(rows))
        self.assertEqual(result["distinct_asset_count"], len({r["asset"] for r in rows}))
        self.assertEqual(result["status_counts"], dict(Counter(r["status"] for r in rows)))

    def test_fault_filter(self):
        with DATA.open(newline="", encoding="utf-8") as handle:
            fault_rows = [r for r in csv.DictReader(handle) if r["status"] == "FAULT"]
        result = asyncio.run(summarize("FAULT"))
        self.assertEqual(result["record_count"], len(fault_rows))
        self.assertEqual(result["status_counts"], {"FAULT": len(fault_rows)})
        self.assertEqual(result["distinct_asset_count"], len({r["asset"] for r in fault_rows}))

    def test_unsupported_filter(self):
        with self.assertRaises(ValueError):
            asyncio.run(summarize("DELETE"))


if __name__ == "__main__":
    unittest.main()
