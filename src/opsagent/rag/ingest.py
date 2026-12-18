import os
import re
import subprocess

from opsagent.config import load_path
from opsagent.rag.chunking import Chunk, chunk_blocks

TIMEOUT = 10
MANWIDTH = 150
RUNBOOK_PATTERN = "*.md"
MAN_PAGES = ["systemctl", "journalctl"]
EDGE_LINE_CHARS = "┌┐└┘├┤┬┴┼─"

MAN_SECTION = 1  # antagelse: alle sider i MAN_PAGES er brugerkommandoer, f.eks. SYSTEMCTL(1)


def clean_man_page(lines: list[str], name: str) -> tuple[list[str], str | None]:
    marker = f"{name.upper()}({MAN_SECTION})"
    lines = list(lines)
    version = None

    if lines:
        header = lines[0].strip()
        if header.startswith(marker) and header.endswith(marker):
            lines = lines[1:]

    if lines:
        footer = lines[-1].strip()
        if footer.endswith(marker):
            version = footer.removesuffix(marker).strip() or None
            lines = lines[:-1]

    return (lines, version)

def remove_edge_lines(lines: list[str]):
    edge_lines = set(EDGE_LINE_CHARS)
    cleaned_line_list = []
    for line in lines:
        line_strip = line.strip()
        if line_strip == "" or not set(line_strip) <= edge_lines:
            cleaned_line_list.append(line)
    return cleaned_line_list

def replace_edge_lines(lines:list[str]):
    return [line.replace('│', " ") for line in lines]

def load_man_page(name: str) -> tuple[str, list[str], str | None]:
    """Henter og renser en man-side. Returnerer (kilde, rensede linjer, version)."""
    env = os.environ.copy()
    env["MANWIDTH"] = str(MANWIDTH)
    man_command = [ "man", name,]
    try:
        man_page = subprocess.run(man_command, env=env, capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except subprocess.TimeoutExpired as te:
        raise TimeoutError(f"man command did not respond within {TIMEOUT} seconds") from te

    if man_page.returncode != 0:
        raise RuntimeError(f"The man page failed: {man_page.stderr.strip()}")

    lines = man_page.stdout.splitlines()
    man_lines, version = clean_man_page(lines,name)

    lines = remove_edge_lines(man_lines)
    lines = replace_edge_lines(lines)
    return ("man:" + name, lines, version)

SECTION_INDENT = 0
SUBSECTION_INDENT = 3
ITEM_INDENT = 7

def get_indent(line: str) -> int:
    return len(line) - len(line.lstrip())

def next_indent(lines: list[str], i: int) -> int:
    for j in range(i + 1, len(lines)):
        if lines[j].strip():
            return get_indent(lines[j])
    return 0

def content_paths(lines: list[str]) -> list[tuple[tuple[str, ...], str]]:
    levels: list[str | None] = [None, None, None]
    result = []
    content: list[str] = []

    def save_block():
        text = "\n".join(content).strip()
        if text:
            path = tuple(level for level in levels if level is not None)
            result.append((path, text))
        content.clear()

    for i, line in enumerate(lines):
        if not line.strip():
            content.append("")
            continue

        indent = get_indent(line)
        stripped = line.strip()

        if indent == SECTION_INDENT: #0 indents
            save_block()
            levels = [stripped, None, None]
        elif indent == SUBSECTION_INDENT: #3 indents
            save_block()
            levels[1] = stripped
            levels[2] = None
        elif indent == ITEM_INDENT and next_indent(lines, i) > ITEM_INDENT: # 7 eller over indents
            save_block()
            levels[2] = stripped
        else:
            content.append(stripped)

    save_block()
    return result

MARKDOWN_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")  # "## Undersøg" → ("##", "Undersøg")
CODE_FENCE = "```"

def markdown_paths(text: str) -> list[tuple[tuple[str, ...], str]]:
    """Deler en Markdown-runbook op i blokke: (overskriftssti, tekst).

    Samme idé som content_paths: én kasse pr. niveau (# til ######). En ny overskrift
    skriver i sin kasse og tømmer kasserne under den. Linjer inde i en kodeblok (```)
    er aldrig overskrifter, heller ikke hvis de starter med # (f.eks. en shell-kommentar).
    """
    levels: list[str | None] = [None] * 6
    result = []
    content: list[str] = []
    in_code = False

    def save_block():
        block = "\n".join(content).strip()
        if block:
            path = tuple(level for level in levels if level is not None)
            result.append((path, block))
        content.clear()

    for line in text.splitlines():
        if line.lstrip().startswith(CODE_FENCE):
            in_code = not in_code

        match = None if in_code else MARKDOWN_HEADING.match(line)
        if match:
            save_block()
            depth = len(match.group(1)) - 1
            levels[depth] = match.group(2)
            levels[depth + 1:] = [None] * (5 - depth)
        else:
            content.append(line)

    save_block()
    return result

def load_runbooks():
    runbook_path = load_path("runbooks")
    runbooks = list(runbook_path.glob(RUNBOOK_PATTERN))
    
    if len(runbooks) == 0:
        raise FileNotFoundError(f"The directory: {runbook_path} doesnt contain any runbooks following {RUNBOOK_PATTERN}")
    runbooks.sort()
    runbooks_list = []
    for file in runbooks:
        with open(file, "r", encoding="utf-8") as source_file:
            runbooks_list.append(("runbook:" + file.name, source_file.read()))
    return runbooks_list

def load_chunks() -> list[Chunk]:
    """Hele pipelinen: henter alle man-sider og runbooks og returnerer deres chunks.

    Man-sider og runbooks har hver deres måde at finde stier på (indrykning mod #),
    men ender i samme format: (sti, tekst)-blokke → chunk_blocks → list[Chunk].
    """
    chunks: list[Chunk] = []

    for page in MAN_PAGES:
        source, lines, version = load_man_page(page)
        chunks.extend(chunk_blocks(source, version, content_paths(lines)))

    for source, text in load_runbooks():
        chunks.extend(chunk_blocks(source, None, markdown_paths(text)))

    return chunks


if __name__ == "__main__":
    # Debug: antal chunks pr. kilde og et eksempel
    from collections import Counter

    chunks = load_chunks()
    for source, count in Counter(chunk.metadata["source"] for chunk in chunks).items():
        print(f"{source}: {count} chunks")
    print(f"I alt: {len(chunks)} chunks\n")
    print(chunks[-1].id, chunks[-1].metadata)
    print(chunks[-1].text)
