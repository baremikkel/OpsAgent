"""Evaluering af søgningen (P11): hit rate @k for testsættet i retrieval.json.

Samme opbygning som run_evals.py, men uden API-kald, tokens og pris. Søgningen er
deterministisk og gratis, så den kan køres, hver gang chunking eller søgning ændres.

Flow:  retrieval.json  →  run_cases (index.search pr. case)  →  score_results / failed_cases
                                                             →  results/retrieval-<tidsstempel>.json

Kræver et bygget indeks: uv run python -m opsagent.rag.index
Kør:                     uv run python evals/run_retrieval_evals.py
"""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from opsagent.rag import hybrid, index

K = 3               # hit @K: mindst ét af de K første hits skal matche
# Søgefunktionerne, der kan evalueres. Alle tager (query, n_results=...) og returnerer hits.
SEARCHES = {
    "vector": index.search,
    "bm25": hybrid.bm25_search,
    "hybrid": hybrid.hybrid_search,
}
# Vælg på kommandolinjen: uv run python evals/run_retrieval_evals.py hybrid
METHOD = sys.argv[1] if len(sys.argv) > 1 else "vector"


def get_cases() -> list[dict]:
    """Returnerer listen af cases fra retrieval.json.

    Opgave:
    - Find filen ved siden af dette script (som get_expected_results i run_evals.py).
    - Returnér "cases" fra JSON-filen. Husk encoding="utf-8": der er danske tegn.
    """
    file = Path(__file__).parent / "retrieval.json"
    with open(file, "r", encoding="utf-8") as jsn:
        cases = json.load(jsn)
    return cases['cases']


def is_match(hit: dict, expected: dict) -> bool:
    """Om ét hit matcher én forventet sektion.

    Opgave:
    - hit["metadata"]["source"] skal være lig expected["source"].
    - Hvis expected har "path", skal hit["metadata"]["path"] også være lig den.
      Mangler "path", tæller alle sektioner fra den kilde (bruges til runbooks).
    """
    if hit["metadata"]["source"] != expected["source"]:
        return False
    if expected.get("path") is None:
        return True
    return hit["metadata"]["path"] == expected["path"]


def first_match_rank(hits: list[dict], expected: list[dict]) -> int | None:
    """Placeringen (1, 2, 3, …) af det første hit, der matcher et af de forventede, ellers None.

    Opgave:
    - Løb hits igennem i rækkefølge, og brug is_match mod hvert element i expected.
    - Et hit @K er så: rank is not None and rank <= K.
    - Valgfrit: rank bruges også til MRR (1/rank, 0 hvis None).
    """
    for i, hit in enumerate(hits, start=1):
        for e in expected:
            if is_match(hit, e):
                return i
    return None


def run_cases(cases: list[dict], k: int = K) -> list[dict]:
    """Kører index.search for hver case og samler resultaterne.

    Opgave, pr. case:
    - Tag tiden omkring index.search(case["query"], n_results=k) (time.perf_counter).
    - Find rank med first_match_rank.
    - Gem en dict med mindst: id, kind, query, rank, hit (bool), seconds og de faktiske
      hits i kort form (source, path og distance; ikke hele teksten, så filen kan læses).
    - Cases med expected == [] (intet svar) skal også køres, men markeres, så de ikke
      tæller med i hit rate. Deres top-afstand er det interessante.
    """
    cases_hits = []
    for case in cases:
        start = time.perf_counter()
        hits = SEARCHES[METHOD](case["query"], n_results=k)
        run_time = time.perf_counter() - start
        rank = first_match_rank(hits,case["expected"])
        short_hits = [
            {
                "source": hit["metadata"]["source"],
                "path": hit["metadata"].get("path"),
                "distance": hit.get("distance"),  # BM25-hits har ingen afstand
            }
            for hit in hits
        ]
        cases_hits.append({
            "id": case["id"],
            "kind": case["kind"],
            "query": case["query"],
            "has_answer": bool(case["expected"]),
            "rank": rank,
            "hit": rank is not None and rank <= k,
            "seconds": round(run_time, 3),
            "hits": short_hits,
        })
    return cases_hits

