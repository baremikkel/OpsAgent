import os
import subprocess

import pytest

from opsagent.rag import ingest

SIDEHOVED = "SYSTEMCTL(1)          systemctl          SYSTEMCTL(1)"
SIDEFOD = "systemd 259.9                           SYSTEMCTL(1)"

# clean_man_page: (lines, name, forventede linjer, forventet version)
clean_cases = [
    pytest.param([SIDEHOVED, "", "NAME", "", SIDEFOD], "systemctl", ["", "NAME", ""], "systemd 259.9",
                 id="normal side"),
    pytest.param([SIDEHOVED, "NAME", "noget andet til sidst"], "systemctl", ["NAME", "noget andet til sidst"], None,
                 id="sidefoden matcher ikke"),
    pytest.param(["NAME", "tekst", SIDEFOD], "systemctl", ["NAME", "tekst"], "systemd 259.9",
                 id="sidehovedet mangler"),
    pytest.param(["systemctl - Control the systemd", "tekst"], "systemctl",
                 ["systemctl - Control the systemd", "tekst"], None,
                 id="indhold der starter med navnet"),
    pytest.param([], "systemctl", [], None,
                 id="tom liste"),
    pytest.param([SIDEHOVED, SIDEFOD], "systemctl", [], "systemd 259.9",
                 id="intet indhold"),
    pytest.param([SIDEHOVED], "systemctl", [], None,
                 id="kun sidehoved"),
    pytest.param([SIDEHOVED, "NAME", "      " + SIDEFOD + "   "], "systemctl", ["NAME"], "systemd 259.9",
                 id="sidefod med mellemrum omkring"),
]

# remove_edge_lines: (lines, forventet)
remove_cases = [
    pytest.param(["           ┌──────┬──────┐"], [], id="indrykket kantlinje"),
    pytest.param([""], [""], id="tom linje"),
    pytest.param(["      "], ["      "], id="kun mellemrum"),
    pytest.param(["           │ State │ Description │"], ["           │ State │ Description │"], id="indholdslinje"),
    pytest.param(["           ├──────┤ Alias= symlinks │ 0 │"], ["           ├──────┤ Alias= symlinks │ 0 │"], id="sammenflettet celle"),
    pytest.param(["                 └─930 /usr/lib/systemd"], ["                 └─930 /usr/lib/systemd"], id="eksempeloutput fra systemctl status"),
    pytest.param(["       systemctl - Control the systemd"], ["       systemctl - Control the systemd"], id="almindelig tekst"),
    pytest.param(["   ├──────┼──────┤", "   └──────┴──────┘"], [], id="to kantlinjer efter hinanden"),
    pytest.param(["NAME", "   ┌────┐", "       tekst"], ["NAME","       tekst"], id="indrykning bevares rundt om"),
]

# replace_edge_lines: (lines, forventet)
replace_cases = [
    pytest.param(["   │ a │ b │"], ["     a   b  "], id="flere lodrette streger"),
    pytest.param(["       systemctl [a|b]"], ["       systemctl [a|b]"], id="almindelig pipe"),
    pytest.param(["       ingen kanter her"], ["       ingen kanter her"], id="uden lodret streg"),
    pytest.param([], [], id="tom liste"),
]

@pytest.mark.parametrize("lines,name,expected_lines,expected_version", clean_cases)
def test_clean_man_page(lines: list[str], name: str, expected_lines: list[str], expected_version: str | None):
    cleaned_lines, version = ingest.clean_man_page(lines, name)
    assert cleaned_lines == expected_lines
    assert version == expected_version


def test_clean_man_page_does_not_change_input():
    lines = [SIDEHOVED, "NAME", SIDEFOD]
    ingest.clean_man_page(lines, "systemctl")
    assert lines == [SIDEHOVED, "NAME", SIDEFOD]

@pytest.mark.parametrize("lines,expected",remove_cases)
def test_remove_edge_lines(lines, expected):
    cleaned_lines = ingest.remove_edge_lines(lines)
    assert cleaned_lines == expected

