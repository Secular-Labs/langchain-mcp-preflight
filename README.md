# Check an MCP server before your LangChain agent uses it

An agent trusts whatever tools you load into it. This small example checks a remote MCP server first, with [ConnectorCrew.com](https://connectorcrew.com)'s free public checks, and hands the tools to a [LangChain](https://docs.langchain.com) agent only if the server passes. It uses LangChain's [`MCPAdapter`](https://docs.langchain.com/oss/python/langchain/mcp), which LangChain still marks as beta.

1. **Protocol and security checks.** The server must not fail either one. If a check fails, cannot run, or gives an unclear result, no tools are loaded.
2. **Read-only tools by default.** Only tools the server marks `readOnlyHint: true` are loaded, unless you ask for the rest.

The page [LangChain MCP tools example](https://connectorcrew.com/langchain-mcp) explains how to read each result.

## Run it

You need Python 3.11 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python checked_mcp.py https://learn.microsoft.com/api/mcp
```

No account or key is needed for the check. To ask an agent a question, install your model's LangChain package, set its key, and add the question and the model:

```bash
.venv/bin/python checked_mcp.py https://learn.microsoft.com/api/mcp "How do I create an Azure Function in Python?" --model "<provider>:<model>"
```

| Option | Effect |
|---|---|
| `--strict` | Also refuse servers with things "Worth fixing" |
| `--allow-writes` | Also load tools that are not marked read-only |

## Use it in your own agent

```python
from langchain.agents import create_agent
from checked_mcp import load_checked_tools

tools = await load_checked_tools("https://learn.microsoft.com/api/mcp")  # raises ServerRefused
agent = create_agent(model, tools)
```

## What it does not do

- The server's address is sent to ConnectorCrew.com, which lists the server's tools and calls none of them. Do not use it for a private address.
- Servers that need sign-in are refused, because the checker never signs in.
- A server marks its own tools as read-only, and it can change after the check. Treat a pass as a first filter, not a guarantee or a certification, and keep human approval for anything that matters.

## Tests

```bash
.venv/bin/python test_checked_mcp.py         # offline
.venv/bin/python test_checked_mcp.py --live  # also runs a scripted agent against a public server
```

Made by Secular Labs, which runs ConnectorCrew.com. Not affiliated with LangChain, Microsoft or Anthropic.

## Licence

The files in this repository are under the [MIT licence](LICENSE). It does not cover the hosted service or the ConnectorCrew name and logo. Use of the service is under its [terms](https://connectorcrew.com/terms).
