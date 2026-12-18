"""MCP-serveren: kontrakten over for klienten (navne, typer, beskrivelser) og adgangen til runbooks."""
import json
import subprocess

import anyio
import pytest
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError

from opsagent import mcp_server, tools


@pytest.fixture(scope="module")
def listed():
    """Værktøjerne, som en MCP-klient ser dem."""
    return {tool.name: tool for tool in anyio.run(mcp_server.mcp.list_tools)}


def read_resource(uri):
    async def read():
        return "".join(part.content for part in await mcp_server.mcp.read_resource(uri))
    return anyio.run(read)


# --- Værktøjer --------------------------------------------------------------

def test_same_tools_as_the_agent(listed):
    assert set(listed) == set(tools.TOOL_FUNCTIONS)


@pytest.mark.parametrize("schema", tools.TOOL_SCHEMAS, ids=lambda s: s["name"])
def test_contract_matches_agent_schema(schema, listed):
    tool = listed[schema["name"]]
    assert tool.description == schema["description"]

    expected = {name: prop["type"] for name, prop in schema["input_schema"]["properties"].items()}
    actual = {name: prop["type"] for name, prop in tool.input_schema.get("properties", {}).items()}
    assert actual == expected
    assert tool.input_schema.get("required", []) == schema["input_schema"].get("required", [])


def test_tool_call_is_audited(audit_log, fake_run):
    fake_run.respond(stdout="en linje\n")
    service = tools.READ_LOG_TOOL["input_schema"]["properties"]["service"]["enum"][0]

    result = anyio.run(mcp_server.mcp.call_tool, "read_log", {"service": service})

    assert "<log_data>" in result.content[0].text
    [line] = audit_log.read_text(encoding="utf-8").splitlines()
    assert json.loads(line)["arguments"] == {"service": service, "lines": 100}


def test_rejected_service_reaches_client_with_message():
    # Uden ToolError ville klienten kun få "Error executing tool read_log", og modellen kunne
    # ikke se, hvilke services den må bruge.
    with pytest.raises(ToolError) as excinfo:
        anyio.run(mcp_server.mcp.call_tool, "read_log", {"service": "evil"})

    assert not isinstance(excinfo.value, UnexpectedToolError)
    assert "not allowed" in str(excinfo.value)
    assert tools.READ_LOG_TOOL["input_schema"]["properties"]["service"]["enum"][0] in str(excinfo.value)


def test_timeout_reaches_client_with_message(fake_run):
    fake_run.exception = subprocess.TimeoutExpired(cmd="journalctl", timeout=1)
    service = tools.READ_LOG_TOOL["input_schema"]["properties"]["service"]["enum"][0]

    with pytest.raises(ToolError, match="did not respond") as excinfo:
        anyio.run(mcp_server.mcp.call_tool, "read_log", {"service": service})

    assert not isinstance(excinfo.value, UnexpectedToolError)


def test_unexpected_crash_is_hidden_from_client(monkeypatch):
    # En bug i vores egen kode må ikke sende interne detaljer til klienten.
    def crash():
        raise KeyError("intern detalje")

    monkeypatch.setattr(tools, "check_disk", crash)

    with pytest.raises(UnexpectedToolError) as excinfo:
        anyio.run(mcp_server.mcp.call_tool, "check_disk", {})

    assert "intern detalje" not in str(excinfo.value)


def test_rejected_call_is_audited(audit_log):
    with pytest.raises(ToolError):
        anyio.run(mcp_server.mcp.call_tool, "read_log", {"service": "evil"})

    [line] = audit_log.read_text(encoding="utf-8").splitlines()
    entry = json.loads(line)
    assert entry["tool"] == "read_log"
    assert entry["status"] == "error"


# --- Runbooks ---------------------------------------------------------------

def test_index_lists_readable_runbooks():
    runbooks = json.loads(read_resource("runbooks://index"))
    assert runbooks
    for runbook in runbooks:
        assert read_resource(runbook["uri"]).startswith(f"# {runbook['title']}")


@pytest.mark.parametrize("name", ["../pyproject", "..%2Fpyproject", "../.env", "/etc/passwd", "disken-er-fuld.md", ""])
def test_unknown_runbook_is_rejected(name):
    with pytest.raises(ValueError, match="Unknown runbook"):
        mcp_server.run_book(name)


def test_rejected_runbook_is_audited(audit_log):
    with pytest.raises(ValueError):
        mcp_server.run_book("../pyproject")

    [line] = audit_log.read_text(encoding="utf-8").splitlines()
    entry = json.loads(line)
    assert entry["tool"] == "run_book"
    assert entry["status"] == "error"
    assert entry["arguments"] == {"runbook": "../pyproject"}


# --- Prompt -----------------------------------------------------------------

def test_diagnose_prompt_names_service_and_forbids_changes():
    prompt = mcp_server.diagnose_service("nginx")
    assert "`nginx`" in prompt
    assert "Du må kun læse" in prompt
