"""Audit-loggen: hvert værktøjskald skal kunne ses bagefter, også de afviste."""
import json
import stat
from types import SimpleNamespace

import pytest

from opsagent import agent, audit, tools


def entries(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@audit.audited
def fake_tool(service, lines=100):
    if service == "forbudt":
        raise ValueError("ikke tilladt")
    return f"{service}:{lines}"


def test_successful_call_is_logged(audit_log):
    assert fake_tool("nginx", lines=5) == "nginx:5"

    [entry] = entries(audit_log)
    assert entry["tool"] == "fake_tool"
    assert entry["arguments"] == {"service": "nginx", "lines": 5}
    assert entry["status"] == "ok"
    assert entry["time"].endswith("+00:00")
    assert "nginx:5" not in audit_log.read_text(encoding="utf-8"), "svaret må ikke logges"


def test_positional_and_keyword_calls_look_the_same(audit_log):
    fake_tool("nginx", 5)
    fake_tool(service="nginx", lines=5)
    first, second = entries(audit_log)
    assert first["arguments"] == second["arguments"]


def test_rejected_call_is_logged_and_still_raises(audit_log):
    with pytest.raises(ValueError, match="ikke tilladt"):
        fake_tool("forbudt")
    [entry] = entries(audit_log)
    assert entry["status"] == "error"
    assert entry["error"] == "ValueError: ikke tilladt"


def test_call_with_wrong_arguments_is_logged(audit_log):
    with pytest.raises(TypeError):
        fake_tool(findes_ikke=1)
    [entry] = entries(audit_log)
    assert entry["status"] == "error"
    assert entry["arguments"]["kwargs"] == {"findes_ikke": 1}


def test_argument_cannot_forge_a_log_line(audit_log):
    fake_tool('nginx\n{"tool": "falsk"}')
    assert len(entries(audit_log)) == 1


def test_file_is_only_readable_by_owner(audit_log):
    fake_tool("nginx")
    assert stat.S_IMODE(audit_log.stat().st_mode) == 0o600


def test_tool_still_works_when_log_cannot_be_written(audit_log, capsys):
    audit_log.parent.write_text("en fil, hvor mappen skulle være")
    assert fake_tool("nginx") == "nginx:100"
    captured = capsys.readouterr()
    assert "audit-loggen" in captured.err
    assert captured.out == "", "stdout er MCP-protokollen over stdio"


@pytest.mark.parametrize("name", sorted(tools.TOOL_FUNCTIONS))
def test_agent_and_mcp_share_the_audited_function(name):
    function = tools.TOOL_FUNCTIONS[name]
    assert getattr(tools, name) is function
    assert hasattr(function, "__wrapped__"), f"{name} er ikke pakket ind i audited"


def test_agent_logs_service_outside_allowlist(audit_log):
    block = SimpleNamespace(type="tool_use", id="1", name="read_log", input={"service": "ikke-tilladt"})
    [result] = agent.run_tools(SimpleNamespace(content=[block]))
    assert result["is_error"] is True
    [entry] = entries(audit_log)
    assert (entry["tool"], entry["status"]) == ("read_log", "error")


def test_agent_logs_unknown_tool(audit_log):
    block = SimpleNamespace(type="tool_use", id="1", name="delete_logs", input={"path": "/var/log"})
    agent.run_tools(SimpleNamespace(content=[block]))
    [entry] = entries(audit_log)
    assert entry["tool"] == "delete_logs"
    assert entry["arguments"] == {"path": "/var/log"}
    assert entry["status"] == "error"
