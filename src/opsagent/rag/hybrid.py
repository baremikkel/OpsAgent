"""Hybrid søgning (P11): vektorsøgning + BM25, flettet med Reciprocal Rank Fusion.

Flow:
                 ┌─ index.search(query, n=CANDIDATES)  → rangeret liste (betydning)
    query ───────┤
                 └─ bm25_search(query, n=CANDIDATES)   → rangeret liste (præcise ord og flag)
                                     ↓
                    reciprocal_rank_fusion([vektor, bm25])  → én liste, top n_results

Hvorfor: baseline (vector, hit @3 = 5/9) fejler på præcise flag ("journalctl -n") og
ord, der står ordret i man-siden. BM25 matcher tokens, så "-n" og "--vacuum-time" rammer.

Beslutninger (2026-12-14):
- BM25-korpusset hentes fra Chroma-collectionen (collection.get()), ikke fra load_chunks().
  Så bruger de to søgninger præcis de samme chunks, og man skal ikke køre man igen.
- RRF i stedet for at lægge scores sammen: cosine-afstand og BM25-score har helt forskellige
  skalaer, men placeringer kan altid sammenlignes.
"""
import re

import chromadb
from rank_bm25 import BM25Okapi

from opsagent.rag import index

CANDIDATES = 20   # hvor mange hver søgning bidrager med, før de flettes
RRF_K = 60        # standardværdien fra RRF-artiklen (Cormack m.fl. 2009); dæmper forskellen mellem plads 1 og 2
# To navngivne grupper: flag (bevarer store/små bogstaver, -n ≠ -N) og ord (gøres små).
TOKEN_PATTERN = re.compile(r"(?P<flag>(?<![\w-])--?[^\W\d_]\w*(?:-\w+)*)|(?P<word>\w+(?:-\w+)*)")


def tokenize(text: str) -> list[str]:
    """Deler tekst op i tokens til BM25.

    Opgave:
    - Små bogstaver, og del ved mellemrum og tegnsætning.
    - VIGTIGT: Behold flag hele. "-n", "--vacuum-time" og "--unit=" skal blive til tokens,
      man kan matche på. En naiv split ved alt, der ikke er bogstaver, smider dem væk,
      og så er hele pointen med BM25 her væk.
    - Overvej: Skal "--unit=UNIT|PATTERN" give "--unit" og "unit" og "pattern"? Skal "units"
      matche "unit"? Start simpelt, og lad evalueringen afgøre, om det er værd at gøre mere.

    Prøv: tokenize("-n, --lines=") og tokenize("what does journalctl -n do") og se, om de
    deler et token.

    Beslutning (2026-12-15): Flag bevarer store/små bogstaver, fordi -n og -N er forskellige
    flag i journalctl (--lines og --fields). Med text.lower() fandt "journalctl -n" -N først.
    """
    return [
        match["flag"] if match.lastgroup == "flag" else match["word"].lower()
        for match in TOKEN_PATTERN.finditer(text)
    ]


def load_corpus(client: chromadb.ClientAPI | None = None) -> tuple[list[str], list[str], list[dict]]:
    """Henter alle chunks fra Chroma-collectionen: (ids, documents, metadatas).

    Opgave:
    - Brug client eller index.get_client(), og hent collectionen med index.COLLECTION_NAME.
    - collection.get() uden ids giver alt. Se, hvad den returnerer, og hvad "include" styrer.
    - De tre lister skal stå i samme rækkefølge (det gør de fra get()).
    """
    if client is None:
        client = index.get_client()

    collection = client.get_collection(name=index.COLLECTION_NAME)
    result = collection.get(include=["documents", "metadatas"])
    return (result["ids"], result["documents"], result["metadatas"])


