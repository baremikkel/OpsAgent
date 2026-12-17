"""MCP-serveren: kontrakten over for klienten (navne, typer, beskrivelser) og adgangen til runbooks."""
import json

import anyio
import pytest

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


# --- Prompt -----------------------------------------------------------------

def test_diagnose_prompt_names_service_and_forbids_changes():
    prompt = mcp_server.diagnose_service("nginx")
    assert "`nginx`" in prompt
    assert "Du må kun læse" in prompt