@pytest.mark.parametrize("lines, expected", replace_cases)
def test_replace_vertical_lines(lines, expected):
    cleaned_lines = ingest.replace_edge_lines(lines)
    assert cleaned_lines == expected

# load_man_page: subprocess.run er erstattet af fake_run (tests/conftest.py)

FALSK_MAN_SIDE = "\n".join([
    SIDEHOVED,
    "",
    "NAME",
    "       systemctl - Control the systemd system",
    "",
    "           ┌───────┬─────────┐",
    "           │ State │ Meaning │",
    "           └───────┴─────────┘",
    "",
    SIDEFOD,
]) + "\n"


def test_load_man_page_full_chain(fake_run):
    fake_run.respond(stdout=FALSK_MAN_SIDE)
    assert ingest.load_man_page("systemctl") == ("man:systemctl", [
        "",
        "NAME",
        "       systemctl - Control the systemd system",
        "",
        "             State   Meaning  ",
        "",
    ], "systemd 259.9")


@pytest.mark.parametrize("stdout,expected_lines,expected_version", [
    pytest.param("", [], None, id="tom stdout"),
    pytest.param("NAME\n", ["NAME"], None, id="med afsluttende linjeskift"),
    pytest.param("NAME", ["NAME"], None, id="uden afsluttende linjeskift"),
    pytest.param(f"NAME\n{SIDEFOD}\n", ["NAME"], "systemd 259.9", id="version fra sidefoden"),
])
def test_load_man_page_stdout_variants(fake_run, stdout, expected_lines, expected_version):
    fake_run.respond(stdout=stdout)
    assert ingest.load_man_page("systemctl") == ("man:systemctl", expected_lines, expected_version)


def test_load_man_page_command_and_kwargs(fake_run):
    ingest.load_man_page("systemctl")
    [(args, kwargs)] = fake_run.calls
    assert args == ["man", "systemctl"]
    assert "shell" not in kwargs
    assert kwargs["timeout"] == ingest.TIMEOUT
    assert kwargs["env"]["MANWIDTH"] == "150"


def test_load_man_page_keeps_rest_of_environment(fake_run, monkeypatch):
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    ingest.load_man_page("systemctl")
    [(_, kwargs)] = fake_run.calls
    assert kwargs["env"]["PATH"] == "/usr/bin:/bin"


def test_load_man_page_does_not_change_os_environ(fake_run, monkeypatch):
    monkeypatch.delenv("MANWIDTH", raising=False)
    ingest.load_man_page("systemctl")
    assert "MANWIDTH" not in os.environ


def test_load_man_page_nonzero_returncode(fake_run):
    fake_run.respond(returncode=16, stderr="No manual entry for systemctl\n")
    with pytest.raises(RuntimeError, match="No manual entry for systemctl"):
        ingest.load_man_page("systemctl")


def test_load_man_page_timeout(fake_run):
    original = subprocess.TimeoutExpired(cmd=["man", "systemctl"], timeout=10)
    fake_run.exception = original
    with pytest.raises(TimeoutError) as excinfo:
        ingest.load_man_page("systemctl")
    assert excinfo.value.__cause__ is original


# next_indent: (lines, i, forventet indrykning)
next_indent_cases = [
    pytest.param(["a", "    b"], 0, 4, id="naeste linje direkte"),
    pytest.param(["a", "", "   ", "       b"], 0, 7, id="tomme linjer springes over"),
    pytest.param(["a", "b"], 1, 0, id="sidste linje giver 0"),
    pytest.param(["a", "", ""], 0, 0, id="kun tomme linjer efter giver 0"),
    pytest.param(["a", "b", "           c"], 0, 0, id="kigger kun paa den naeste"),
]


@pytest.mark.parametrize("lines,i,expected", next_indent_cases)
def test_next_indent(lines, i, expected):
    assert ingest.next_indent(lines, i) == expected


