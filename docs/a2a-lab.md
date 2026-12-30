# Agent2Agent interoperability lab

This intentionally versioned A2A 0.3 demonstration uses the official Python SDK (0.3.26), rather than fabricating a proprietary protocol. Newer A2A 1.x is outside this lab's scope. A deterministic LangGraph caller discovers an agent card, delegates a fixed status request using A2A JSON-RPC, and receives a message from a separate energy peer. The peer calls the previously validated MCP tool over stdio. This demonstrates interoperability across the two protocols without an LLM or cloud credentials.

Only the four fixed statuses are accepted and only the existing synthetic CSV is queried. The separate peer binds to loopback for local learning; it is not a public authenticated service and must not be exposed or connected to confidential data. The existing Streamlit app and API are unchanged.

Run in two terminals from repository root (Python 3.11+):

```bash
python -m pip install -r requirements-dev.txt
python -m a2a_lab.server
```

```bash
python -m a2a_lab.client --status FAULT
python -m pytest -q tests/test_a2a_lab.py
```

Expected for the synthetic snapshot: 11 FAULT records across five distinct assets. The tests exercise SDK discovery and A2A request/response, LangGraph delegation, and the real MCP subprocess. No external paid inference, multi-turn task lifecycle or A2A 1.x conformance is claimed.

SDK release: https://pypi.org/project/a2a-sdk/0.3.26/
