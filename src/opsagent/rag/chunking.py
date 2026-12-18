"""Deler blokke fra content_paths op i chunks, der kan embeddes og gemmes i ChromaDB.

Flow:  content_paths / markdown_paths  →  chunk_blocks(...)  →  list[Chunk]  →  ChromaDB
                                    └─ split_block(text) pr. blok
                                         ├─ split_text   (rekursiv opdeling: afsnit → linjer → ord → tegn)
                                         └─ add_overlap  (slutningen af chunk N foran chunk N+1)
"""
import itertools
import math
from dataclasses import dataclass

# Antagelser, samlet ét sted
CHARS_PER_TOKEN = 4    # grov tilnærmelse; der er ingen lokal Claude-tokenizer
CHUNK_TOKENS = 250     # all-MiniLM-L6-v2 (Chromas standard) afkorter ved 256 word pieces
OVERLAP_TOKENS = 40    # hvor meget af slutningen af en chunk, der gentages i starten af den næste
PATH_SEPARATOR = " > "


@dataclass
class Chunk:
    id: str          # unikt og stabilt, f.eks. "man:systemctl#17"
    text: str        # det, der bliver embedded: stien foran selve teksten
    metadata: dict   # kun str, int, float og bool (ChromaDB-krav)


def estimate_tokens(text: str) -> int:
    """Et groft estimat af antal tokens. Sin egen funktion, så den kan skiftes ét sted."""
    return math.ceil(len(text) / CHARS_PER_TOKEN)


# Fra groft til fint: afsnit, linjer, ord. Til sidst deles der ved tegn.
SEPARATORS = ["\n\n", "\n", " "]


def pack_units(units: list[str], sep: str, max_tokens: int) -> list[str]:
    """Pakker units grådigt i chunks, sat sammen med sep, så hver chunk er højst max_tokens.

    "Kan den næste unit være der? Så læg den til. Ellers afslut chunken og start en ny."
    En unit, der alene er over grænsen, bliver sin egen chunk (split_text sørger for,
    at det ikke sker). Chunks med kun mellemrum smides væk.
    """
    chunks: list[str] = []
    current: list[str] = []

    for unit in units:
        if current and estimate_tokens(sep.join(current + [unit])) > max_tokens:
            chunks.append(sep.join(current))
            current = []
        current.append(unit)

    if current:
        chunks.append(sep.join(current))

    return [chunk for chunk in chunks if chunk.strip()]


def split_by_chars(text: str, max_tokens: int) -> list[str]:
    """Sidste udvej for et "ord" uden mellemrum, der alene er over grænsen."""
    size = max_tokens * CHARS_PER_TOKEN
    return [text[start:start + size] for start in range(0, len(text), size)]


def split_text(text: str, max_tokens: int, level: int = 0) -> list[str]:
    """Deler en tekst i stykker på højst max_tokens, uden overlap.

    - Tom tekst (eller kun mellemrum) giver [].
    - Passer teksten, returneres [text].
    - Ellers deles ved SEPARATORS[level] (først afsnit), og stykkerne pakkes grådigt.
    - Et stykke, der alene er for stort, deles på næste niveau (linjer, så ord, så tegn).
      Stykkerne pakkes derefter med det oprindelige niveaus separator, så hver chunk
      står ordret i originalen.
    """
    if not text.strip():
        return []

    if estimate_tokens(text) <= max_tokens:
        return [text]

    if level >= len(SEPARATORS):
        return split_by_chars(text, max_tokens)

    sep = SEPARATORS[level]
    units: list[str] = []
    for part in text.split(sep):
        if estimate_tokens(part) > max_tokens:
            units.extend(split_text(part, max_tokens, level + 1))
        else:
            units.append(part)

    return pack_units(units, sep, max_tokens)


# Mellem overlappet og den nye chunk. Et linjeskift, så overlappet ikke klistrer til første ord.
OVERLAP_SEPARATOR = "\n"


