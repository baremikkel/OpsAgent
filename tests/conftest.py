"""Fælles fixtures til alle tests (værktøjer og RAG)."""
import subprocess

import chromadb
import pytest
from chromadb.errors import NotFoundError

from opsagent import audit
from opsagent.rag import index
from opsagent.rag.chunking import Chunk


@pytest.fixture(autouse=True)
def audit_log(tmp_path, monkeypatch):
    """Skriv audit-loggen til en midlertidig fil, så ingen test rører den rigtige."""
    path = tmp_path / "logs" / "audit.log"
    monkeypatch.setattr(audit, "load_path", lambda name: path)
    return path


class FakeRun:
    """Står i stedet for subprocess.run. Gemmer kaldene og returnerer et svar, testen har valgt."""

    def __init__(self):
        self.calls = []
        self.result = subprocess.CompletedProcess([], 0, "", "")
        self.exception = None

    def respond(self, returncode=0, stdout="", stderr=""):
        self.result = subprocess.CompletedProcess([], returncode, stdout, stderr)

    def __call__(self, args, **kwargs):
        self.calls.append((args, kwargs))
        if self.exception:
            raise self.exception
        return self.result


@pytest.fixture
def fake_run(monkeypatch):
    """Erstat subprocess.run, så ingen rigtig kommando køres.

    Sæt svaret med fake_run.respond(...) eller fake_run.exception = ...,
    og læs argumenterne bagefter i fake_run.calls.
    """
    fake = FakeRun()
    monkeypatch.setattr(subprocess, "run", fake)
    return fake


# --- ChromaDB --------------------------------------------------------------

def _drop_collection(client: chromadb.ClientAPI) -> None:
    try:
        client.delete_collection(name=index.COLLECTION_NAME)
    except NotFoundError:
        pass


@pytest.fixture
def client():
    """En EphemeralClient uden opsagent-docs fra andre tests.

    EphemeralClients i samme proces deler data, så collectionen slettes både før testen
    (i tilfælde af rester) og efter (så næste test starter rent).
    """
    client = chromadb.EphemeralClient()
    _drop_collection(client)
    yield client
    _drop_collection(client)


def make_chunk(n: int, source: str, path: str, body: str) -> Chunk:
    """En Chunk i samme form som chunk_blocks laver: overskriftsstien står forrest i teksten."""
    return Chunk(
        id=f"{source}#{n}",
        text=f"{source.split(':', 1)[-1]} > {path}\n{body}",
        metadata={"source": source, "path": path, "part": 0, "parts": 1},
    )


@pytest.fixture
def chunks() -> list[Chunk]:
    """Fire chunks om tydeligt forskellige emner, så det er entydigt, hvad en søgning bør finde.

    Rækkefølge: [0] failed units, [1] journal-logs, [2] disk fuld, [3] nginx.
    """
    return [
        make_chunk(0, "man:systemctl", "OPTIONS > --failed",
                   "List units in failed state. This is equivalent to --state=failed."),
        make_chunk(0, "man:journalctl", "OPTIONS > -u, --unit=UNIT",
                   "Show messages for the specified systemd unit, such as a service."),
        make_chunk(0, "runbook:disken-er-fuld.md", "Undersøg",
                   "Run df -h to see which filesystem is full, then du -sh to find large directories."),
        make_chunk(0, "runbook:nginx-starter-ikke.md", "Undersøg",
                   "Check the nginx configuration with nginx -t and read the error log."),
    ]
