import pytest

from opsagent.rag import chunking
from opsagent.rag.chunking import (
    CHUNK_TOKENS,
    add_overlap,
    chunk_blocks,
    estimate_tokens,
    pack_units,
    split_block,
    split_by_chars,
    split_text,
    tail,
)


def long_text(paragraphs: int = 12) -> str:
    """En syntetisk man-agtig tekst: afsnit med flere linjer, et langt afsnit og et langt ord."""
    parts = []
    for p in range(paragraphs):
        lines = [f"paragraph {p} line {n} " + "word " * 15 for n in range(3 + p % 4)]
        parts.append("\n".join(lines))
    parts.append("\n".join(f"long paragraph line {n} " + "x " * 30 for n in range(40)))
    parts.append("y" * 3000)
    return "\n\n".join(parts)


# estimate_tokens: (tekst, forventet)
estimate_cases = [
    pytest.param("", 0, id="tom tekst"),
    pytest.param("abcd", 1, id="praecis et token"),
    pytest.param("abcde", 2, id="runder op"),
    pytest.param("a" * 400, 100, id="400 tegn"),
]


@pytest.mark.parametrize("text,expected", estimate_cases)
def test_estimate_tokens(text, expected):
    assert estimate_tokens(text) == expected


# pack_units: (units, sep, max_tokens, forventet)
pack_cases = [
    pytest.param([], "\n", 5, [], id="ingen units"),
    pytest.param(["aa", "bb", "cc"], " ", 2, ["aa bb cc"], id="alt kan vaere i en chunk"),
    pytest.param(["aaaa", "bbbb", "cccc"], "\n", 2, ["aaaa", "bbbb", "cccc"], id="hver unit for sig"),
    pytest.param(["aaaa", "bbbb", "c"], "\n", 3, ["aaaa\nbbbb\nc"], id="separatoren taeller med"),
    pytest.param(["a" * 20], " ", 2, ["a" * 20], id="for stor unit bliver alene"),
    pytest.param(["aaaa", "  ", "bbbb"], "\n", 1, ["aaaa", "bbbb"], id="chunk med kun mellemrum fjernes"),
]


@pytest.mark.parametrize("units,sep,max_tokens,expected", pack_cases)
def test_pack_units(units, sep, max_tokens, expected):
    assert pack_units(units, sep, max_tokens) == expected


def test_split_by_chars():
    assert split_by_chars("a" * 20, 2) == ["a" * 8, "a" * 8, "a" * 4]


# split_text: (tekst, max_tokens, forventet)
split_text_cases = [
    pytest.param("", 5, [], id="tom tekst"),
    pytest.param("   ", 5, [], id="kun mellemrum"),
    pytest.param("abc", 5, ["abc"], id="passer"),
    pytest.param("aaaa\n\nbbbb\n\ncccc", 3, ["aaaa\n\nbbbb", "cccc"], id="pakker afsnit"),
    pytest.param("aaaa\nbbbb\ncccc", 2, ["aaaa", "bbbb", "cccc"], id="stort afsnit deles ved linjer"),
    pytest.param("ab cd ef gh", 1, ["ab", "cd", "ef", "gh"], id="lang linje deles ved ord"),
    pytest.param("a" * 20, 2, ["a" * 8, "a" * 8, "a" * 4], id="langt ord deles ved tegn"),
    pytest.param(
        "aaaa aaaa\nbbbb bbbb\ncc\n\ndd", 4,
        ["aaaa aaaa", "bbbb bbbb\ncc\n\ndd"],
        id="sidste stykke af stort afsnit pakkes med naeste afsnit",
    ),
]


@pytest.mark.parametrize("text,max_tokens,expected", split_text_cases)
def test_split_text(text, max_tokens, expected):
    assert split_text(text, max_tokens) == expected


@pytest.mark.parametrize("max_tokens", [250, 60, 10])
def test_split_text_invariants(max_tokens):
    text = long_text()
    chunks = split_text(text, max_tokens)
    assert all(estimate_tokens(chunk) <= max_tokens for chunk in chunks)
    assert all(chunk in text for chunk in chunks), "hver chunk skal stå ordret i originalen"
    assert "".join("".join(chunks).split()) == "".join(text.split()), "ingen tekst må gå tabt"


# tail: (tekst, max_tokens, forventet)
tail_cases = [
    pytest.param("kort", 5, "kort", id="kortere end graensen"),
    pytest.param("aaaa\nbbbb\ncccc", 2, "cccc", id="kun sidste linje kan vaere der"),
    pytest.param("aaaa\nbbbb\ncccc", 3, "bbbb\ncccc", id="to linjer kan vaere der"),
    pytest.param("ord ord ord ordord", 2, "ordord", id="for lang linje skaeres ved ord"),
    pytest.param("x" * 40, 2, "x" * 8, id="for langt ord skaeres ved tegn"),
    pytest.param("", 3, "", id="tom tekst"),
    pytest.param("aaaa aaaa aaaa aaaa\n\nbb", 2, "bb", id="starter ikke med tom linje"),
]


@pytest.mark.parametrize("text,max_tokens,expected", tail_cases)
def test_tail(text, max_tokens, expected):
    assert tail(text, max_tokens) == expected