def tail(text: str, max_tokens: int) -> str:
    """Slutningen af text på højst max_tokens, skåret ved en linje- eller ordgrænse.

    Går baglæns: først hele linjer, så længe de kan være der. Kan ikke engang den
    sidste linje være der, så hele ord fra den. Er det sidste ord alene for langt,
    så de sidste tegn.
    """
    for sep in ("\n", " "):
        units = text.split(sep)
        kept: list[str] = []
        for unit in reversed(units):
            if estimate_tokens(sep.join([unit] + kept)) > max_tokens:
                break
            kept.insert(0, unit)
        result = sep.join(kept).lstrip("\n")  # start ikke overlappet med et tomt afsnitsskift
        if result.strip():
            return result
        text = units[-1]  # ingen hel linje passede: prøv med ord fra den sidste linje

    return text[-max_tokens * CHARS_PER_TOKEN:] if max_tokens > 0 else ""


def add_overlap(chunks: list[str], overlap_tokens: int) -> list[str]:
    """Sætter slutningen af hver chunk foran den næste.

    Overlappet tages fra den forrige chunk, som den var *uden* overlap. Ellers ville
    overlappet vokse ned gennem listen (chunk 3 fik også en del af chunk 1).
    """
    if overlap_tokens <= 0:
        return list(chunks)

    result = chunks[:1]
    for previous, chunk in itertools.pairwise(chunks):
        overlap = tail(previous, overlap_tokens)
        result.append(overlap + OVERLAP_SEPARATOR + chunk if overlap else chunk)
    return result


def split_block(text: str, max_tokens: int = CHUNK_TOKENS, overlap_tokens: int = OVERLAP_TOKENS) -> list[str]:
    """Deler én bloks tekst i chunks på højst max_tokens, inklusive overlap.

    - Passer teksten, returneres [text] uændret (intet at overlappe med).
    - Ellers deles med split_text med et budget, der giver plads til overlap og
      separator, hvorefter add_overlap sætter slutningen af chunk N foran chunk N+1.
    """
    if not text.strip():
        return []

    if estimate_tokens(text) <= max_tokens:
        return [text]

    budget = max_tokens - overlap_tokens - estimate_tokens(OVERLAP_SEPARATOR)
    if budget <= 0:
        raise ValueError(f"max_tokens ({max_tokens}) er for lille til overlap ({overlap_tokens})")

    return add_overlap(split_text(text, budget), overlap_tokens)

def chunk_blocks(
    source: str,
    version: str | None,
    blocks: list[tuple[tuple[str, ...], str]],
) -> list[Chunk]:
    """Laver chunks af alle blokke fra ét dokument (en man-side eller en runbook).

    For hver (sti, tekst) i blocks:
    - Overskriften er sidens navn + stien, f.eks. "systemctl > COMMANDS > list-units".
      Den står øverst i hver chunk (billig Contextual Retrieval), så en chunk som
      "Check whether any of the specified units are active." ved, at den handler om is-active.
    - Overskriften fylder i tokenbudgettet, så split_block får det, der er tilbage.
    - id = source + løbende tæller for hele siden (ikke stien; to blokke kan have samme sti).
    - metadata: source, path (som streng), part og parts (f.eks. 2 af 3), og version, hvis
      den kendes (ChromaDB tillader ikke None).
    """
    page = source.split(":", 1)[-1].removesuffix(".md")  # "man:systemctl" → "systemctl", "runbook:hoej-cpu.md" → "hoej-cpu"
    chunks: list[Chunk] = []

    for path, text in blocks:
        path_str = PATH_SEPARATOR.join(path)
        header = PATH_SEPARATOR.join((page, *path))
        pieces = split_block(text, CHUNK_TOKENS - estimate_tokens(header + "\n"))

        for part, piece in enumerate(pieces):
            metadata: dict = {"source": source, "path": path_str, "part": part, "parts": len(pieces)}
            if version is not None:
                metadata["version"] = version
            chunks.append(Chunk(
                id=f"{source}#{len(chunks)}",
                text=f"{header}\n{piece}",
                metadata=metadata,
            ))

    return chunks
