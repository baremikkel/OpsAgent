from .disk import CHECK_DISK_TOOL, check_disk
from .logs import READ_LOG_TOOL, read_log
from .processes import TOP_PROCESSES_TOOL, top_processes
from .search import SEARCH_DOCS_TOOL, search_docs
from .services import SERVICE_STATUS_TOOL, service_status

TOOL_SCHEMAS = [CHECK_DISK_TOOL, TOP_PROCESSES_TOOL, READ_LOG_TOOL, SERVICE_STATUS_TOOL, SEARCH_DOCS_TOOL]
TOOL_FUNCTIONS = {
    "check_disk": check_disk,
    "top_processes": top_processes,
    "read_log": read_log,
    "service_status": service_status,
    "search_docs": search_docs,
}