"""Audit-log: én JSON-linje per værktøjskald, også de kald, der afvises eller fejler."""
import functools
import inspect
import json
import os
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from opsagent.config import load_path

MAX_ERROR_CHARS = 500


def write_entry(tool: str, arguments: dict[str, Any], error: Exception | None = None, duration_ms: int = 0) -> None:
    """Append one tool call to the audit log.

    Værktøjets svar logges ikke: det kan indeholde følsomme loglinjer og fylder meget.
    """
    entry = {
        "time": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "tool": tool,
        "arguments": arguments,
        "status": "ok" if error is None else "error",
        "duration_ms": duration_ms,
    }
    if error is not None:
        entry["error"] = f"{type(error).__name__}: {error}"[:MAX_ERROR_CHARS]

    # json.dumps escaper linjeskift, så et argument ikke kan forfalske en ekstra linje i loggen.
    line = json.dumps(entry, ensure_ascii=False, default=str) + "\n"
    path = load_path("audit_log")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # 0o600: argumenterne vedkommer kun den bruger, der kører agenten.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as file:
            file.write(line)
    except OSError as e:
        # Værktøjerne skal også virke, når disken er fuld, for det er netop en fejl, agenten skal finde.
        # stderr, fordi stdout er selve protokollen, når MCP-serveren kører over stdio.
        print(f"ADVARSEL: kunne ikke skrive til audit-loggen: {e}", file=sys.stderr)


def audited(func: Callable) -> Callable:
    """Wrap a tool function so that every call is written to the audit log."""
    signature = inspect.signature(func)

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            # Agenten kalder med navne og MCP-serveren uden. I loggen skal de se ens ud.
            arguments = dict(signature.bind(*args, **kwargs).arguments)
        except TypeError:
            arguments = {"args": args, "kwargs": kwargs}

        start = time.perf_counter()
        error = None
        try:
            return func(*args, **kwargs)
        except Exception as e:
            error = e
            raise
        finally:
            write_entry(func.__name__, arguments, error, round((time.perf_counter() - start) * 1000))

    return wrapper
