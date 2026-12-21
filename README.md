# mcp-forge

**Production-ready MCP servers in Python, with zero dependencies.**
A runtime, a project generator, and a protocol doctor that tells you why your
server does not show up in Claude Desktop.

[![PyPI](https://img.shields.io/pypi/v/mcp-forge-py?label=pypi%20%7C%20mcp-forge-py)](https://pypi.org/project/mcp-forge-py/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![tests](https://github.com/yeikiu/mcp-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/yeikiu/mcp-forge/actions/workflows/ci.yml)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![deps](https://img.shields.io/badge/runtime%20dependencies-0-success)

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-yeikiu-mcp-forge-65bf4fc2/badge.svg)](https://www.tensorblock.co/mcp/servers/github-yeikiu-mcp-forge-65bf4fc2)

---

## The problem

Writing the first MCP tool takes ten minutes. Making it survive contact with a
real client takes a week, and it is always the same week:

* a `print()` lands on stdout and the client silently refuses to start the server;
* the model sends a string where you expected an integer and the process dies;
* one slow HTTP call hangs the whole conversation because nothing has a timeout;
* a tool raises, the server exits, and the client shows "server disconnected";
* a tool name with a space in it makes the tool list disappear with no error.

mcp-forge is the hardened plumbing for exactly that week.

## Install

```bash
pip install mcp-forge-py
```

The package installs the `mcp-forge` CLI, the `mcp_forge` runtime and nothing
else: the runtime imports only the Python standard library. (On PyPI the
distribution is called `mcp-forge-py` because an unrelated project already
held the `mcp-forge` name.)

No wheels to audit and nothing pulled in behind it. Not on PyPI yet? Install
the same wheel straight from the [v1.0.0 release](https://github.com/yeikiu/mcp-forge/releases/tag/v1.0.0):

```bash
pip install https://github.com/yeikiu/mcp-forge/releases/download/v1.0.0/mcp_forge_py-1.0.0-py3-none-any.whl
# or track main:
pip install git+https://github.com/yeikiu/mcp-forge
```

## Quickstart (60 seconds, copy-paste)

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install mcp-forge-py
mcp-forge new weather-mcp -d "Weather tools for your agent."
cd weather-mcp
pip install -e ".[dev]"
pytest -q                                            # 5 passed
mcp-forge doctor -- python server.py                 # 14 passed, 0 failures
# then point any MCP client at it:
# { "mcpServers": { "weather": { "command": "python", "args": ["/abs/path/weather-mcp/server.py"] } } }
```

Or write it yourself — this is the whole API:

```python
from mcp_forge import Server, ToolError

app = Server("weather", "1.0.0")

@app.tool(
    description="Current temperature for a city.",
    input_schema={
        "type": "object",
        "properties": {"city": {"type": "string", "minLength": 2}},
        "required": ["city"],
        "additionalProperties": False,
    },
    timeout=10,
)
def temperature(city: str) -> str:
    if city.lower() == "atlantis":
        raise ToolError("that city is not on the map")
    return f"{city}: 21 C"

if __name__ == "__main__":
    app.run()
```

Point any MCP client at it:

```json
{ "mcpServers": { "weather": { "command": "python", "args": ["/abs/path/server.py"] } } }
```

## Why mcp-forge

Everything below is behaviour a real client will eventually force on you. The
question is whether you write it the hard way, on a Friday, during an outage:

| | Doing it by hand | With mcp-forge |
| --- | --- | --- |
| The model sends `"city": 42` | your function crashes mid-conversation | rejected before your code runs: `-32602 $.city: expected string, got int` |
| One tool hangs on a slow API | the whole chat freezes forever | 30s default timeout, per-tool override, error returned |
| A tool raises an exception | server dies, client shows "server disconnected" | `isError` result the model reads and recovers from; server stays up |
| You add a debug `print()` | client silently refuses to start the server | `log()` goes to stderr; stdout stays pure JSON-RPC |
| Client won't load your server | re-read the docs and guess | `mcp-forge doctor` names the failing check — on servers you did not write |
| Starting a new project | copy-paste from a tutorial | `mcp-forge new` scaffolds server, tests and README |
| Supply chain | SDK plus a transitive dependency tree to audit | zero dependencies, ~1k lines you can read in one sitting |

## What the runtime does for you

| | |
| --- | --- |
| **Schema validation** | Arguments are checked against `inputSchema` before your function runs. `{"city": 42}` comes back as `-32602 $.city: expected string, got int`, your code never sees it. |
| **Timeouts** | Every tool has one (30s default, per-tool override). A hung tool returns an error instead of freezing the chat. |
| **Errors as data** | `ToolError` and unexpected exceptions become `isError` results the model can read and recover from. The server stays up. |
| **Clean stdout** | JSON-RPC only. `log()` writes to stderr, where clients expect diagnostics. |
| **Structured output** | Declare an `outputSchema` and dicts are returned as `structuredContent` plus a readable text block. |
| **Protocol coverage** | `initialize` (2025-06-18, 2025-03-26, 2024-11-05), `notifications/initialized`, `ping`, `tools/list`, `tools/call`, correct JSON-RPC error codes. |
| **Concurrency** | A small thread pool runs tool calls; writes to stdout are serialised. |

## The doctor

`mcp-forge doctor` works against **any** stdio MCP server, not just generated
ones — Python, Node, Go, a binary, whatever you can launch. Here is its real
output against a deliberately broken server:

```
$ mcp-forge doctor -- python broken_server.py

  [PASS] initialize          handshake answered
  [FAIL] protocolVersion     '1.0' is not a published MCP revision
  [FAIL] serverInfo          name and version are required
  [WARN] capabilities.tools  no tools capability declared; clients may hide your tools
  [PASS] ping                answered
  [PASS] tools/list          1 tool(s)
  [FAIL] tool names          invalid: ['do it!']
  [FAIL] inputSchema         not an object schema: ['do it!']
  [WARN] descriptions        empty for: ['do it!']
  [WARN] unknown method      expected -32601, got None
  [FAIL] unknown tool        accepted a tool that does not exist
  [FAIL] survives traffic    no response within 8.0s for raw line '{ this is not json }'
  [FAIL] stdout purity       non-JSON line(s) on stdout, e.g. 'Starting my cool MCP server...'

  3 passed, 3 warnings, 7 failures
```

Exit code is non-zero when a check fails, so it drops straight into CI.
Full captured session: [`examples/output.txt`](examples/output.txt), raw
protocol traffic: [`examples/session.jsonl`](examples/session.jsonl).

## Testing your own server

`StdioClient` launches your server as a subprocess and speaks real MCP to it,
so your tests exercise the protocol, not your functions:

```python
from mcp_forge.client import StdioClient

with StdioClient([sys.executable, "server.py"]) as client:
    client.initialize()
    result = client.call_tool("temperature", {"city": "Las Palmas"})
    assert result["isError"] is False
```

## FAQ

**Why not the official SDK?** Use it if you want the full protocol surface
(resources, prompts, sampling, HTTP transport). mcp-forge is the opposite
trade: tools only, no dependencies, small enough to read in one sitting
(about a thousand lines), and built around validation, timeouts and failure modes.

**Does `doctor` work on non-Python servers?** Yes. It only needs a command
that speaks MCP over stdio.

**Is the validator a full JSON Schema implementation?** No, deliberately. It
covers the keywords tool schemas actually use and ignores the rest instead of
rejecting it. The list is in `src/mcp_forge/validate.py`.

## Licence

MIT — see [LICENSE](LICENSE).

## Pro pack

The free core above is MIT and stays MIT. The **[Pro pack](PRO.md)** is the
part that saves the other four days: `http-api`, `sqlite` and `scraper`
templates (retries, caching, rate limits, allow-listed SQL), a 32-check
conformance suite that works on servers you did not write, a CI workflow
matrix and a hardening guide — **39 EUR** one-off (solo dev), **149 EUR**
(team, up to 10 devs), 30-day refund. Full contents: [`PRO.md`](PRO.md).