def score_results(results: list[dict]) -> dict:
    """Hit rate @K i alt og pr. kind (kun cases med et forventet svar).

    Opgave:
    - "hit_rate": antal hits / antal cases med svar.
    - "by_kind": {kind: hit rate} for hver kind, f.eks. "let", "praecist-flag" og "dansk".
    - Valgfrit: "mrr": gennemsnittet af 1/rank (0, hvis intet match).
    - Overvej: Hvad er gennemsnitsafstanden på top-hit for rigtige svar sammenlignet med
      casen uden svar? Det fortæller, om en afstandsgrænse kan bruges i agenten.
    """
    answered = [r for r in results if r["has_answer"]]
    unanswered = [r for r in results if not r["has_answer"]]

    by_kind: dict[str, list[bool]] = {}
    for r in answered:
        by_kind.setdefault(r["kind"], []).append(r["hit"])

    def top_distance(r: dict) -> float | None:
        return r["hits"][0]["distance"] if r["hits"] else None

    def mean(values: list[float | None]) -> float | None:
        values = [v for v in values if v is not None]  # BM25-hits uden afstand tæller ikke med
        return round(sum(values) / len(values), 3) if values else None

    return {
        "cases": len(answered),
        "hits": sum(r["hit"] for r in answered),
        "hit_rate": mean([r["hit"] for r in answered]),
        "mrr": mean([1 / r["rank"] if r["rank"] else 0 for r in answered]),
        "by_kind": {kind: mean(hits) for kind, hits in by_kind.items()},
        # Afstand på top-hit: kan en grænse skelne "fundet" fra "intet svar i indekset"?
        "top_distance": {
            "found": mean([top_distance(r) for r in answered if r["hit"]]),
            "missed": mean([top_distance(r) for r in answered if not r["hit"]]),
            "no_answer": mean([top_distance(r) for r in unanswered if r["hits"]]),
        },
    }


def failed_cases(results: list[dict]) -> list[dict]:
    """De cases med et forventet svar, der ikke blev fundet i top K, med det, der kom i stedet."""
    return [
        {"id": r["id"], "kind": r["kind"], "query": r["query"], "hits": r["hits"]}
        for r in results
        if r["has_answer"] and not r["hit"]
    ]


def save_results(scores: dict, failed: list[dict], results: list[dict]) -> Path:
    """Gemmer en kørsel i evals/results/retrieval-<tidsstempel>.json.

    Opgave:
    - Som save_results i run_evals.py, men med præfikset "retrieval-" i filnavnet.
    - Gem METHOD og K i filen, så kørsler med vector og hybrid kan sammenlignes.
    """
    results_dir = Path(__file__).parent / "results"
    results_dir.mkdir(exist_ok=True)
    result_file = results_dir / f"retrieval-{datetime.now():%Y-%m-%dT%H-%M-%S}.json"
    run = {
        "method": METHOD,
        "k": K,
        # Antal chunks i indekset: ændrer rensning eller chunking sig, er tallene ikke direkte sammenlignelige
        "collection_count": index.get_client().get_collection(index.COLLECTION_NAME).count(),
        "scores": scores,
        "failed": failed,
        "results": results,
    }
    with open(result_file, "w", encoding="utf-8") as jsn:
        json.dump(run, jsn, indent=2, ensure_ascii=False)
    return result_file


if __name__ == "__main__":
    cases = get_cases()
    results = run_cases(cases)
    scores = score_results(results)
    failed = failed_cases(results)
    result_file = save_results(scores, failed, results)

    print(f"Metode: {METHOD} · hit @{K}")
    print(json.dumps(scores, indent=2, ensure_ascii=False))
    print(f"\nFejlede: {len(failed)}")
    for entry in failed:
        print(f"  {entry['id']} ({entry['kind']}): {entry['query']}")
        for hit in entry["hits"]:
            distance = "  -  " if hit["distance"] is None else f"{hit['distance']:.3f}"
            print(f"      {distance}  {hit['source']:<28} {hit['path']}")
    print(f"\nGemt i {result_file}")
