"""Tests for rag/hybrid.py.

Skelet: hver test har et navn og en docstring med det, der skal testes. Udfyld selv kroppen,
og fjern pytest.skip. Fixtures (client, chunks) ligger i tests/conftest.py.

tokenize og reciprocal_rank_fusion er rene funktioner: test dem med håndlavede data.
bm25_search og hybrid_search skal have et bygget indeks: index.build_index(chunks, client).
"""
import pytest

from opsagent.rag import index
from opsagent.rag.hybrid import (
    bm25_search,
    hybrid_search,
    reciprocal_rank_fusion,
    tokenize,
)

# --- tokenize --------------------------------------------------------------

@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("List Units", ["list", "units"], id="ord-goeres-smaa"),
        pytest.param("-N", ["-N"], id="flag-bevarer-store-bogstaver"),
        pytest.param("--Lines", ["--Lines"], id="langt-flag-bevarer-store-bogstaver"),
        pytest.param("Status=203/EXEC", ["status", "203", "exec"], id="ord-efter-lig-med-goeres-smaa"),
        pytest.param("-n, --lines=", ["-n", "--lines"], id="komma-og-lig-med-haenger-ikke-fast"),
        pytest.param("--vacuum-time", ["--vacuum-time"], id="langt-flag-med-indre-bindestreg"),
        pytest.param("systemctl is-enabled nginx", ["systemctl", "is-enabled", "nginx"], id="underkommando-er-ikke-flag"),
        pytest.param("--since=-2h", ["--since", "2h"], id="minus-tal-er-ikke-flag"),
        pytest.param("status=203/EXEC", ["status", "203", "exec"], id="exit-kode-bevares"),
        pytest.param("see below -- or not", ["see", "below", "or", "not"], id="loes-dobbelt-bindestreg"),
        pytest.param("foo- bar", ["foo", "bar"], id="ingen-haengende-bindestreg"),
        pytest.param("der er ingen plads på disken", ["der", "er", "ingen", "plads", "på", "disken"], id="dansk-aeoeaa"),
        pytest.param("", [], id="tom-tekst"),
    ],
)
def test_tokenize(text, expected):
    assert tokenize(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("[--user]", ["--user"], id="klammer"),
        pytest.param("`-n`", ["-n"], id="backticks"),
        pytest.param('"-n"', ["-n"], id="citationstegn"),
        pytest.param("--lines=-n", ["--lines", "-n"], id="efter-lig-med"),
    ],
)
def test_tokenize_flag_i_tegnsaetning(text, expected):
    """Flag omgivet af tegnsætning beholder bindestregen (fejlen med (?<!\\S))."""
    assert tokenize(text) == expected


def test_tokenize_query_og_manside_deler_flag():
    """Hele grunden til BM25 her: query'en og man-siden giver samme token for -n."""
    manside = tokenize("-n, --lines=")
    query = tokenize("what does journalctl -n do")
    assert "-n" in set(manside) & set(query)


def test_tokenize_skelner_n_og_stort_n():
    """-n (--lines) og -N (--fields) er forskellige flag i journalctl og må ikke matche."""
    assert "-n" not in tokenize("-N, --fields")


# --- reciprocal_rank_fusion ------------------------------------------------

def hits(*ids: str) -> list[dict]:
    """En rangeret liste af minimale hits: hits("a", "b") giver [{"id": "a"}, {"id": "b"}]."""
    return [{"id": chunk_id} for chunk_id in ids]


def test_rrf_regneeksempel():
    """Eksemplet fra noten: [a, b, c] og [b, d, a] giver b, a, d, c."""
    result = reciprocal_rank_fusion([hits("a", "b", "c"), hits("b", "d", "a")])
    assert [hit["id"] for hit in result] == ["b", "a", "d", "c"]


def test_rrf_hit_i_begge_lister_vinder():
    """Et id, der står som nr. 2 i begge lister, slår et, der kun står som nr. 1 i den ene."""
    result = reciprocal_rank_fusion([hits("kun-vektor", "begge"), hits("kun-bm25", "begge")])
    assert result[0]["id"] == "begge"