# add_overlap: (chunks, overlap_tokens, forventet)
overlap_cases = [
    pytest.param([], 1, [], id="ingen chunks"),
    pytest.param(["A1"], 1, ["A1"], id="en chunk"),
    pytest.param(["A1\nA2", "B1\nB2"], 1, ["A1\nA2", "A2\nB1\nB2"], id="to chunks"),
    pytest.param(
        ["A1\nA2", "B1\nB2", "C1"], 1,
        ["A1\nA2", "A2\nB1\nB2", "B2\nC1"],
        id="overlappet vokser ikke ned gennem listen",
    ),
    pytest.param(["A1", "B1"], 0, ["A1", "B1"], id="overlap 0"),
]


@pytest.mark.parametrize("chunks,overlap_tokens,expected", overlap_cases)
def test_add_overlap(chunks, overlap_tokens, expected):
    assert add_overlap(chunks, overlap_tokens) == expected


def test_add_overlap_does_not_change_input():
    chunks = ["A1\nA2", "B1"]
    add_overlap(chunks, 1)
    assert chunks == ["A1\nA2", "B1"]


# split_block: (tekst, max_tokens, overlap_tokens, forventet)
split_block_cases = [
    pytest.param("", 10, 2, [], id="tom tekst"),
    pytest.param("passer fint", 10, 2, ["passer fint"], id="passer uden overlap"),
    pytest.param(
        "aaaa aaaa\n\nbbbb bbbb\n\ncccc cccc", 6, 2,
        ["aaaa aaaa", "aaaa\nbbbb bbbb", "bbbb\ncccc cccc"],
        id="overlap fra forrige chunk",
    ),
]


@pytest.mark.parametrize("text,max_tokens,overlap_tokens,expected", split_block_cases)
def test_split_block(text, max_tokens, overlap_tokens, expected):
    assert split_block(text, max_tokens, overlap_tokens) == expected


def test_split_block_too_small_for_overlap():
    with pytest.raises(ValueError):
        split_block("a" * 100, max_tokens=10, overlap_tokens=10)


@pytest.mark.parametrize("max_tokens,overlap_tokens", [(250, 40), (100, 20), (60, 10)])
def test_split_block_invariants(max_tokens, overlap_tokens):
    text = long_text()
    budget = max_tokens - overlap_tokens - estimate_tokens(chunking.OVERLAP_SEPARATOR)
    pieces = split_text(text, budget)
    chunks = split_block(text, max_tokens, overlap_tokens)

    assert len(chunks) == len(pieces)
    assert all(estimate_tokens(chunk) <= max_tokens for chunk in chunks), "overlap må ikke sprænge grænsen"
    assert chunks[0] == pieces[0], "første chunk har intet overlap"
    for previous, chunk, piece in zip(pieces, chunks[1:], pieces[1:]):
        assert chunk.endswith(piece)
        overlap = chunk[: -len(piece)].removesuffix(chunking.OVERLAP_SEPARATOR)
        assert previous.endswith(overlap), "overlappet er slutningen af den forrige chunk"


# chunk_blocks
def test_chunk_blocks_ids_text_and_metadata():
    blocks = [(("NAME",), "text one"), (("OPTIONS", "-a, --all"), "text two")]
    chunks = chunk_blocks("man:systemctl", "systemd 259.9", blocks)

    assert [chunk.id for chunk in chunks] == ["man:systemctl#0", "man:systemctl#1"]
    assert chunks[0].text == "systemctl > NAME\ntext one"
    assert chunks[1].text == "systemctl > OPTIONS > -a, --all\ntext two"
    assert chunks[1].metadata == {
        "source": "man:systemctl",
        "path": "OPTIONS > -a, --all",
        "part": 0,
        "parts": 1,
        "version": "systemd 259.9",
    }


def test_chunk_blocks_without_version_has_no_version_key():
    [chunk] = chunk_blocks("man:systemctl", None, [(("NAME",), "text")])
    assert "version" not in chunk.metadata
    assert None not in chunk.metadata.values()


def test_chunk_blocks_runbook_title():
    [chunk] = chunk_blocks("runbook:hoej-cpu.md", None, [(("En proces bruger al CPU", "Symptomer"), "text")])
    assert chunk.text == "hoej-cpu > En proces bruger al CPU > Symptomer\ntext"


def test_chunk_blocks_empty_path():
    [chunk] = chunk_blocks("man:systemctl", None, [((), "text")])
    assert chunk.text == "systemctl\ntext"
    assert chunk.metadata["path"] == ""


def test_chunk_blocks_no_blocks():
    assert chunk_blocks("man:systemctl", None, []) == []


def test_chunk_blocks_long_block():
    blocks = [(("NAME",), "short"), (("COMMANDS", "list-units"), long_text())]
    chunks = chunk_blocks("man:systemctl", None, blocks)
    long_chunks = [chunk for chunk in chunks if chunk.metadata["path"] == "COMMANDS > list-units"]

    assert len(long_chunks) > 1
    assert [chunk.metadata["part"] for chunk in long_chunks] == list(range(len(long_chunks)))
    assert all(chunk.metadata["parts"] == len(long_chunks) for chunk in long_chunks)
    assert all(chunk.text.startswith("systemctl > COMMANDS > list-units\n") for chunk in long_chunks)
    assert all(estimate_tokens(chunk.text) <= CHUNK_TOKENS for chunk in chunks), "inklusive overskriften"
    assert len({chunk.id for chunk in chunks}) == len(chunks)