def bm25_search(query: str, n_results: int = CANDIDATES, client: chromadb.ClientAPI | None = None) -> list[dict]:
    """BM25-søgning over alle chunks. Samme hit-format som index.search.

    Opgave:
    1. load_corpus, og byg BM25Okapi over de tokeniserede documents.
    2. get_scores(tokenize(query)) giver én score pr. chunk (højere er bedre).
    3. Sortér efter score, tag de n_results bedste, og byg hits:
       {"id", "text", "metadata", "score"}. Der er ingen "distance" i BM25.
    4. Overvej: Skal chunks med score 0 (intet fælles token) med?

    Ydelse: At bygge BM25 for 363 chunks er hurtigt, men det sker ved hvert kald.
    Når det virker, så overvej at cache indekset (f.eks. functools.cache på en hjælpefunktion).
    Hvad sker der så, når build_index kører igen i samme proces?
    """
    ids, documents, metadatas = load_corpus(client)
    corpus = [tokenize(document) for document in documents]
    bm25 = BM25Okapi(corpus=corpus)
    scores = bm25.get_scores(tokenize(query))

    matching = [i for i in range(len(scores)) if scores[i] > 0]
    ranked = sorted(matching, key=lambda i: scores[i], reverse=True)

    return [
        {"id": ids[i], "text": documents[i], "metadata": metadatas[i], "score": float(scores[i])}
        for i in ranked[:n_results]
    ]


def reciprocal_rank_fusion(rankings: list[list[dict]], k: int = RRF_K) -> list[dict]:
    """Fletter flere rangerede lister til én med Reciprocal Rank Fusion.

    Opgave:
    - For hvert hit i hver liste: score[hit["id"]] += 1 / (k + rank), hvor rank starter ved 1.
    - Et chunk, der står højt i begge lister, får mest. Et, der kun er i én, får kun den ene del.
    - Returnér hits sorteret efter RRF-score (højest først), hvert hit én gang, med
      "rrf_score" tilføjet. Behold text og metadata fra den første liste, hittet stod i.

    Ren funktion uden Chroma: nem at teste med små håndlavede lister.
    """

    scores = {}
    hits_by_id = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, 1):
            chunk_id = hit["id"]
            if chunk_id not in scores:
                scores[chunk_id] = 0
                hits_by_id[chunk_id] = hit
            scores[chunk_id] += 1 / (k + rank)
    ranked_ids = sorted(scores, key=lambda i: scores[i], reverse=True)

    return [{**hits_by_id[i], "rrf_score": scores[i]} for i in ranked_ids]


def hybrid_search(query: str, n_results: int = 5, client: chromadb.ClientAPI | None = None) -> list[dict]:
    """Vektorsøgning og BM25 flettet med RRF. Samme hit-format som index.search.

    Opgave:
    1. index.search(query, CANDIDATES, client) og bm25_search(query, CANDIDATES, client).
    2. reciprocal_rank_fusion([vektor, bm25]).
    3. Returnér de n_results første.

    Beslutning (2026-12-15) om distance: Vektorlisten står først i RRF, så hits, der også kom
    fra vektorsøgningen, beholder deres distance. Hits, der kun kom fra BM25, har score og
    ingen distance. Eval-scriptet bruger hit.get("distance") og springer None over i mean.
    Skal search_docs bruge hybrid, skal værktøjsbeskrivelsen nævne rrf_score og ikke kun distance.
    """
    vector_results = index.search(query, CANDIDATES, client)
    bm25_results = bm25_search(query, CANDIDATES, client)
    fusion_result = reciprocal_rank_fusion([vector_results, bm25_results])
    return fusion_result[:n_results]


if __name__ == "__main__":
    # Sammenlign de tre søgninger på de spørgsmål, der fejlede i baseline.

    for query in [
        "what does journalctl -n do",
        "show logs for one service since last boot",
        "check if a service starts automatically at boot",
    ]:
        print(f"## {query}")
        for name, search in [("vector", index.search), ("bm25", bm25_search), ("hybrid", hybrid_search)]:
            hits = search(query, n_results=3)
            print(f"  {name}: " + ", ".join(hit["metadata"]["path"].split(" > ")[-1] for hit in hits))
        print()