def test_rrf_ingen_dubletter():
    """Et id, der findes i begge lister, optræder kun én gang i resultatet."""
    result = reciprocal_rank_fusion([hits("a", "b"), hits("b", "a")])
    ids = [hit["id"] for hit in result]
    assert sorted(ids) == ["a", "b"]


def test_rrf_score_formel():
    """Med k=60: nr. 1 i begge lister giver rrf_score == 2 / 61."""
    result = reciprocal_rank_fusion([hits("a"), hits("a")], k=60)
    assert result[0]["rrf_score"] == pytest.approx(2 / 61)


def test_rrf_tom_liste():
    """En tom liste ved siden af en ikke-tom giver bare den ikke-tomme i samme rækkefølge."""
    result = reciprocal_rank_fusion([[], hits("a", "b", "c")])
    assert [hit["id"] for hit in result] == ["a", "b", "c"]


def test_rrf_ingen_lister():
    """Ingen lister giver en tom liste og går ikke ned."""
    assert reciprocal_rank_fusion([]) == []


def test_rrf_beholder_hit_fra_foerste_liste():
    """Står et id i begge lister, beholdes felterne fra den første (vektor-hittet med distance)."""
    vektor = [{"id": "a", "distance": 0.3}]
    bm25 = [{"id": "a", "score": 7.2}]
    result = reciprocal_rank_fusion([vektor, bm25])
    assert result[0]["distance"] == 0.3
    assert "score" not in result[0]


def test_rrf_aendrer_ikke_input():
    """rrf_score tilføjes på en kopi, så kalderens hits er uændrede."""
    vektor = hits("a", "b")
    reciprocal_rank_fusion([vektor, hits("b")])
    assert all("rrf_score" not in hit for hit in vektor)


# --- bm25_search og hybrid_search ------------------------------------------

def test_bm25_finder_praecist_flag(client, chunks):
    """En query med "--failed" har systemctl-chunken med --failed som første hit."""
    index.build_index(chunks, client)
    result = bm25_search("--failed", n_results=3, client=client)
    assert result[0]["metadata"]["path"] == "OPTIONS > --failed"


def test_bm25_hit_format(client, chunks):
    """Hvert hit har id, text, metadata og score, og n_results overholdes."""
    index.build_index(chunks, client)
    result = bm25_search("units service nginx", n_results=2, client=client)
    assert len(result) == 2
    for hit in result:
        assert set(hit) == {"id", "text", "metadata", "score"}
        assert isinstance(hit["score"], float)


def test_bm25_sorteret_faldende(client, chunks):
    """Scorerne falder ned gennem listen. Fanger fejl, hvor positioner forveksles med scores."""
    index.build_index(chunks, client)
    scores = [hit["score"] for hit in bm25_search("units service nginx", client=client)]
    assert scores == sorted(scores, reverse=True)


def test_bm25_springer_score_nul_over(client, chunks):
    """Chunks uden fælles tokens med query'en kommer ikke med."""
    index.build_index(chunks, client)
    assert bm25_search("?!", client=client) == []
    assert all(hit["score"] > 0 for hit in bm25_search("nginx", client=client))


def test_hybrid_hit_format(client, chunks):
    """Hits har samme nøgler som index.search plus rrf_score.

    Beslutning: vektorlisten står først i RRF, så hits fra vektorsøgningen beholder distance.
    Med fire chunks og 20 kandidater kommer alle fra vektorsøgningen.
    """
    index.build_index(chunks, client)
    result = hybrid_search("failed units", n_results=3, client=client)
    for hit in result:
        assert {"id", "text", "metadata", "distance", "rrf_score"} <= set(hit)


def test_hybrid_respekterer_n_results(client, chunks):
    """n_results=2 giver 2 hits, selvom hver søgning bidrager med flere kandidater."""
    index.build_index(chunks, client)
    assert len(hybrid_search("failed units", n_results=2, client=client)) == 2


def test_hybrid_finder_flag(client, chunks):
    """Det, BM25 er god til, overlever fusionen: "--failed" giver --failed-chunken øverst."""
    index.build_index(chunks, client)
    result = hybrid_search("--failed", n_results=3, client=client)
    assert result[0]["metadata"]["path"] == "OPTIONS > --failed"
