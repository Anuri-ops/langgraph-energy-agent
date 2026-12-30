"""Exercise actual SDK A2A transport, LangGraph delegation, and MCP backend."""
import pytest
from starlette.testclient import TestClient
from a2a_lab.server import app
from a2a_lab.client import build_graph


def test_discovery_and_delegation():
    with TestClient(app) as client:
        card = client.get("/.well-known/agent-card.json")
        assert card.status_code == 200
        assert card.json()["name"] == "Energy status peer"
        result = build_graph(client).invoke({"status": "FAULT"})["result"]
        assert result["record_count"] == 11
        assert result["distinct_asset_count"] == 5
        assert result["status_counts"] == {"FAULT": 11}


def test_invalid_status_is_rejected():
    with TestClient(app) as client:
        with pytest.raises(ValueError):
            build_graph(client).invoke({"status": "DELETE"})
