from chromadb.errors import NotFoundError

from opsagent.rag import index


def search_docs(query: str) -> list[dict]:
    try:
        return index.search(query)
    except NotFoundError:
        raise RuntimeError(
            "The documentation index has not been built on this machine. "
            "Build it with: uv run python -m opsagent.rag.index"
        ) from None


SEARCH_DOCS_TOOL = {
    "name": "search_docs",
    "description": (
        "Semantic search in the local Linux documentation index. Returns the 5 most relevant "
        "chunks as a list of objects with id, text, metadata and distance. "
        "The index contains only: the man pages for systemctl and journalctl (each option and "
        "command is its own chunk) and the team's own runbooks for 'disk is full', 'high CPU', "
        "'nginx won't start' and 'a service crashes'. There is no documentation for nginx itself, databases or other "
        "programs, so do not expect hits for those. "
        "Each chunk's text starts with its heading path, e.g. 'systemctl > OPTIONS > --failed', "
        "and metadata.source tells where it comes from ('man:systemctl', 'runbook:disken-er-fuld.md'). "
        "distance is cosine distance: lower is more relevant. The top hit is not always the answer; "
        "read the text, and if no hit actually answers the question, say so instead of using it. "
        "Use the tool before you suggest a systemctl or journalctl command you are not sure about "
        "(flags, syntax, what an option does), and when a symptom matches a runbook, so you follow "
        "the team's procedure instead of guessing. "
        "The tool does not look at the server itself; use the other tools for live state. "
        "It is read-only. If it fails because the index is missing, tell the user how to build it "
        "instead of retrying."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": (
                    "What to look up, written in English as a short description of the task or "
                    "symptom, e.g. 'list units in failed state', 'show logs for one unit since "
                    "last boot' or 'disk is full'. The embedding model is English-only, so "
                    "translate Danish questions. Search for one thing at a time; for a question "
                    "that needs two options, call the tool once per option."
                ),
            },
        },
        "required": ["query"],
    },
}
