"""Fælles fixtures til alle tests (værktøjer og RAG)."""
import subprocess

import pytest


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
