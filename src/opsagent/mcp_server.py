import argparse
import functools
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from opsagent import tools
from opsagent.audit import audited
from opsagent.config import load_path
from opsagent.rag.ingest import RUNBOOK_PATTERN

mcp = MCPServer("OpsAgent")

def get_desc(tool: dict[str, Any], parameter: str):
    return tool["input_schema"]["properties"][parameter]["description"]


# Fejl, værktøjerne selv rejser med en besked til modellen (ukendt service, timeout, systemctl fejlede).
ANTICIPATED_ERRORS = (ValueError, TimeoutError, RuntimeError)


def client_errors(func: Callable) -> Callable:
    """Send forventede fejl videre til klienten som ToolError.

    Alle andre exceptions behandler SDK'et som et crash: Modellen ser kun
    "Error executing tool <navn>" og ikke vores besked med f.eks. de tilladte services.
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except ANTICIPATED_ERRORS as e:
            raise ToolError(str(e)) from e

    return wrapper

@mcp.tool(title="Disk storage tool", description=tools.CHECK_DISK_TOOL["description"])
@client_errors
def check_disk() -> list[dict]:
    return tools.check_disk()

@mcp.tool(title="Service log tool", description=tools.READ_LOG_TOOL["description"])
@client_errors
def read_log(service: Annotated[str, Field(description=get_desc(tools.READ_LOG_TOOL, "service"))],
            lines: Annotated[int, Field(description=get_desc(tools.READ_LOG_TOOL, "lines"))] = 100) -> str:
    return tools.read_log(service, lines)

@mcp.tool(title="Top CPU resources demanding process tool", description=tools.TOP_PROCESSES_TOOL["description"])
@client_errors
def top_processes(n: Annotated[int, Field(description=get_desc(tools.TOP_PROCESSES_TOOL, "n"))] = 10) -> list[dict]:
    return tools.top_processes(n)

@mcp.tool(title="Linux documentation index search tool", description=tools.SEARCH_DOCS_TOOL["description"])
@client_errors
def search_docs(query: Annotated[str, Field(description=get_desc(tools.SEARCH_DOCS_TOOL, "query"))]) -> list[dict]:
    return tools.search_docs(query)

@mcp.tool(title="Service status tool", description=tools.SERVICE_STATUS_TOOL["description"])
@client_errors
def service_status(name: Annotated[str, Field(description=get_desc(tools.SERVICE_STATUS_TOOL, "name"))]) -> dict[str, str]:
    return tools.service_status(name)



def available_runbooks() -> dict[str, Path]:
    """Runbooks, der må læses, som {navn uden .md: sti}. Bruges også som tilladelsesliste."""
    runbook_dir = load_path("runbooks")
    return {path.stem: path for path in sorted(runbook_dir.glob(RUNBOOK_PATTERN))}


def runbook_title(path: Path) -> str:
    """Titlen fra den første linje i runbooken, f.eks. '# Disken er fuld' -> 'Disken er fuld'."""
    with path.open(encoding="utf-8") as f:
        return f.readline().removeprefix("#").strip()


@mcp.resource(
    "runbooks://index",
    title="Runbook index",
    description="List of available runbooks with their URI and title.",
    mime_type="application/json",
)
def get_index() -> list[dict[str, str]]:
    return [
        {"uri": f"runbooks://{name}", "title": runbook_title(path)}
        for name, path in available_runbooks().items()
    ]

@mcp.resource(
    "runbooks://{runbook}",
    title="Runbook",
    description="One runbook as Markdown. See runbooks://index for valid names.",
    mime_type="text/markdown",
)
@audited
def run_book(runbook: str) -> str:
    runbooks = available_runbooks()
    # Navnet kommer fra klienten, så det bruges kun til at slå op i listen over kendte runbooks og
    # aldrig til at bygge en sti. Ellers kunne "../pyproject" læse filer uden for mappen.
    if runbook not in runbooks:
        raise ValueError(f"Unknown runbook: {runbook!r}. See runbooks://index.")
    return runbooks[runbook].read_text(encoding="utf-8")


@mcp.prompt(
    name="diagnose_service",
    title="Diagnose a service",
    description="Fejlsøg en systemd-service trin for trin: status, log, dokumentation og runbook.",
)
def diagnose_service(
    name: Annotated[str, Field(description=get_desc(tools.SERVICE_STATUS_TOOL, "name"))],
) -> str:
    return f"""Servicen `{name}` virker ikke. Find ud af hvorfor.

Gør det i denne rækkefølge:
1. Hent tilstanden med `service_status` for `{name}`.
2. Læs de seneste loglinjer med `read_log` for `{name}`.
3. Søg i dokumentationen med `search_docs`. Søg på det symptom, du fandt i loggen, \
skrevet kort på engelsk (f.eks. "address already in use"), og ikke på servicenavnet.
4. Se i `runbooks://index`, om der findes en runbook, der passer, og læs den.

Regler:
- Du må kun læse. Genstart, stop eller ændr ingenting, og kør ingen kommandoer.
- Skeln mellem det, værktøjerne viser, og det, du gætter på.
- Løsningen udføres af et menneske. Du foreslår kun.

Svar i dette format:
- **Symptom:** hvad der er galt, set fra brugeren.
- **Årsag:** den sandsynlige årsag med belæg (citér status eller loglinjer).
- **Forslag:** konkrete trin, som et menneske kan udføre, og hvordan de bekræfter, at det virker.
"""

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    mcp.run(transport=args.transport, host=args.host)