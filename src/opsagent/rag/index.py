"""Bygger og søger i ChromaDB-indekset.

Flow:  load_chunks()  →  build_index(chunks)  →  chroma/  (på disken)
                                                    ↑
                                       search("hvordan ser jeg fejlede units?")

Beslutninger (2026-12-11):
- Indlejret PersistentClient(path=chroma_dir). Ingen Chroma-server. Databasen er en mappe.
- Indekset er et build-artefakt: bygges fra bunden på hver maskine, aldrig committet (chroma/ er git-ignoreret).
- Agenten kører i opstest, så indekset skal også bygges dér (VM'ens man-versioner).

Embeddings: Chromas standard (all-MiniLM-L6-v2, ONNX, kører lokalt og gratis).
Første gang den bruges, henter Chroma modellen (ca. 80 MB) til ~/.cache/chroma.
"""
import chromadb
from chromadb.errors import NotFoundError

from opsagent.config import load_path
from opsagent.rag.chunking import Chunk

COLLECTION_NAME = "opsagent-docs"   # 3–512 tegn fra [a-zA-Z0-9._-]
DISTANCE = "cosine"                 # standard er "l2"; cosine er det normale valg til tekst-embeddings


def get_client() -> chromadb.ClientAPI:
    path = load_path("chroma_dir")
    return chromadb.PersistentClient(path=path)


def build_index(chunks: list[Chunk], client: chromadb.ClientAPI | None = None) -> chromadb.Collection:
    if client is None:
        client = get_client()
    # Tjek før sletning: en tom liste (f.eks. fejl i ingest) må ikke efterlade os uden indeks.
    if not chunks:
        raise ValueError("build_index fik ingen chunks; det eksisterende indeks er ikke rørt")

    try:
        client.delete_collection(name=COLLECTION_NAME)
    except NotFoundError:
        pass

    collection = client.create_collection(
        name=COLLECTION_NAME,
        configuration= {
            "hnsw": {
                "space": DISTANCE
            }
        }
    )
    collection.add(
        ids = [chunk.id for chunk in chunks],
        documents = [chunk.text for chunk in chunks],
        metadatas = [chunk.metadata for chunk in chunks]
    )
    return collection



def search(query: str, n_results: int = 5, client: chromadb.ClientAPI | None = None) -> list[dict]:
    if client is None:
        client = get_client()
    collection = client.get_collection(name=COLLECTION_NAME)
    results = collection.query(query_texts=[query], n_results=n_results)
    hits = []
    for i, chunk_id in enumerate(results["ids"][0]):
        hits.append({
            "id": chunk_id,
            "text": results["documents"][0][i],
            "metadata": results["metadatas"][0][i],
            "distance": results["distances"][0][i]
        })
    return hits


if __name__ == "__main__":
    from opsagent.rag.ingest import load_chunks

    collection = build_index(load_chunks())
    print(f"{collection.count()} chunks i {COLLECTION_NAME}\n")

    for query in [
        "how do I list failed units",
        "show logs for one service since last boot",
        "nginx starter ikke",
        "disken er fuld",
    ]:
        print(f"## {query}")
        for hit in search(query, n_results=3):
            print(f"  {hit['distance']:.3f}  {hit['id']:<30} {hit['metadata']['path']}")
        print()
