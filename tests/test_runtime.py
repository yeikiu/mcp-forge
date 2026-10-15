import io
import json
import time

import pytest

from mcp_forge import Server, ToolError
from mcp_forge.runtime import PROTOCOL_VERSIONS


def build_server() -> Server:
    app = Server("test-server", "9.9.9", instructions="hi", default_timeout=1.0)

    @app.tool(description="Echo a message.",
              input_schema={"type": "object",
                            "properties": {"message": {"type": "string", "minLength": 1}},
                            "required": ["message"], "additionalProperties": False})
    def echo(message: str) -> str:
        return message

    @app.tool(description="Return structured data.",
              output_schema={"type": "object", "properties": {"n": {"type": "integer"}}})
    def counter(n: int = 1) -> dict:
        return {"n": n}

    @app.tool(description="Always explodes.")
    def boom() -> str:
        raise ToolError("nothing to see here")

    @app.tool(description="Raises an unexpected error.")
    def crash() -> str:
        return 1 / 0

    @app.tool(description="Sleeps too long.", timeout=0.2)
    def slow() -> str:
        time.sleep(2.0)
        return "done"

    return app


def request(method: str, params=None, request_id=1):
    message = {"jsonrpc": "2.0", "id": request_id, "method": method}
    if params is not None:
        message["params"] = params
    return message


@pytest.fixture()
def app() -> Server:
    return build_server()


def test_initialize_echoes_a_supported_version(app):
    result = app.dispatch(request("initialize", {"protocolVersion": "2024-11-05"}))["result"]
    assert result["protocolVersion"] == "2024-11-05"
    assert result["serverInfo"] == {"name": "test-server", "version": "9.9.9"}
    assert result["capabilities"]["tools"] == {"listChanged": False}
    assert result["instructions"] == "hi"


def test_initialize_falls_back_for_unknown_version(app):
    result = app.dispatch(request("initialize", {"protocolVersion": "1999-01-01"}))["result"]
    assert result["protocolVersion"] == PROTOCOL_VERSIONS[0]


def test_notifications_get_no_response(app):
    assert app.dispatch({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert app.initialized is True


def test_tools_list_exposes_schemas(app):
    tools = app.dispatch(request("tools/list"))["result"]["tools"]
    by_name = {t["name"]: t for t in tools}
    assert set(by_name) == {"echo", "counter", "boom", "crash", "slow"}
    assert by_name["echo"]["inputSchema"]["required"] == ["message"]
    # schema inferred from the signature when none is declared
    assert by_name["counter"]["inputSchema"]["properties"]["n"] == {"type": "integer"}
    assert "required" not in by_name["counter"]["inputSchema"]
    assert by_name["counter"]["outputSchema"]["type"] == "object"


def test_tool_call_returns_text_content(app):
    result = app.dispatch(request("tools/call", {"name": "echo",
                                                 "arguments": {"message": "hola"}}))["result"]
    assert result == {"content": [{"type": "text", "text": "hola"}], "isError": False}


def test_structured_content_when_output_schema_declared(app):
    result = app.dispatch(request("tools/call", {"name": "counter",
                                                 "arguments": {"n": 4}}))["result"]
    assert result["structuredContent"] == {"n": 4}
    assert json.loads(result["content"][0]["text"]) == {"n": 4}


def test_invalid_arguments_are_a_protocol_error(app):
    response = app.dispatch(request("tools/call", {"name": "echo", "arguments": {"message": ""}}))
    assert response["error"]["code"] == -32602
    assert "minLength" in response["error"]["message"]


def test_unknown_tool_is_rejected(app):
    response = app.dispatch(request("tools/call", {"name": "ghost", "arguments": {}}))
    assert response["error"]["code"] == -32602


def test_tool_error_is_data_not_a_crash(app):
    result = app.dispatch(request("tools/call", {"name": "boom", "arguments": {}}))["result"]
    assert result["isError"] is True
    assert result["content"][0]["text"] == "nothing to see here"


def test_unexpected_exception_is_reported(app):
    result = app.dispatch(request("tools/call", {"name": "crash", "arguments": {}}))["result"]
    assert result["isError"] is True
    assert "ZeroDivisionError" in result["content"][0]["text"]


def test_timeout_does_not_hang_the_client(app):
    started = time.time()
    result = app.dispatch(request("tools/call", {"name": "slow", "arguments": {}}))["result"]
    assert result["isError"] is True
    assert "timed out" in result["content"][0]["text"]
    assert time.time() - started < 1.5


def test_unknown_method(app):
    assert app.dispatch(request("resources/list"))["error"]["code"] == -32601


def test_duplicate_tool_names_are_refused(app):
    with pytest.raises(ValueError):
        @app.tool(description="again")
        def echo() -> str:  # noqa: F811 - deliberate clash
            return ""


def test_run_reads_stdin_and_writes_only_json(app):
    lines = [
        json.dumps(request("initialize", {"protocolVersion": "2025-06-18"}, 1)),
        json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        "not json at all",
        json.dumps(request("tools/call", {"name": "echo", "arguments": {"message": "ok"}}, 2)),
    ]
    out = io.StringIO()
    app.run(stdin=io.StringIO("\n".join(lines) + "\n"), stdout=out)
    responses = [json.loads(line) for line in out.getvalue().splitlines() if line.strip()]
    assert [r.get("id") for r in responses] == [1, None, 2]
    assert responses[1]["error"]["code"] == -32700
    assert responses[2]["result"]["content"][0]["text"] == "ok"
