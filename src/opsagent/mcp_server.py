from typing import Annotated, Any

from mcp.server import MCPServer
from pydantic import Field

from opsagent import tools

mcp = MCPServer("OpsAgent")

def get_desc(tool: dict[str, Any], parameter: str):
    return tool["input_schema"]["properties"][parameter]["description"]

@mcp.tool(title="Disk storage tool", description=tools.CHECK_DISK_TOOL["description"])
def check_disk() -> list[dict]:
    return tools.check_disk()

@mcp.tool(title="Service log tool", description=tools.READ_LOG_TOOL["description"])
def read_log(service: Annotated[str, Field(description=get_desc(tools.READ_LOG_TOOL, "service"))],
            lines: Annotated[int, Field(description=get_desc(tools.READ_LOG_TOOL, "lines"))] = 100) -> str:
    return tools.read_log(service, lines)
    

@mcp.tool(title="Top CPU resources demanding process tool", description=tools.TOP_PROCESSES_TOOL["description"])
def top_processes(n: Annotated[int, Field(description=get_desc(tools.TOP_PROCESSES_TOOL, "n"))] = 10) -> list[dict]:
    return tools.top_processes(n)

@mcp.tool(title="Linux documentation index search tool", description=tools.SEARCH_DOCS_TOOL["description"])
def search_docs(query: Annotated[str, Field(description=get_desc(tools.SEARCH_DOCS_TOOL, "query"))]) -> list[dict]:
    return tools.search_docs(query)

@mcp.tool(title="Service status tool", description=tools.SERVICE_STATUS_TOOL["description"])
def service_status(name: Annotated[str, Field(description=get_desc(tools.SERVICE_STATUS_TOOL, "name"))]) -> dict[str, str]:
    return tools.service_status(name)

if __name__ == "__main__":
    mcp.run()