# MCP energy tools (local portfolio lab)

This extension uses the official MCP Python SDK over stdio. The server exposes a single read-only, deterministic status summary over the repository's synthetic CSV. The client negotiates a session, discovers the tool and calls it with a restricted status enum. It returns counts of asset-day records and distinct assets, not unique incidents. No arbitrary SQL, shell commands, external network endpoints, real credentials or paid LLM calls are needed for the protocol test.

## Run locally (Python 3.11+)

From the repository root:

```bash
python -m pip install -r requirements-mcp.txt
python -m mcp_lab.client --status FAULT
python -m unittest discover -s tests -p test_mcp_lab.py -v
```

The official MCP protocol is exercised end-to-end using an actual subprocess and the existing synthetic CSV. Tests compare results directly with independently read CSV rows.

## Optional existing LangGraph integration

Install the normal project requirements plus requirements-mcp.txt, then set the environment variable ENERGY_AGENT_USE_MCP=1 before importing or running agent.py. The optional LangChain tool calls the same MCP client. The existing document and guarded NL-to-SQL tools remain active; when the flag is absent the existing agent behavior is unchanged. Normal agent execution may call the configured OpenAI model and incur charges. The protocol tests do not test live model routing. Do not expose this lab to the public internet or commit keys.

Reference: https://github.com/modelcontextprotocol/python-sdk

Local verification (30 December 2026): all three subprocess protocol tests passed; the FAULT status query returned 11 asset-day records across five distinct assets. The optional LangChain adapter is covered by a separate regression test in CI. Live LLM routing is not part of this verification.