# content_paths: (rensede linjer, forventede blokke)
content_paths_cases = [
    pytest.param([], [], id="tom liste"),
    pytest.param(
        ["NAME", "       systemctl - Control the systemd system"],
        [(("NAME",), "systemctl - Control the systemd system")],
        id="et afsnit",
    ),
    pytest.param(
        ["DESCRIPTION",
         "       systemctl may be used to introspect",
         "       and control the state."],
        [(("DESCRIPTION",), "systemctl may be used to introspect\nand control the state.")],
        id="broedtekst paa 7 er ikke en overskrift",
    ),
    pytest.param(
        ["OPTIONS",
         "       -t, --type=",
         "           The argument is a list of unit types."],
        [(("OPTIONS", "-t, --type="), "The argument is a list of unit types.")],
        id="punkt der starter med bindestreg",
    ),
    pytest.param(
        ["COMMANDS",
         "   Unit Commands",
         "       list-units",
         "           List units.",
         "       is-active",
         "           Check units."],
        [(("COMMANDS", "Unit Commands", "list-units"), "List units."),
         (("COMMANDS", "Unit Commands", "is-active"), "Check units.")],
        id="nyt punkt overskriver det forrige",
    ),
    pytest.param(
        ["COMMANDS",
         "   Unit Commands",
         "       list-units",
         "           List units.",
         "   Job Commands",
         "           Job text."],
        [(("COMMANDS", "Unit Commands", "list-units"), "List units."),
         (("COMMANDS", "Job Commands"), "Job text.")],
        id="underafsnit toemmer punktet",
    ),
    pytest.param(
        ["COMMANDS",
         "   Unit Commands",
         "       list-units",
         "           List units.",
         "OPTIONS",
         "       Options text."],
        [(("COMMANDS", "Unit Commands", "list-units"), "List units."),
         (("OPTIONS",), "Options text.")],
        id="nyt afsnit toemmer underafsnit og punkt",
    ),
    pytest.param(
        ["COMMANDS",
         "   Unit Commands",
         "       list-units",
         "           List units."],
        [(("COMMANDS", "Unit Commands", "list-units"), "List units.")],
        id="overskrifter uden tekst giver ingen blok",
    ),
    pytest.param(
        ["", "", "NAME", "       text"],
        [(("NAME",), "text")],
        id="tomme linjer foer foerste overskrift",
    ),
    pytest.param(
        ["       list-units",
         "           First paragraph.",
         "",
         "           Second paragraph.",
         ""],
        [(("list-units",), "First paragraph.\n\nSecond paragraph.")],
        id="afsnit bevares og kanter strippes",
    ),
    pytest.param(
        ["NAME", "       text", "NOTES", "        1. a note"],
        [(("NAME",), "text"), (("NOTES",), "1. a note")],
        id="sidste blok gemmes",
    ),
    pytest.param(
        ["SEE ALSO", "       is-last"],
        [(("SEE ALSO",), "is-last")],
        id="linje paa 7 sidst paa siden er broedtekst",
    ),
    pytest.param(
        ["       text before any heading", "NAME", "       text"],
        [((), "text before any heading"), (("NAME",), "text")],
        id="tekst foer foerste overskrift faar tom sti",
    ),
]


@pytest.mark.parametrize("lines,expected", content_paths_cases)
def test_content_paths(lines, expected):
    assert ingest.content_paths(lines) == expected


def test_content_paths_known_limitation_example_after_line_on_7():
    """Kendt begrænsning: en linje på 7 efterfulgt af et indrykket eksempel læses som en overskrift."""
    lines = ["COMMANDS", "   Parameter Syntax", "       or", "           systemctl start foo"]
    assert ingest.content_paths(lines) == [
        (("COMMANDS", "Parameter Syntax", "or"), "systemctl start foo"),
    ]


def test_content_paths_on_full_chain(fake_run):
    """Hele kæden: load_man_page renser, content_paths deler op. Tabellen står under et punkt, som i de rigtige sider."""
    fake_run.respond(stdout="\n".join([
        SIDEHOVED,
        "",
        "NAME",
        "       systemctl - Control the systemd system",
        "",
        "COMMANDS",
        "   Unit Commands",
        "       list-units [PATTERN...]",
        "           List units.",
        "",
        "           ┌───────┬─────────┐",
        "           │ State │ Meaning │",
        "           └───────┴─────────┘",
        "",
        SIDEFOD,
    ]) + "\n")
    _, lines, _ = ingest.load_man_page("systemctl")
    assert ingest.content_paths(lines) == [
        (("NAME",), "systemctl - Control the systemd system"),
        (("COMMANDS", "Unit Commands", "list-units [PATTERN...]"), "List units.\n\nState   Meaning"),
    ]


