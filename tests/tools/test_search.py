"""Tests for tools/search.py: search_docs og SEARCH_DOCS_TOOL.

index.get_client patches til client-fixturen (en EphemeralClient), så testene aldrig
rører det rigtige indeks i chroma/.
"""
import pytest

from opsagent.rag import index
from opsagent.tools.search import SEARCH_DOCS_TOOL, search_docs


@pytest.fixture
def use_test_client(monkeypatch, client):
    """search_docs kalder index.search uden client, så get_client skal pege på testklienten."""
    monkeypatch.setattr(index, "get_client", lambda: client)
    return client


@pytest.fixture
def built(use_test_client, chunks):
    """Et indeks bygget af chunks-fixturen i testklienten."""
    index.build_index(chunks, use_test_client)
    return chunks


def test_search_docs_returnerer_hits(built):
    """Med et bygget indeks får man en liste af hits med det rigtige emne øverst."""
    hits = search_docs("list failed units")

    assert hits
    assert hits[0]["id"] == built[0].id
    assert set(hits[0]) == {"id", "text", "metadata", "distance"}


def test_search_docs_uden_indeks(use_test_client):
    """Uden indeks kaster search_docs RuntimeError med kommandoen, der bygger det."""
    with pytest.raises(RuntimeError, match="python -m opsagent.rag.index"):
        search_docs("list failed units")


def test_search_docs_skjuler_chroma_fejlen(use_test_client):
    """Chromas NotFoundError (med et UUID, modellen ikke kan bruge) kædes ikke med (from None)."""
    with pytest.raises(RuntimeError) as exc_info:
        search_docs("list failed units")

    assert exc_info.value.__cause__ is None
    assert exc_info.value.__suppress_context__ is True


def test_schema_navn_passer_til_funktionen():
    assert SEARCH_DOCS_TOOL["name"] == search_docs.__name__


def test_schema_beskrivelse_er_en_streng():
    """Regressionstest: description var en tom dict, og så afviser API'et hele kaldet."""
    assert isinstance(SEARCH_DOCS_TOOL["description"], str)
    assert SEARCH_DOCS_TOOL["description"].strip()


def test_schema_kraever_query():
    schema = SEARCH_DOCS_TOOL["input_schema"]

    assert schema["required"] == ["query"]
    assert schema["properties"]["query"]["type"] == "string"
