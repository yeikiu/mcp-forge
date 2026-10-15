"""The real thing: generate a project, launch it, and talk MCP to it."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from mcp_forge.client import StdioClient
from mcp_forge.doctor import run_checks
from mcp_forge.scaffold import available_templates, generate

SRC = str(Path(__file__).resolve().parent.parent / "src")


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    generate("demo-mcp", tmp_path, template="basic",
             description="Demo server", author="Tests")
    root = tmp_path / "demo-mcp"
    (root / "notes.txt").write_text("alpha\nbeta\ngamma\n", encoding="utf-8")
    return root


def child_env(root: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = SRC + os.pathsep + env.get("PYTHONPATH", "")
    env["MCP_ROOT"] = str(root)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def test_basic_template_is_available():
    assert "basic" in available_templates()


def test_generated_files(project: Path):
    names = sorted(p.relative_to(project).as_posix() for p in project.rglob("*") if p.is_file())
    assert names == [".gitignore", "README.md", "notes.txt", "pyproject.toml",
                     "server.py", "tests/test_server.py"]
    assert 'name = "demo-mcp"' in (project / "pyproject.toml").read_text(encoding="utf-8")
    assert "{{" not in (project / "server.py").read_text(encoding="utf-8")


def test_generated_server_speaks_mcp(project: Path):
    command = [sys.executable, str(project / "server.py")]
    with StdioClient(command, cwd=str(project), env=child_env(project)) as client:
        info = client.initialize()
        assert info["serverInfo"]["name"] == "demo-mcp"

        names = {t["name"] for t in client.list_tools()}
        assert {"now", "list_files", "read_text"} <= names

        listing = client.call_tool("list_files", {"directory": ".", "pattern": "*.txt"})
        assert listing["isError"] is False
        assert "notes.txt" in listing["content"][0]["text"]

        read = client.call_tool("read_text", {"path": "notes.txt", "max_lines": 2})
        text = read["content"][0]["text"]
        assert "alpha" in text and "gamma" not in text

        escape = client.call_tool("read_text", {"path": "../../../secrets.txt"})
        assert escape["isError"] is True

        bad = client.send_raw({"jsonrpc": "2.0", "id": 50, "method": "tools/call",
                               "params": {"name": "now", "arguments": {"timezone": "mars"}}})
        assert bad["error"]["code"] == -32602


def test_doctor_passes_on_the_generated_server(project: Path):
    command = [sys.executable, str(project / "server.py")]
    checks = run_checks(command, cwd=str(project), env=child_env(project))
    failures = [c for c in checks if c.status == "fail"]
    assert not failures, [f"{c.name}: {c.detail}" for c in failures]
    assert {c.name for c in checks} >= {"initialize", "tools/list", "unknown method",
                                        "malformed JSON", "stdout purity"}


def test_doctor_flags_a_broken_server(tmp_path: Path):
    broken = tmp_path / "broken.py"
    broken.write_text(
        "import json, sys\n"
        "print('hello, I pollute stdout')\n"
        "for line in sys.stdin:\n"
        "    msg = json.loads(line)\n"
        "    if msg.get('id') is not None:\n"
        "        print(json.dumps({'jsonrpc': '2.0', 'id': msg['id'], 'result': {}}),"
        " flush=True)\n",
        encoding="utf-8",
    )
    checks = run_checks([sys.executable, str(broken)], timeout=5.0)
    assert any(c.status == "fail" for c in checks)
