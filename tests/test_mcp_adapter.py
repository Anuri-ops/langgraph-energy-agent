"""Exercise the opt-in LangChain adapter without involving a model."""
import json
from mcp_lab.agent_tool import mcp_status_summary


def test_adapter_invokes_real_mcp_tool():
    result = json.loads(mcp_status_summary.invoke({"status": "FAULT"}))
    assert result["record_count"] == 11
    assert result["distinct_asset_count"] == 5
    assert result["status_counts"] == {"FAULT": 11}