# markdown_paths: (markdown, forventede blokke)
markdown_cases = [
    pytest.param("", [], id="tom tekst"),
    pytest.param(
        "# Titel\n\n## A\ntekst a\n\n## B\ntekst b",
        [(("Titel", "A"), "tekst a"), (("Titel", "B"), "tekst b")],
        id="to underafsnit",
    ),
    pytest.param(
        "# T\n## A\n### A1\nx\n## B\ny",
        [(("T", "A", "A1"), "x"), (("T", "B"), "y")],
        id="nyt underafsnit toemmer det dybere niveau",
    ),
    pytest.param(
        "## A\n```bash\n# kommentar\nls\n```\nefter",
        [(("A",), "```bash\n# kommentar\nls\n```\nefter")],
        id="hash i kodeblok er ikke en overskrift",
    ),
    pytest.param("## A\n#uden-mellemrum", [(("A",), "#uden-mellemrum")], id="hash uden mellemrum er tekst"),
    pytest.param("## A ##\nx", [(("A",), "x")], id="afsluttende hashes fjernes"),
    pytest.param("intro\n# T\nx", [((), "intro"), (("T",), "x")], id="tekst foer foerste overskrift"),
    pytest.param("# T\n## A\ntekst", [(("T", "A"), "tekst")], id="overskrift uden tekst giver ingen blok"),
    pytest.param("## A\n- punkt\n  - underpunkt", [(("A",), "- punkt\n  - underpunkt")], id="indrykning i lister bevares"),
]


@pytest.mark.parametrize("text,expected", markdown_cases)
def test_markdown_paths(text, expected):
    assert ingest.markdown_paths(text) == expected


@pytest.fixture
def runbook_dir(tmp_path, monkeypatch):
    """En midlertidig runbook-mappe i stedet for den rigtige fra config.local.toml."""
    monkeypatch.setattr(ingest, "load_path", lambda name: tmp_path)
    return tmp_path


def test_load_runbooks_sorted_and_only_markdown(runbook_dir):
    (runbook_dir / "b.md").write_text("# B", encoding="utf-8")
    (runbook_dir / "a.md").write_text("# A", encoding="utf-8")
    (runbook_dir / "noter.txt").write_text("ikke en runbook", encoding="utf-8")
    assert ingest.load_runbooks() == [("runbook:a.md", "# A"), ("runbook:b.md", "# B")]


def test_load_runbooks_empty_dir(runbook_dir):
    with pytest.raises(FileNotFoundError):
        ingest.load_runbooks()


def test_load_chunks_full_pipeline(fake_run, runbook_dir, monkeypatch):
    """Hele pipelinen uden man og uden de rigtige runbooks: én falsk man-side og én runbook."""
    monkeypatch.setattr(ingest, "MAN_PAGES", ["systemctl"])
    fake_run.respond(stdout="\n".join([
        SIDEHOVED,
        "NAME",
        "       systemctl - Control the systemd system",
        SIDEFOD,
    ]))
    (runbook_dir / "hoej-cpu.md").write_text("# Hoej CPU\n\n## Symptomer\n- load er hoej", encoding="utf-8")

    chunks = ingest.load_chunks()

    assert [chunk.id for chunk in chunks] == ["man:systemctl#0", "runbook:hoej-cpu.md#0"]
    assert chunks[0].text == "systemctl > NAME\nsystemctl - Control the systemd system"
    assert chunks[0].metadata["version"] == "systemd 259.9"
    assert chunks[1].text == "hoej-cpu > Hoej CPU > Symptomer\n- load er hoej"
    assert "version" not in chunks[1].metadata
