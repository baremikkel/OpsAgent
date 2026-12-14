from .disk import check_disk, CHECK_DISK_TOOL
from .processes import top_processes, TOP_PROCESSES_TOOL
from .logs import read_log, READ_LOG_TOOL
from .services import service_status, SERVICE_STATUS_TOOL
from .search import search_docs, SEARCH_DOCS_TOOL

TOOL_SCHEMAS = [CHECK_DISK_TOOL, TOP_PROCESSES_TOOL, READ_LOG_TOOL, SERVICE_STATUS_TOOL, SEARCH_DOCS_TOOL]
TOOL_FUNCTIONS = {
    "check_disk": check_disk,
    "top_processes": top_processes,
    "read_log": read_log,
    "service_status": service_status,
    "search_docs": search_docs,
}