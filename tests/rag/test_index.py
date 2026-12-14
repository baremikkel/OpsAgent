"""Tests for rag/index.py: build_index og search.

Skelet: hver test har et navn og en docstring med det, der skal testes. Udfyld selv kroppen,
og fjern pytest.skip.

Ting, der er tjekket mod chromadb 1.5.9 (2026-12-14):
- Alle chromadb.EphemeralClient() i samme proces DELER data. En collection, der er oprettet i
  én test, kan altså ses i den næste. Lav en fixture, der giver en ren klient, f.eks. ved at
  slette COLLECTION_NAME før (og/eller efter) hver test, eller med Settings(allow_reset=True)
  og client.reset().
- collection.add med tomme lister kaster ValueError ("Non-empty lists are required ...").
- Første embedding henter MiniLM (~80 MB) til ~/.cache/chroma. Den ligger der nu, så testene
  kører offline, men de er langsommere end resten. Overvej en markør som @pytest.mark.slow.

Byg chunks med Chunk(...) direkte (eller chunk_blocks), ikke med load_chunks(). Testene skal ikke
afhænge af, hvilke man-sider der findes på maskinen.
"""
import chromadb
import pytest
from chromadb.errors import NotFoundError

from opsagent.rag import index
from opsagent.rag.chunking import Chunk


# --- Fixtures --------------------------------------------------------------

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


# --- build_index -----------------------------------------------------------
# Alle tests giver client med. Uden den bruger build_index get_client() og overskriver chroma/.

def test_build_index_tom_klient(chunks, client):
    """build_index på en klient uden collection går ikke ned, og count() == len(chunks)."""
    collection = index.build_index(chunks, client)
    assert collection.count() == len(chunks)


def test_build_index_to_gange_giver_samme_antal(chunks, client):
    """To kald i træk: count() er det samme begge gange (der genopbygges, der lægges ikke oveni)."""
    collection = index.build_index(chunks, client)
    assert collection.count() == len(chunks)
    collection1 = index.build_index(chunks, client)
    assert collection1.count() == len(chunks)


def test_build_index_fjerner_gamle_chunks(chunks, client):
    """Byg med alle chunks og derefter kun med de første to: de to sidste id'er er væk."""
    index.build_index(chunks, client)
    collection = index.build_index(chunks[:2], client)

    removed_ids = [chunk.id for chunk in chunks[2:]]
    assert collection.get(ids=removed_ids)["ids"] == []
    assert collection.count() == 2


def test_build_index_bruger_cosine(chunks, client):
    """Collectionen er oprettet med DISTANCE ("cosine"). Se collection.configuration."""
    collection = index.build_index(chunks, client)
    assert collection.configuration["hnsw"]["space"] == index.DISTANCE


def test_build_index_gemmer_tekst_og_metadata(chunks, client):
    """collection.get(ids=[et id]) returnerer samme text og metadata som den Chunk, der blev givet."""
    collection = index.build_index(chunks, client)
    stored = collection.get(ids=[chunks[0].id])

    assert stored["documents"] == [chunks[0].text]
    assert stored["metadatas"] == [chunks[0].metadata]


def test_build_index_tom_liste(client):
    """chunks=[] giver i dag en ValueError fra Chroma (add kræver ikke-tomme lister).

    Testen låser den nuværende adfærd fast. Hvis du hellere vil have en tom collection,
    så ret build_index og testen sammen.
    """
    with pytest.raises(ValueError):
        index.build_index([], client)


# --- search ----------------------------------------------------------------

@pytest.fixture
def built(chunks, client):
    """Et indeks bygget af chunks-fixturen. Giver chunks tilbage, så testene kan sammenligne."""
    index.build_index(chunks, client)
    return chunks


@pytest.mark.parametrize("query,expected", [
    pytest.param("list failed units", 0, id="failed units"),
    pytest.param("show the logs for a service", 1, id="journal"),
    pytest.param("the filesystem is full", 2, id="disk fuld"),
    pytest.param("nginx config error", 3, id="nginx"),
])
def test_search_finder_det_rigtige_emne(built, client, query, expected):
    """En query om ét emne har den tilsvarende chunk som første hit."""
    hits = index.search(query, n_results=1, client=client)
    assert hits[0]["id"] == built[expected].id


def test_search_hit_format(built, client):
    """Hvert hit er en dict med præcis nøglerne id, text, metadata og distance."""
    hits = index.search("failed units", client=client)

    assert hits
    for hit in hits:
        assert set(hit) == {"id", "text", "metadata", "distance"}
        assert isinstance(hit["distance"], float)


def test_search_hit_matcher_chunk(built, client):
    """text og metadata i et hit er dem, der blev gemt for det id."""
    by_id = {chunk.id: chunk for chunk in built}

    for hit in index.search("disk", n_results=len(built), client=client):
        assert hit["text"] == by_id[hit["id"]].text
        assert hit["metadata"] == by_id[hit["id"]].metadata


def test_search_sorteret_efter_afstand(built, client):
    """Afstandene er stigende: mest relevante først."""
    distances = [hit["distance"] for hit in index.search("nginx", n_results=len(built), client=client)]
    assert distances == sorted(distances)


@pytest.mark.parametrize("n_results,expected", [
    pytest.param(1, 1, id="et"),
    pytest.param(2, 2, id="to"),
    pytest.param(100, 4, id="flere end der findes"),
])
def test_search_respekterer_n_results(built, client, n_results, expected):
    """n_results styrer antallet. Er der færre chunks end n_results, fås dem alle (ingen fejl)."""
    assert len(index.search("units", n_results=n_results, client=client)) == expected


def test_search_uden_collection(client):
    """search, før build_index er kørt, kaster Chromas NotFoundError.

    Når search bliver et værktøj i P11, kan det være bedre med en fejl, der siger,
    at indekset skal bygges. Ret i så fald testen med.
    """
    with pytest.raises(NotFoundError):
        index.search("failed units", client=client)
